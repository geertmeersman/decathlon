"""Base entity for the Decathlon integration."""

from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import DecathlonCoordinator


class DecathlonEntity(CoordinatorEntity[DecathlonCoordinator]):
    """Base entity for Decathlon."""

    _attr_has_entity_name = True

    def __init__(
        self, coordinator: DecathlonCoordinator, unique_id_suffix: str
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        profile = (coordinator.data or {}).get("profile", {})
        member_id = (
            profile.get("loyaltyCardId")
            or profile.get("memberId")
            or coordinator.entry.unique_id
            or "unknown"
        )
        name = f"{profile.get('givenName', '')} {profile.get('familyName', '')}".strip()
        self._attr_unique_id = f"{DOMAIN}_{member_id}_{unique_id_suffix}"
        self._suggested_object_id = f"decathlon_{unique_id_suffix}"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, str(member_id))},
            "name": f"Decathlon ({name.title()})" if name else "Decathlon",
            "manufacturer": "Decathlon",
            "model": "Loyalty Account",
        }
