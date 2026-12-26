"""Coordinator for the Decathlon integration."""

from __future__ import annotations

from datetime import timedelta
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .client import DecathlonClient
from .const import CONF_COOKIES, DEFAULT_SCAN_INTERVAL, DOMAIN
from .exceptions import (
    DecathlonApiError,
    DecathlonAuthError,
    DecathlonCloudflareError,
)

_LOGGER = logging.getLogger(__name__)
STORAGE_VERSION = 1


class DecathlonCoordinator(DataUpdateCoordinator[dict]):
    """Coordinator to fetch data from the Decathlon API."""

    def __init__(
        self,
        hass: HomeAssistant,
        client: DecathlonClient,
        entry: ConfigEntry,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=DEFAULT_SCAN_INTERVAL),
            config_entry=entry,
        )
        self.client = client
        self.entry = entry
        self._store = Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}.data")

    async def async_force_refresh(self) -> None:
        """Force a full data refresh."""
        await self.async_request_refresh()

    async def async_load_stored_data(self) -> None:
        """Load persisted data from storage into self.data on startup."""
        stored = await self._store.async_load()
        if isinstance(stored, dict):
            self.data = stored
            _LOGGER.debug("Loaded stored data (%d keys)", len(stored))

    async def _async_update_data(self) -> dict:
        """Fetch data from the Decathlon API."""
        try:
            data = await self.client.get_data(previous=self.data)

            # Persist updated session cookies if they changed
            new_cookies = self.client.get_session_cookies()
            if new_cookies != self.entry.data.get(CONF_COOKIES):
                self.hass.config_entries.async_update_entry(
                    self.entry,
                    data={
                        **self.entry.data,
                        CONF_COOKIES: new_cookies,
                    },
                )
                _LOGGER.debug("Updated session cookies in config entry")

            await self._store.async_save(data)
            return data

        except DecathlonAuthError as err:
            raise ConfigEntryAuthFailed(err) from err
        except DecathlonCloudflareError as err:
            if self.data:
                _LOGGER.warning("Cloudflare challenge, returning stored data: %s", err)
                return self.data
            raise UpdateFailed(f"Cloudflare challenge: {err}") from err
        except DecathlonApiError as err:
            if self.data:
                _LOGGER.warning("API error, returning stored data: %s", err)
                return self.data
            raise UpdateFailed(f"API error: {err}") from err
        except Exception as err:
            if self.data:
                _LOGGER.warning("Unexpected error, returning stored data: %s", err)
                return self.data
            raise UpdateFailed(f"Unexpected error: {err}") from err
