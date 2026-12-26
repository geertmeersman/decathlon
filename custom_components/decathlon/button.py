"""Button platform for the Decathlon integration."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import DecathlonCoordinator
from .entity import DecathlonEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Decathlon buttons."""
    coordinator: DecathlonCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([DecathlonRefreshButton(coordinator)])


class DecathlonRefreshButton(DecathlonEntity, ButtonEntity):
    """Button to trigger a data refresh."""

    _attr_translation_key = "refresh"
    _attr_icon = "mdi:refresh"

    def __init__(self, coordinator: DecathlonCoordinator) -> None:
        """Initialize the refresh button."""
        super().__init__(coordinator, "refresh")

    async def async_press(self) -> None:
        """Handle button press."""
        await self.coordinator.async_force_refresh()
