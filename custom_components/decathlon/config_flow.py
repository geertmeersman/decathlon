"""Config flow for Decathlon integration."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant import config_entries
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
import voluptuous as vol

from .client import DecathlonClient
from .const import (
    CONF_COOKIES,
    CONF_LANGUAGE,
    DEFAULT_LANGUAGE,
    DOMAIN,
    SUPPORTED_LANGUAGES,
)
from .exceptions import (
    DecathlonAuthError,
    DecathlonChallengeError,
    DecathlonCloudflareError,
    DecathlonPasswordResetError,
)

_LOGGER = logging.getLogger(__name__)


class DecathlonConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Decathlon."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            username = user_input[CONF_USERNAME].strip()
            password = user_input[CONF_PASSWORD]
            language = user_input.get(CONF_LANGUAGE, DEFAULT_LANGUAGE)
            client = DecathlonClient(self.hass, username, password, language=language)

            try:
                await client.login()
                profile = await client.get_profile(allow_relogin=False)
                cookies = client.get_session_cookies()
                unique_id = str(
                    profile.get("loyaltyCardId")
                    or profile.get("memberId")
                    or username.lower()
                )
                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured()

                return self.async_create_entry(
                    title=f"Decathlon ({username})",
                    data={
                        CONF_USERNAME: username,
                        CONF_PASSWORD: password,
                        CONF_LANGUAGE: language,
                        CONF_COOKIES: cookies,
                    },
                )
            except DecathlonPasswordResetError as err:
                _LOGGER.error("Decathlon password reset required: %s", err)
                errors["base"] = "password_reset_required"
            except DecathlonChallengeError as err:
                _LOGGER.error("Decathlon interactive challenge required: %s", err)
                errors["base"] = "challenge_required"
            except DecathlonAuthError as err:
                _LOGGER.error("Decathlon login failed: %s", err)
                errors["base"] = "invalid_auth"
            except DecathlonCloudflareError as err:
                _LOGGER.error("Decathlon blocked by Cloudflare: %s", err)
                errors["base"] = "cloudflare_blocked"
            except Exception as err:  # noqa: BLE001
                _LOGGER.exception("Unexpected Decathlon login error: %s", err)
                errors["base"] = "cannot_connect"
            finally:
                await client.close()

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_USERNAME): str,
                    vol.Required(CONF_PASSWORD): str,
                    vol.Required(CONF_LANGUAGE, default=DEFAULT_LANGUAGE): vol.In(
                        SUPPORTED_LANGUAGES
                    ),
                }
            ),
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: dict[str, Any]
    ) -> config_entries.ConfigFlowResult:
        """Handle re-authentication."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Confirm re-authentication with updated credentials."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}

        if user_input is not None:
            username = entry.data[CONF_USERNAME]
            password = user_input[CONF_PASSWORD]
            language = entry.data.get(CONF_LANGUAGE, DEFAULT_LANGUAGE)
            client = DecathlonClient(self.hass, username, password, language=language)

            try:
                await client.login()
                cookies = client.get_session_cookies()
                self.hass.config_entries.async_update_entry(
                    entry,
                    data={
                        **entry.data,
                        CONF_PASSWORD: password,
                        CONF_COOKIES: cookies,
                    },
                )
                await self.hass.config_entries.async_reload(entry.entry_id)
                return self.async_abort(reason="reauth_successful")
            except DecathlonPasswordResetError as err:
                _LOGGER.error("Decathlon password reset required: %s", err)
                errors["base"] = "password_reset_required"
            except DecathlonChallengeError as err:
                _LOGGER.error("Decathlon interactive challenge required: %s", err)
                errors["base"] = "challenge_required"
            except DecathlonAuthError as err:
                _LOGGER.error("Decathlon re-auth failed: %s", err)
                errors["base"] = "invalid_auth"
            except DecathlonCloudflareError as err:
                _LOGGER.error("Decathlon re-auth blocked by Cloudflare: %s", err)
                errors["base"] = "cloudflare_blocked"
            except Exception as err:  # noqa: BLE001
                _LOGGER.exception("Unexpected Decathlon re-auth error: %s", err)
                errors["base"] = "cannot_connect"
            finally:
                await client.close()

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_PASSWORD): str,
                }
            ),
            description_placeholders={"username": entry.data[CONF_USERNAME]},
            errors=errors,
        )
