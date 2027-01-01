"""Client for the Decathlon Belgium website API."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import logging
import urllib.parse

import aiohttp

from .const import BASE_URL, COUNTRY_CODE, DEFAULT_LANGUAGE
from .exceptions import DecathlonApiError, DecathlonAuthError, DecathlonCloudflareError

_LOGGER = logging.getLogger(__name__)

BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36"
    ),
    "DNT": "1",
    "sec-ch-ua": '"Chromium";v="158", "Not.A/Brand";v="24"',
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": '"macOS"',
}

_REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=30)


def _is_cloudflare_challenge(status: int, headers, body: str) -> bool:
    """Return True if the response appears to be a Cloudflare challenge."""
    if headers.get("cf-mitigated", "").lower() == "challenge":
        return True
    if status in (403, 503):
        snippet = body[:4000].lower()
        return (
            "just a moment..." in snippet
            or "attention required" in snippet
            or "_cf_chl_opt" in snippet
            or "cf-turnstile" in snippet
            or "challenge-platform" in snippet
        )
    return False


class DecathlonClient:
    """Client for the Decathlon website API."""

    def __init__(
        self,
        hass,
        username: str,
        language: str = DEFAULT_LANGUAGE,
        cookies: dict[str, dict[str, str]] | None = None,
    ) -> None:
        """Initialize the Decathlon client."""
        self.hass = hass
        self.username = username
        self.language = language or DEFAULT_LANGUAGE
        self.locale = f"{self.language}-{COUNTRY_CODE}"
        self._http: aiohttp.ClientSession | None = None
        self._cookies: dict[str, dict] = {
            "web": dict((cookies or {}).get("web", {})),
            "net": dict((cookies or {}).get("net", {})),
            "membership": dict((cookies or {}).get("membership", {})),
        }

    async def _get_http(self) -> aiohttp.ClientSession:
        """Return the aiohttp session, creating it if needed."""
        if self._http is None or self._http.closed:
            headers = {
                **BROWSER_HEADERS,
                "Accept-Language": f"{self.locale},{self.language};q=0.9,en;q=0.8",
            }
            self._http = aiohttp.ClientSession(
                headers=headers,
                cookie_jar=aiohttp.DummyCookieJar(),
                timeout=_REQUEST_TIMEOUT,
            )
        return self._http

    async def close(self) -> None:
        """Close the aiohttp session."""
        if self._http and not self._http.closed:
            await self._http.close()

    def get_session_cookies(self) -> dict[str, dict]:
        """Return a copy of stored domain-scoped cookies."""
        return {
            "web": dict(self._cookies["web"]),
            "net": dict(self._cookies["net"]),
            "membership": dict(self._cookies["membership"]),
        }

    def set_session_cookies(self, cookies: dict[str, dict]) -> None:
        """Restore domain-scoped cookies from storage."""
        self._cookies = {
            "web": dict(cookies.get("web", {})),
            "net": dict(cookies.get("net", {})),
            "membership": dict(cookies.get("membership", {})),
        }

    def has_web_session(self) -> bool:
        """Return True if a web session cookie is present."""
        web = self._cookies["web"]

        def _val(entry):
            return entry["value"] if isinstance(entry, dict) else entry

        return bool(
            any(
                e["name"] == "__Host-wnf.session"
                for e in web.values()
                if isinstance(e, dict)
            )
            or any(
                _val(e) == "true"
                for k, e in web.items()
                if (e["name"] if isinstance(e, dict) else k) == "wnf.has-auth-session"
            )
        )

    def _bucket_for_url(self, url: str) -> str:
        """Map a URL host to its cookie bucket."""
        host = (urllib.parse.urlparse(url).hostname or "").lower()
        if host == "decathlon.net" or host.endswith(".decathlon.net"):
            return "net"
        if host == "decathlon.com" or host.endswith(".decathlon.com"):
            return "membership"
        return "web"

    def _extract_cookies(self, url: str, response: aiohttp.ClientResponse) -> None:
        """Extract Set-Cookie headers into the appropriate domain bucket."""
        bucket = self._cookies[self._bucket_for_url(url)]
        for header in response.headers.getall("Set-Cookie", []):
            parts = [p.strip() for p in header.split(";")]
            if not parts or "=" not in parts[0]:
                continue
            key, val = parts[0].split("=", 1)
            key = key.strip()
            val = val.strip()
            attrs = {}
            for p in parts[1:]:
                k, _, v = p.partition("=")
                attrs[k.strip().lower()] = v.strip()
            path = attrs.get("path", "/")
            store_key = f"{key}@{path}"
            if "max-age" in attrs:
                try:
                    if int(attrs["max-age"]) <= 0:
                        bucket.pop(store_key, None)
                        continue
                except ValueError:
                    pass
            bucket[store_key] = {"name": key, "value": val, "path": path}

    def _cookie_header(self, url: str) -> str:
        """Build Cookie header for the target URL bucket, respecting path."""
        req_path = urllib.parse.urlparse(url).path or "/"
        bucket = self._cookies[self._bucket_for_url(url)]
        seen = set()
        parts = []
        for entry in bucket.values():
            if isinstance(entry, dict):
                name, val, cookie_path = (
                    entry["name"],
                    entry["value"],
                    entry.get("path", "/"),
                )
            else:
                name, val, cookie_path = entry, entry, "/"
            if req_path.startswith(cookie_path) and name not in seen:
                seen.add(name)
                parts.append(f"{name}={val}")
        return "; ".join(parts)

    def _check_cloudflare(
        self, resp: aiohttp.ClientResponse, body: str, url: str
    ) -> None:
        """Raise DecathlonCloudflareError when blocked by Cloudflare challenge."""
        if _is_cloudflare_challenge(resp.status, resp.headers, body):
            _LOGGER.warning("Cloudflare challenge detected for %s", url)
            raise DecathlonCloudflareError(
                f"Cloudflare challenge blocked request to {urllib.parse.urlparse(url).netloc}"
            )

    # --- Data fetching ---

    async def _fetch_json(
        self,
        url: str,
        extra_headers: dict[str, str] | None = None,
        allow_relogin: bool = True,
    ) -> dict:
        """Fetch JSON from Decathlon APIs."""
        http = await self._get_http()
        headers = {
            "Accept": "*/*",
            "Cookie": self._cookie_header(url),
            **(extra_headers or {}),
        }
        try:
            async with http.get(url, headers=headers, allow_redirects=False) as resp:
                self._extract_cookies(url, resp)
                body = await resp.text()
                self._check_cloudflare(resp, body, url)

                if resp.status in (401, 403, 302):
                    if allow_relogin:
                        _LOGGER.debug(
                            "Session expired for %s (HTTP %s)",
                            url,
                            resp.status,
                        )
                    raise DecathlonAuthError(f"Session expired (HTTP {resp.status})")

                if resp.status != 200:
                    raise DecathlonApiError(f"HTTP {resp.status} for {url}")

                try:
                    return json.loads(body)
                except json.JSONDecodeError as err:
                    raise DecathlonApiError(f"Invalid JSON from {url}") from err
        except aiohttp.ClientError as err:
            raise DecathlonApiError(f"Request failed: {err}") from err

    async def get_profile(self) -> dict:
        """Fetch Decathlon member profile."""
        url = f"{BASE_URL}/api/profile/me"
        return await self._fetch_json(
            url,
            extra_headers={
                "Referer": f"{BASE_URL}/{self.language}/account/myMeansOfPayment",
            },
        )

    async def get_wallet(self) -> dict:
        """Fetch Decathlon wallet (gift cards / loyalty vouchers)."""
        url = f"{BASE_URL}/web-engage/ajax/wallet"
        return await self._fetch_json(
            url,
            extra_headers={
                "Accept-Language": self.language,
                "Content-Type": "application/json",
                "dkt-ecom-country": COUNTRY_CODE,
                "dkt-ecom-origin": "web-navigate-front",
                "Referer": f"{BASE_URL}/{self.language}/account/myMeansOfPayment",
            },
        )

    async def get_dashboard(self) -> dict:
        """Fetch Decathlon dashboard (last purchase, order history)."""
        url = f"{BASE_URL}/web-engage/ajax/dashboard"
        return await self._fetch_json(
            url,
            extra_headers={
                "Accept-Language": self.language,
                "Content-Type": "application/json",
                "dkt-ecom-country": COUNTRY_CODE,
                "dkt-ecom-origin": "web-navigate-front",
                "Referer": f"{BASE_URL}/{self.language}/account/dashboard",
            },
        )

    async def get_membership(self) -> dict:
        """Fetch Decathlon membership data (loyalty points, profile)."""
        url = "https://accounts.decathlon.com/myaccount_bff/membership/session/initialization"
        return await self._fetch_json(
            url,
            extra_headers={
                "Accept-Language": f"{self.language}-{COUNTRY_CODE}",
                "Content-Type": "application/json",
                "Origin": "https://membership.decathlon.com",
                "Referer": "https://membership.decathlon.com/",
            },
            allow_relogin=False,
        )

    async def get_data(self, previous: dict | None = None) -> dict:
        """Fetch profile, wallet, dashboard and membership data."""
        if not self.has_web_session():
            raise DecathlonAuthError("No active session")

        result: dict = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        result["profile"] = await self.get_profile()
        result["wallet"] = await self.get_wallet()
        try:
            result["dashboard"] = await self.get_dashboard()
        except DecathlonApiError as err:
            _LOGGER.debug("Dashboard fetch failed (non-critical): %s", err)
            result["dashboard"] = previous.get("dashboard", {}) if previous else {}
        try:
            result["membership"] = await self.get_membership()
        except DecathlonApiError as err:
            _LOGGER.debug("Membership fetch failed (non-critical): %s", err)
            result["membership"] = previous.get("membership", {}) if previous else {}

        return result
