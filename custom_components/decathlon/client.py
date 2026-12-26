"""Client for the Decathlon Belgium website API."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import logging
import urllib.parse
import uuid

import aiohttp

from .const import (
    BASE_URL,
    COUNTRY_CODE,
    DEFAULT_LANGUAGE,
    LOGIN_API_KEY,
    LOGIN_BASE_URL,
    OAUTH_CLIENT_ID,
    OAUTH_GLOBAL_BASE_URL,
)
from .exceptions import (
    DecathlonApiError,
    DecathlonAuthError,
    DecathlonChallengeError,
    DecathlonCloudflareError,
    DecathlonPasswordResetError,
)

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


def _safe_error_detail(body: str, content_type: str) -> str:
    """Return a concise, non-sensitive summary of an HTTP error response."""
    if not body:
        return "<empty>"
    if "json" in (content_type or "").lower() or body.lstrip().startswith("{"):
        try:
            data = json.loads(body)
        except json.JSONDecodeError:
            data = None
        if isinstance(data, dict):
            safe_keys = (
                "error",
                "error_description",
                "code",
                "message",
                "status",
                "type",
                "reason",
            )
            picked = {k: data[k] for k in safe_keys if k in data}
            if picked:
                return json.dumps(picked)
            return f"json_keys={sorted(data.keys())}"
    if "html" in (content_type or "").lower() or "<html" in body[:500].lower():
        return f"html_len={len(body)}"
    return body[:200].replace("\n", " ")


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
    """Client for the Decathlon website API using OAuth 2.0 + PKCE web session auth."""

    def __init__(
        self,
        hass,
        username: str,
        password: str,
        language: str = DEFAULT_LANGUAGE,
        cookies: dict[str, dict[str, str]] | None = None,
    ) -> None:
        """Initialize the Decathlon client."""
        self.hass = hass
        self.username = username
        self.password = password
        self.language = language or DEFAULT_LANGUAGE
        self.locale = f"{self.language}-{COUNTRY_CODE}"
        self._http: aiohttp.ClientSession | None = None
        self._cookies: dict[str, dict[str, str]] = {
            "web": dict((cookies or {}).get("web", {})),
            "net": dict((cookies or {}).get("net", {})),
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

    def get_session_cookies(self) -> dict[str, dict[str, str]]:
        """Return a copy of stored domain-scoped cookies."""
        return {
            "web": dict(self._cookies["web"]),
            "net": dict(self._cookies["net"]),
        }

    def set_session_cookies(self, cookies: dict[str, dict[str, str]]) -> None:
        """Restore domain-scoped cookies from storage."""
        self._cookies = {
            "web": dict(cookies.get("web", {})),
            "net": dict(cookies.get("net", {})),
        }

    def has_web_session(self) -> bool:
        """Return True if a web session cookie is present."""
        web = self._cookies["web"]
        return bool(
            web.get("__Host-wnf.session") or web.get("wnf.has-auth-session") == "true"
        )

    def _bucket_for_url(self, url: str) -> str:
        """Map a URL host to its cookie bucket."""
        host = (urllib.parse.urlparse(url).hostname or "").lower()
        if host.endswith("decathlon.net"):
            return "net"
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
            attrs = {p.split("=", 1)[0].strip().lower(): p for p in parts[1:]}
            if "max-age" in attrs:
                try:
                    if int(attrs["max-age"].split("=", 1)[1].strip()) <= 0:
                        bucket.pop(key, None)
                        continue
                except (IndexError, ValueError):
                    pass
            bucket[key] = val

    def _cookie_header(self, url: str) -> str:
        """Build Cookie header for the target URL bucket."""
        bucket = self._cookies[self._bucket_for_url(url)]
        return "; ".join(f"{k}={v}" for k, v in bucket.items())

    def _login_api_headers(
        self, correlation_id: str, referer: str, content_type: str
    ) -> dict[str, str]:
        """Return common headers for login.decathlon.net API calls."""
        return {
            "Accept": "application/json, text/plain, */*",
            "Content-Type": content_type,
            "Origin": LOGIN_BASE_URL,
            "Referer": referer,
            "x-api-key": LOGIN_API_KEY,
            "x-architecture-routing": "proxy",
            "x-correlation-id": correlation_id,
            "x-requested-with": "XMLHttpRequest",
            "x-selected-country": COUNTRY_CODE,
            "x-selected-language": self.language,
            "Cookie": self._cookie_header(LOGIN_BASE_URL),
        }

    def _resolve_location(self, base_url: str, location: str) -> str:
        """Resolve relative Location headers."""
        return urllib.parse.urljoin(base_url, location)

    def _build_continue_url(self, authorize_url: str) -> str:
        """Build api-global authorize continuation URL from the EU authorize URL."""
        parsed = urllib.parse.urlparse(authorize_url)
        query_items = urllib.parse.parse_qsl(parsed.query, keep_blank_values=True)
        filtered = [(k, v) for k, v in query_items if k != "consent_token"]
        query = urllib.parse.urlencode(filtered)
        return f"{OAUTH_GLOBAL_BASE_URL}/connect/oauth/authorize?{query}&continue"

    def _check_cloudflare(
        self, resp: aiohttp.ClientResponse, body: str, url: str
    ) -> None:
        """Raise DecathlonCloudflareError when blocked by Cloudflare challenge."""
        if _is_cloudflare_challenge(resp.status, resp.headers, body):
            _LOGGER.warning("Cloudflare challenge detected for %s", url)
            raise DecathlonCloudflareError(
                f"Cloudflare challenge blocked request to {urllib.parse.urlparse(url).netloc}"
            )

    # --- Login Flow ---

    async def login(self) -> None:
        """Authenticate via the Decathlon web OAuth 2.0 + PKCE flow."""
        http = await self._get_http()
        # Preserve Cloudflare cookies if present, clear stale auth cookies
        prev_cf = {
            k: v
            for k, v in self._cookies["web"].items()
            if k in ("cf_clearance", "__cf_bm", "_cfuvid")
        }
        self._cookies = {"web": prev_cf, "net": {}}

        callback_path = f"/{self.language}/account/dashboard"
        signin_url = (
            f"{BASE_URL}/api/auth/signin/dkt-login"
            f"?locale={urllib.parse.quote(self.locale)}"
            f"&callbackUrl={urllib.parse.quote(callback_path, safe='')}"
        )

        # Step 1: Start NextAuth signin -> api-eu authorize redirect
        async with http.get(
            signin_url,
            allow_redirects=False,
            headers={
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Referer": f"{BASE_URL}/{self.language}",
                "Cookie": self._cookie_header(signin_url),
            },
        ) as resp:
            self._extract_cookies(signin_url, resp)
            authorize_url = resp.headers.get("Location", "")
            if not authorize_url:
                body = await resp.text()
                self._check_cloudflare(resp, body, signin_url)
                raise DecathlonAuthError(
                    f"Missing OAuth authorize redirect (HTTP {resp.status})"
                )
            authorize_url = self._resolve_location(signin_url, authorize_url)

        continue_url = self._build_continue_url(authorize_url)

        # Step 2: Load api-eu authorize -> login.decathlon.net redirect
        async with http.get(
            authorize_url,
            allow_redirects=False,
            headers={
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Referer": f"{BASE_URL}/",
                "Cookie": self._cookie_header(authorize_url),
            },
        ) as resp:
            self._extract_cookies(authorize_url, resp)
            login_url = resp.headers.get("Location", "")
            if not login_url:
                body = await resp.text()
                self._check_cloudflare(resp, body, authorize_url)
                raise DecathlonAuthError(
                    f"Missing login redirect from OAuth authorize (HTTP {resp.status})"
                )
            login_url = self._resolve_location(authorize_url, login_url)

        login_qs = urllib.parse.parse_qs(urllib.parse.urlparse(login_url).query)
        correlation_id = login_qs.get("correlation_id", [str(uuid.uuid4())])[0]
        client_id = login_qs.get("client_id", [OAUTH_CLIENT_ID])[0]
        ui_locales = f"{self.language}_{COUNTRY_CODE}"
        login_referer = (
            f"{LOGIN_BASE_URL}/?client_id={urllib.parse.quote(client_id)}"
            f"&ui_locales={urllib.parse.quote(ui_locales)}"
        )

        # Step 3: Load login page to initialize SESSION / sticky cookies
        async with http.get(
            login_url,
            allow_redirects=True,
            headers={
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Referer": f"{BASE_URL}/",
                "Cookie": self._cookie_header(login_url),
            },
        ) as resp:
            self._extract_cookies(str(resp.url), resp)
            body = await resp.text()
            self._check_cloudflare(resp, body, str(resp.url))

        # Step 4: Email lookup
        lookup_url = (
            f"{LOGIN_BASE_URL}/connect/lookup?client_id={urllib.parse.quote(client_id)}"
        )
        lookup_headers = {
            **self._login_api_headers(
                correlation_id, login_referer, "application/json"
            ),
            "sec-fetch-dest": "empty",
            "sec-fetch-mode": "cors",
            "sec-fetch-site": "same-origin",
        }
        _LOGGER.debug(
            "Step 4 lookup: net cookie names=%s",
            sorted(self._cookies["net"].keys()),
        )
        async with http.post(
            lookup_url,
            json={"email": self.username},
            headers=lookup_headers,
        ) as resp:
            self._extract_cookies(lookup_url, resp)
            body = await resp.text()
            self._check_cloudflare(resp, body, lookup_url)
            if resp.status >= 400:
                detail = _safe_error_detail(body, resp.headers.get("content-type", ""))
                raise DecathlonAuthError(
                    f"Email lookup failed (HTTP {resp.status}): {detail}"
                )
            try:
                lookup_data = json.loads(body) if body.strip() else {}
            except json.JSONDecodeError:
                lookup_data = {}
            if isinstance(lookup_data, dict):
                _LOGGER.debug(
                    "Email lookup completed (HTTP %s, force_password_reset=%s, login_verified=%s, has_challenge=%s, net cookies=%s)",
                    resp.status,
                    lookup_data.get("force_password_reset"),
                    lookup_data.get("login_verified"),
                    bool(lookup_data.get("captcha_otp_challenge")),
                    sorted(self._cookies["net"].keys()),
                )
                if lookup_data.get("force_password_reset"):
                    raise DecathlonPasswordResetError(
                        "Decathlon requires a password reset for this account before logging in"
                    )
                if lookup_data.get("captcha_otp_challenge"):
                    raise DecathlonChallengeError(
                        "Decathlon requires an interactive captcha/OTP challenge"
                    )
            else:
                _LOGGER.debug(
                    "Email lookup completed (HTTP %s, net cookies=%s)",
                    resp.status,
                    sorted(self._cookies["net"].keys()),
                )

        # Step 5: Password login
        connect_login_url = (
            f"{LOGIN_BASE_URL}/connect/login?client_id={urllib.parse.quote(client_id)}"
        )
        form_data = urllib.parse.urlencode(
            {
                "password": self.password,
                "login_type": "email",
            }
        )
        login_headers = {
            **self._login_api_headers(
                correlation_id,
                login_referer,
                "application/x-www-form-urlencoded",
            ),
            "sec-fetch-dest": "empty",
            "sec-fetch-mode": "cors",
            "sec-fetch-site": "same-origin",
        }
        async with http.post(
            connect_login_url,
            data=form_data,
            headers=login_headers,
        ) as resp:
            self._extract_cookies(connect_login_url, resp)
            body = await resp.text()
            self._check_cloudflare(resp, body, connect_login_url)
            if resp.status in (401, 403):
                detail = _safe_error_detail(body, resp.headers.get("content-type", ""))
                raise DecathlonAuthError(
                    f"Login rejected (HTTP {resp.status}, cf_mitigated={resp.headers.get('cf-mitigated')}, ct={resp.headers.get('content-type')}): {detail}"
                )
            if resp.status >= 400:
                detail = _safe_error_detail(body, resp.headers.get("content-type", ""))
                raise DecathlonAuthError(f"Login failed (HTTP {resp.status}): {detail}")
            try:
                parsed_body = json.loads(body) if body.strip() else {}
            except json.JSONDecodeError:
                parsed_body = {}
            if isinstance(parsed_body, dict) and parsed_body.get("error"):
                raise DecathlonAuthError(f"Login error: {parsed_body.get('error')}")
            _LOGGER.debug("Password login step completed (HTTP %s)", resp.status)

        # Step 6: Complete OAuth continuation (handles login.decathlon.net /connect/redirect hop)
        callback_url = None
        for _ in range(6):
            async with http.post(
                continue_url,
                data="",
                allow_redirects=False,
                headers={
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                    "Content-Type": "application/x-www-form-urlencoded",
                    "Origin": LOGIN_BASE_URL,
                    "Referer": f"{LOGIN_BASE_URL}/",
                    "Cookie": self._cookie_header(continue_url),
                },
            ) as resp:
                self._extract_cookies(continue_url, resp)
                location = resp.headers.get("Location", "")
                if not location:
                    body = await resp.text()
                    self._check_cloudflare(resp, body, continue_url)
                    raise DecathlonAuthError(
                        f"OAuth continue did not redirect (HTTP {resp.status})"
                    )
                next_url = self._resolve_location(continue_url, location)

            if "/api/auth/callback/dkt-login" in next_url and "code=" in next_url:
                callback_url = next_url
                break

            if urllib.parse.urlparse(next_url).hostname == "login.decathlon.net":
                async with http.get(
                    next_url,
                    allow_redirects=False,
                    headers={
                        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                        "Referer": f"{LOGIN_BASE_URL}/",
                        "Cookie": self._cookie_header(next_url),
                    },
                ) as resp:
                    self._extract_cookies(next_url, resp)

                redirect_api_url = (
                    f"{LOGIN_BASE_URL}/connect/redirect"
                    f"?client_id={urllib.parse.quote(client_id)}"
                )
                async with http.post(
                    redirect_api_url,
                    json={},
                    headers=self._login_api_headers(
                        correlation_id, next_url, "application/json"
                    ),
                ) as resp:
                    self._extract_cookies(redirect_api_url, resp)
                    body = await resp.text()
                    self._check_cloudflare(resp, body, redirect_api_url)
                    if resp.status >= 400:
                        raise DecathlonAuthError(
                            f"Login redirect step failed (HTTP {resp.status})"
                        )
                continue

            raise DecathlonAuthError(
                f"Unexpected OAuth redirect host: {urllib.parse.urlparse(next_url).hostname}"
            )

        if not callback_url:
            raise DecathlonAuthError("Could not obtain Decathlon OAuth callback URL")

        # Step 7 & 8: Call callback and follow post-login redirects on www.decathlon.be
        current_url = callback_url
        for _ in range(6):
            async with http.get(
                current_url,
                allow_redirects=False,
                headers={
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                    "Referer": f"{LOGIN_BASE_URL}/",
                    "Cookie": self._cookie_header(current_url),
                },
            ) as resp:
                self._extract_cookies(current_url, resp)
                location = resp.headers.get("Location", "")
                if resp.status in (301, 302, 303, 307, 308) and location:
                    next_url = self._resolve_location(current_url, location)
                    if (
                        urllib.parse.urlparse(next_url).hostname
                        != urllib.parse.urlparse(BASE_URL).hostname
                    ):
                        break
                    current_url = next_url
                    continue
                if resp.status >= 400:
                    body = await resp.text()
                    self._check_cloudflare(resp, body, current_url)
                break

        if not self.has_web_session():
            raise DecathlonAuthError("Login completed without receiving session cookie")

        _LOGGER.info("Decathlon login successful")

    # --- Data fetching ---

    async def _fetch_json(
        self,
        url: str,
        extra_headers: dict[str, str] | None = None,
        allow_relogin: bool = True,
    ) -> dict:
        """Fetch JSON from www.decathlon.be with automatic re-login on 401."""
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
                            "Session expired for %s (HTTP %s), attempting re-login",
                            url,
                            resp.status,
                        )
                        await self.login()
                        return await self._fetch_json(
                            url, extra_headers=extra_headers, allow_relogin=False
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

    async def get_profile(self, allow_relogin: bool = True) -> dict:
        """Fetch Decathlon member profile."""
        url = f"{BASE_URL}/api/profile/me"
        return await self._fetch_json(
            url,
            extra_headers={
                "Referer": f"{BASE_URL}/{self.language}/account/myMeansOfPayment",
            },
            allow_relogin=allow_relogin,
        )

    async def get_wallet(self, allow_relogin: bool = True) -> dict:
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
            allow_relogin=allow_relogin,
        )

    async def get_data(self, previous: dict | None = None) -> dict:
        """Fetch profile and wallet data."""
        if not self.has_web_session():
            await self.login()

        result: dict = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        result["profile"] = await self.get_profile()
        result["wallet"] = await self.get_wallet()

        return result
