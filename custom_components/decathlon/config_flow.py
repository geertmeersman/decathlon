"""Config flow for Decathlon integration."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant import config_entries
from homeassistant.const import CONF_USERNAME
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
import requests
import voluptuous as vol

from .const import (
    AUTH_SERVICE_DEFAULT_URL,
    AUTH_SERVICE_LOGIN_PATH,
    AUTH_SERVICE_OTP_PATH,
    CONF_API_KEY,
    CONF_AUTH_SERVICE,
    CONF_AUTH_SERVICE_URL,
    CONF_COOKIES,
    CONF_LANGUAGE,
    DEFAULT_LANGUAGE,
    DOMAIN,
    SUPPORTED_LANGUAGES,
)

_LOGGER = logging.getLogger(__name__)

_AUTH_SERVICE_SCHEMA = vol.Schema(
    {
        vol.Required(
            CONF_AUTH_SERVICE_URL, default=AUTH_SERVICE_DEFAULT_URL
        ): TextSelector(TextSelectorConfig(type=TextSelectorType.URL)),
        vol.Required(CONF_API_KEY): TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD)
        ),
        vol.Required(CONF_USERNAME): TextSelector(
            TextSelectorConfig(type=TextSelectorType.EMAIL)
        ),
        vol.Required("password"): TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD)
        ),
        vol.Required(CONF_LANGUAGE, default=DEFAULT_LANGUAGE): vol.In(
            SUPPORTED_LANGUAGES
        ),
    }
)

_OTP_SCHEMA = vol.Schema(
    {
        vol.Required("otp_code"): TextSelector(
            TextSelectorConfig(type=TextSelectorType.NUMBER)
        ),
    }
)


def _auth_service_start(
    base_url: str, api_key: str, email: str, language: str, password: str = ""
) -> str:
    """Start Decathlon login via auth-service, return session_id."""
    url = f"{base_url.rstrip('/')}{AUTH_SERVICE_LOGIN_PATH}"
    _LOGGER.debug("[decathlon|auth_service] POST %s (email=%s)", url, email)
    try:
        r = requests.post(
            url,
            headers={"X-API-Key": api_key},
            json={"email": email, "password": password, "language": language},
            timeout=60,
        )
    except requests.RequestException as err:
        raise ConnectionError(f"Auth-service unreachable: {err}") from err
    if r.status_code != 200:
        raise ConnectionError(f"Auth-service HTTP {r.status_code}: {r.text[:200]}")
    data = r.json()
    if data.get("error"):
        raise ValueError(data["error"])
    return data["session_id"]


def _auth_service_otp(
    base_url: str, api_key: str, session_id: str, otp_code: str
) -> dict:
    """Submit OTP to auth-service, return cookies dict."""
    url = f"{base_url.rstrip('/')}{AUTH_SERVICE_OTP_PATH}"
    _LOGGER.debug("[decathlon|auth_service] OTP POST %s", url)
    try:
        r = requests.post(
            url,
            headers={"X-API-Key": api_key},
            json={"session_id": session_id, "code": otp_code.strip()},
            timeout=60,
        )
    except requests.RequestException as err:
        raise ConnectionError(f"Auth-service unreachable: {err}") from err
    if r.status_code == 404:
        raise KeyError("Session expired or not found")
    if r.status_code != 200:
        raise ConnectionError(f"Auth-service HTTP {r.status_code}: {r.text[:200]}")
    data = r.json()
    if data.get("error"):
        raise ValueError(data["error"])
    return data


def _cookies_from_auth_service(data: dict) -> dict:
    """Convert auth-service response to client cookie format."""
    net = {}
    web = {}
    membership = {}
    if st := data.get("session_token"):
        net["session_token@/"] = {"name": "session_token", "value": st, "path": "/"}
    for name, value in (data.get("login_cookies") or {}).items():
        if name != "session_token":
            net[f"{name}@/"] = {"name": name, "value": value, "path": "/"}
    for name, value in (data.get("web_cookies") or {}).items():
        web[f"{name}@/"] = {"name": name, "value": value, "path": "/"}
    for name, value in (data.get("membership_cookies") or {}).items():
        membership[f"{name}@/"] = {"name": name, "value": value, "path": "/"}
    return {"web": web, "net": net, "membership": membership}


class DecathlonConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Decathlon."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize."""
        self._auth_service_url: str = ""
        self._api_key: str = ""
        self._email: str = ""
        self._password: str = ""
        self._language: str = DEFAULT_LANGUAGE
        self._session_id: str = ""

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        """Let the user pick a login method."""
        return self.async_show_menu(
            step_id="user",
            menu_options=["auth_service"],
        )

    async def async_step_auth_service(self, user_input: dict[str, Any] | None = None):
        """Start login via auth-service."""
        errors: dict[str, str] = {}
        if user_input is not None:
            self._auth_service_url = user_input[CONF_AUTH_SERVICE_URL].strip()
            self._api_key = user_input[CONF_API_KEY].strip()
            self._email = user_input[CONF_USERNAME].strip()
            self._language = user_input.get(CONF_LANGUAGE, DEFAULT_LANGUAGE)
            self._password = user_input.get("password", "")
            try:
                self._session_id = await self.hass.async_add_executor_job(
                    _auth_service_start,
                    self._auth_service_url,
                    self._api_key,
                    self._email,
                    self._language,
                    self._password,
                )
                return await self.async_step_otp()
            except Exception as err:  # noqa: BLE001
                _LOGGER.error("[decathlon|auth_service] start failed: %s", err)
                errors["base"] = "cannot_connect"

        return self.async_show_form(
            step_id="auth_service",
            data_schema=_AUTH_SERVICE_SCHEMA,
            errors=errors,
        )

    async def async_step_otp(self, user_input: dict[str, Any] | None = None):
        """Submit OTP code."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                data = await self.hass.async_add_executor_job(
                    _auth_service_otp,
                    self._auth_service_url,
                    self._api_key,
                    self._session_id,
                    user_input["otp_code"],
                )
                cookies = _cookies_from_auth_service(data)
                unique_id = self._email.lower()
                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"Decathlon ({self._email})",
                    data={
                        CONF_USERNAME: self._email,
                        CONF_LANGUAGE: self._language,
                        CONF_COOKIES: cookies,
                        CONF_AUTH_SERVICE: {
                            CONF_AUTH_SERVICE_URL: self._auth_service_url,
                            CONF_API_KEY: self._api_key,
                            "password": self._password,
                        },
                    },
                )
            except KeyError as err:
                _LOGGER.error("[decathlon|otp] session expired: %s", err)
                errors["base"] = "cannot_connect"
            except Exception as err:  # noqa: BLE001
                _LOGGER.error("[decathlon|otp] failed: %s", err)
                errors["base"] = "invalid_auth"

        return self.async_show_form(
            step_id="otp",
            data_schema=_OTP_SCHEMA,
            errors=errors,
            description_placeholders={"email": self._email},
        )

    async def async_step_reauth(self, entry_data: dict[str, Any]):
        """Handle re-authentication."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None):
        """Re-auth via auth-service."""
        entry = self._get_reauth_entry()
        auth_service = entry.data.get(CONF_AUTH_SERVICE, {})
        errors: dict[str, str] = {}

        if user_input is not None:
            self._auth_service_url = user_input.get(
                CONF_AUTH_SERVICE_URL,
                auth_service.get(CONF_AUTH_SERVICE_URL, AUTH_SERVICE_DEFAULT_URL),
            ).strip()
            self._api_key = user_input.get(
                CONF_API_KEY, auth_service.get(CONF_API_KEY, "")
            ).strip()
            self._email = entry.data[CONF_USERNAME]
            self._language = entry.data.get(CONF_LANGUAGE, DEFAULT_LANGUAGE)
            self._password = auth_service.get("password", "")
            try:
                self._session_id = await self.hass.async_add_executor_job(
                    _auth_service_start,
                    self._auth_service_url,
                    self._api_key,
                    self._email,
                    self._language,
                    self._password,
                )
                return await self.async_step_reauth_otp()
            except Exception as err:  # noqa: BLE001
                _LOGGER.error("[decathlon|reauth] start failed: %s", err)
                errors["base"] = "cannot_connect"

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_AUTH_SERVICE_URL,
                        default=auth_service.get(
                            CONF_AUTH_SERVICE_URL, AUTH_SERVICE_DEFAULT_URL
                        ),
                    ): str,
                    vol.Required(
                        CONF_API_KEY, default=auth_service.get(CONF_API_KEY, "")
                    ): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
                }
            ),
            description_placeholders={"username": entry.data[CONF_USERNAME]},
            errors=errors,
        )

    async def async_step_reauth_otp(self, user_input: dict[str, Any] | None = None):
        """Submit OTP for re-auth."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                data = await self.hass.async_add_executor_job(
                    _auth_service_otp,
                    self._auth_service_url,
                    self._api_key,
                    self._session_id,
                    user_input["otp_code"],
                )
                cookies = _cookies_from_auth_service(data)
                self.hass.config_entries.async_update_entry(
                    entry,
                    data={
                        **entry.data,
                        CONF_COOKIES: cookies,
                        CONF_AUTH_SERVICE: {
                            **entry.data.get(CONF_AUTH_SERVICE, {}),
                            CONF_AUTH_SERVICE_URL: self._auth_service_url,
                            CONF_API_KEY: self._api_key,
                        },
                    },
                )
                await self.hass.config_entries.async_reload(entry.entry_id)
                return self.async_abort(reason="reauth_successful")
            except Exception as err:  # noqa: BLE001
                _LOGGER.error("[decathlon|reauth_otp] failed: %s", err)
                errors["base"] = "invalid_auth"

        return self.async_show_form(
            step_id="reauth_otp",
            data_schema=_OTP_SCHEMA,
            errors=errors,
            description_placeholders={"email": entry.data[CONF_USERNAME]},
        )
