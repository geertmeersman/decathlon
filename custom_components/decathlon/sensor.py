"""Sensors for the Decathlon integration."""

from __future__ import annotations

from datetime import datetime, timezone
import logging

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CURRENCY_EURO
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import DecathlonCoordinator
from .entity import DecathlonEntity

_LOGGER = logging.getLogger(__name__)


def _days_until(iso_datetime: str | None) -> int | None:
    """Return number of whole days remaining until an ISO timestamp."""
    if not iso_datetime:
        return None
    try:
        dt = datetime.fromisoformat(iso_datetime.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        delta = dt - datetime.now(timezone.utc)
        return max(0, delta.days)
    except (ValueError, TypeError):
        return None


def _is_active_card(card: dict) -> bool:
    """Return True if a voucher/gift card is active with positive balance."""
    if card.get("expired", False):
        return False
    remaining = card.get("remainingAmount", 0) or 0
    return remaining > 0


def _serialize_card(card: dict) -> dict:
    """Convert raw API giftCard entry to clean sensor attributes."""
    exp_date = card.get("expirationDate")
    return {
        "id": card.get("id"),
        "display_token": card.get("displayToken"),
        "remaining_amount": card.get("remainingAmount"),
        "base_amount": card.get("baseAmount"),
        "currency": card.get("currency", CURRENCY_EURO),
        "expiration_date": exp_date,
        "days_until_expiration": _days_until(exp_date),
        "is_from_loyalty": bool(card.get("isFromLoyalty", False)),
        "expire_soon": bool(card.get("expireSoon", False)),
        "expired": bool(card.get("expired", False)),
        "barcode": card.get("barcode"),
        "image": card.get("pixl"),
    }


def _wallet_cards(coordinator: DecathlonCoordinator) -> list[dict]:
    """Return all giftCards from coordinator data."""
    wallet = (coordinator.data or {}).get("wallet", {})
    cards = wallet.get("giftCards", [])
    return cards if isinstance(cards, list) else []


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Decathlon sensors."""
    coordinator: DecathlonCoordinator = hass.data[DOMAIN][entry.entry_id]

    async_add_entities(
        [
            DecathlonProfileSensor(coordinator),
            DecathlonLoyaltyPointsSensor(coordinator),
            DecathlonVoucherCountSensor(coordinator),
            DecathlonVoucherBalanceSensor(coordinator),
            DecathlonVouchersExpiringSoonSensor(coordinator),
            DecathlonLoyaltyVoucherCountSensor(coordinator),
            DecathlonLoyaltyVoucherBalanceSensor(coordinator),
            DecathlonLastPurchaseSensor(coordinator),
            DecathlonPurchaseCountSensor(coordinator),
        ]
    )


class DecathlonProfileSensor(DecathlonEntity, SensorEntity):
    """Sensor for Decathlon profile info."""

    _attr_translation_key = "profile"
    _attr_icon = "mdi:account-card"
    _attr_state_class = None
    _unrecorded_attributes = frozenset({"first_name", "last_name", "birth_date", "gender", "email", "member_id", "loyalty_card_id", "is_business"})

    def __init__(self, coordinator: DecathlonCoordinator) -> None:
        """Initialize the profile sensor."""
        super().__init__(coordinator, "profile")

    @property
    def native_value(self) -> str | None:
        """Return the loyalty card ID."""
        profile = (self.coordinator.data or {}).get("profile", {})
        return profile.get("loyaltyCardId")

    @property
    def extra_state_attributes(self) -> dict:
        """Return profile attributes."""
        profile = (self.coordinator.data or {}).get("profile", {})
        return {
            "first_name": profile.get("givenName"),
            "last_name": profile.get("familyName"),
            "birth_date": profile.get("birthDate"),
            "gender": profile.get("gender"),
            "email": profile.get("email"),
            "member_id": profile.get("memberId"),
            "loyalty_card_id": profile.get("loyaltyCardId"),
            "is_business": profile.get("isBusiness"),
        }


class DecathlonVoucherCountSensor(DecathlonEntity, SensorEntity):
    """Sensor for total number of active vouchers and gift cards."""

    _attr_translation_key = "vouchers"
    _attr_icon = "mdi:ticket-percent"
    _attr_state_class = None

    def __init__(self, coordinator: DecathlonCoordinator) -> None:
        """Initialize the voucher count sensor."""
        super().__init__(coordinator, "voucher_count")

    @property
    def native_value(self) -> int:
        """Return the number of active vouchers and gift cards."""
        return sum(1 for c in _wallet_cards(self.coordinator) if _is_active_card(c))

    @property
    def extra_state_attributes(self) -> dict:
        """Return summary counts."""
        cards = _wallet_cards(self.coordinator)
        return {
            "expired_count": sum(1 for c in cards if c.get("expired", False)),
            "total_count": len(cards),
        }


class DecathlonVoucherBalanceSensor(DecathlonEntity, SensorEntity):
    """Sensor for total active voucher and gift card balance."""

    _attr_translation_key = "voucher_balance"
    _attr_icon = "mdi:ticket-percent-outline"
    _attr_native_unit_of_measurement = CURRENCY_EURO
    _attr_state_class = SensorStateClass.MEASUREMENT
    _unrecorded_attributes = frozenset({"cards"})

    def __init__(self, coordinator: DecathlonCoordinator) -> None:
        """Initialize the voucher balance sensor."""
        super().__init__(coordinator, "voucher_balance")

    def _active_cards(self) -> list[dict]:
        """Return active vouchers and gift cards."""
        return [c for c in _wallet_cards(self.coordinator) if _is_active_card(c)]

    @property
    def native_value(self) -> float:
        """Return the total remaining balance."""
        total = sum(c.get("remainingAmount", 0) or 0 for c in self._active_cards())
        return round(total, 2)

    @property
    def extra_state_attributes(self) -> dict:
        """Return active voucher and gift card details."""
        wallet = (self.coordinator.data or {}).get("wallet", {})
        means = wallet.get("meansOfPayment", [])
        return {
            "cards": [_serialize_card(c) for c in self._active_cards()],
            "means_of_payment_count": len(means) if isinstance(means, list) else 0,
        }


class DecathlonLoyaltyVoucherCountSensor(DecathlonEntity, SensorEntity):
    """Sensor for number of active loyalty vouchers."""

    _attr_translation_key = "loyalty_vouchers"
    _attr_icon = "mdi:star-circle-outline"
    _attr_state_class = None

    def __init__(self, coordinator: DecathlonCoordinator) -> None:
        """Initialize the loyalty voucher count sensor."""
        super().__init__(coordinator, "loyalty_voucher_count")

    @property
    def native_value(self) -> int:
        """Return the number of active loyalty vouchers."""
        return sum(
            1
            for c in _wallet_cards(self.coordinator)
            if _is_active_card(c) and c.get("isFromLoyalty", False)
        )


class DecathlonLoyaltyVoucherBalanceSensor(DecathlonEntity, SensorEntity):
    """Sensor for total active loyalty voucher balance."""

    _attr_translation_key = "loyalty_voucher_balance"
    _attr_icon = "mdi:star-outline"
    _attr_native_unit_of_measurement = CURRENCY_EURO
    _attr_state_class = SensorStateClass.MEASUREMENT
    _unrecorded_attributes = frozenset({"cards"})

    def __init__(self, coordinator: DecathlonCoordinator) -> None:
        """Initialize the loyalty voucher balance sensor."""
        super().__init__(coordinator, "loyalty_voucher_balance")

    def _active_loyalty_cards(self) -> list[dict]:
        """Return active loyalty vouchers."""
        return [
            c
            for c in _wallet_cards(self.coordinator)
            if _is_active_card(c) and c.get("isFromLoyalty", False)
        ]

    @property
    def native_value(self) -> float:
        """Return the total remaining loyalty voucher balance."""
        total = sum(
            c.get("remainingAmount", 0) or 0 for c in self._active_loyalty_cards()
        )
        return round(total, 2)

    @property
    def extra_state_attributes(self) -> dict:
        """Return active loyalty voucher details."""
        return {
            "cards": [_serialize_card(c) for c in self._active_loyalty_cards()],
        }


class DecathlonLoyaltyPointsSensor(DecathlonEntity, SensorEntity):
    """Sensor for Decathlon loyalty points."""

    _attr_translation_key = "loyalty_points"
    _attr_icon = "mdi:star"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: DecathlonCoordinator) -> None:
        """Initialize the loyalty points sensor."""
        super().__init__(coordinator, "loyalty_points")

    @property
    def native_value(self) -> int | None:
        """Return the total loyalty points."""
        membership = (self.coordinator.data or {}).get("membership", {})
        return membership.get("data", {}).get("loyalty", {}).get("score", {}).get("totalPoints")

    @property
    def extra_state_attributes(self) -> dict:
        """Return loyalty points attributes."""
        membership = (self.coordinator.data or {}).get("membership", {})
        loyalty = membership.get("data", {}).get("loyalty", {})
        score = loyalty.get("score", {})
        return {
            "is_authorized": loyalty.get("isAuthorized"),
            "is_consent_opt_in": loyalty.get("isConsentOptIn"),
            "points_to_expire": score.get("pointsToExpire", {}).get("amount"),
            "points_to_expire_date": score.get("pointsToExpire", {}).get("date") or None,
        }


class DecathlonLastPurchaseSensor(DecathlonEntity, SensorEntity):
    """Sensor for Decathlon last purchase."""

    _attr_translation_key = "last_purchase"
    _attr_icon = "mdi:receipt-text"
    _attr_state_class = None
    _unrecorded_attributes = frozenset({"items"})

    def __init__(self, coordinator: DecathlonCoordinator) -> None:
        """Initialize the last purchase sensor."""
        super().__init__(coordinator, "last_purchase")

    def _last_purchase(self) -> dict | None:
        dashboard = (self.coordinator.data or {}).get("dashboard", {})
        items = dashboard.get("lastPurchase", {}).get("items", [])
        return items[0] if items else None

    @property
    def native_value(self) -> str | None:
        """Return the last purchase date."""
        purchase = self._last_purchase()
        if not purchase:
            return None
        date_str = purchase.get("creationDate", "")
        try:
            return datetime.fromisoformat(date_str.replace("+0100", "+01:00")).date().isoformat()
        except (ValueError, TypeError):
            return date_str[:10] if date_str else None

    @property
    def extra_state_attributes(self) -> dict:
        """Return last purchase attributes."""
        purchase = self._last_purchase()
        if not purchase:
            return {}
        amounts = purchase.get("amounts", {})
        line_items = purchase.get("lineItems", [])
        return {
            "reference": purchase.get("reference"),
            "total_price": amounts.get("totalPrice"),
            "currency": purchase.get("currencyCode", "EUR"),
            "status": purchase.get("computed", {}).get("status"),
            "platform": purchase.get("computed", {}).get("platform"),
            "items": [
                {
                    "name": li.get("product", {}).get("name"),
                    "sku": li.get("product", {}).get("sku"),
                    "price": li.get("price", {}).get("currentPrice"),
                    "image": li.get("product", {}).get("media"),
                }
                for li in line_items
            ],
        }


class DecathlonPurchaseCountSensor(DecathlonEntity, SensorEntity):
    """Sensor for total Decathlon purchase count."""

    _attr_translation_key = "purchase_count"
    _attr_icon = "mdi:shopping"
    _attr_state_class = SensorStateClass.TOTAL

    def __init__(self, coordinator: DecathlonCoordinator) -> None:
        """Initialize the purchase count sensor."""
        super().__init__(coordinator, "purchase_count")

    @property
    def native_value(self) -> int | None:
        """Return the total number of purchases."""
        dashboard = (self.coordinator.data or {}).get("dashboard", {})
        return dashboard.get("lastPurchase", {}).get("hits")


class DecathlonVouchersExpiringSoonSensor(DecathlonEntity, SensorEntity):
    """Sensor for gift cards expiring within 30 days."""

    _attr_translation_key = "vouchers_expiring_soon"
    _attr_icon = "mdi:ticket-percent-outline"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _unrecorded_attributes = frozenset({"cards"})

    def __init__(self, coordinator: DecathlonCoordinator) -> None:
        """Initialize the expiring soon sensor."""
        super().__init__(coordinator, "vouchers_expiring_soon")

    def _expiring_cards(self) -> list[dict]:
        """Return gift cards expiring within 30 days."""
        return [
            c for c in _wallet_cards(self.coordinator)
            if _is_active_card(c) and (
                c.get("expire_soon", False)
                or (isinstance(_days_until(c.get("expirationDate")), int) and _days_until(c.get("expirationDate")) <= 30)
            )
        ]

    @property
    def native_value(self) -> int:
        """Return the number of gift cards expiring soon."""
        return len(self._expiring_cards())

    @property
    def extra_state_attributes(self) -> dict:
        """Return expiring cards details."""
        return {"cards": [_serialize_card(c) for c in self._expiring_cards()]}
