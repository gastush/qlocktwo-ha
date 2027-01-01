"""Time platform for the Qlocktwo integration."""

from __future__ import annotations

from datetime import time

from homeassistant.components.time import TimeEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import QlocktwoError
from .const import DEFAULT_FIREWORKS, DOMAIN
from .coordinator import QlocktwoCoordinator
from .entity import QlocktwoEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Qlocktwo alarm time entity."""
    async_add_entities([QlocktwoAlarmTime(entry.runtime_data)])


class QlocktwoAlarmTime(QlocktwoEntity, TimeEntity):
    """Daily alarm time of the Qlocktwo clock."""

    _attr_translation_key = "alarm"

    def __init__(self, coordinator: QlocktwoCoordinator) -> None:
        """Initialize the time entity."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_alarm_time"

    @property
    def native_value(self) -> time | None:
        """Return the alarm time, or None when no alarm is set."""
        at = self.coordinator.data["alarms"].get("at")
        if not at:
            return None
        try:
            hour, minute = str(at).split(":")
            return time(int(hour), int(minute))
        except (TypeError, ValueError):
            return None

    async def async_set_value(self, value: time) -> None:
        """Set the daily alarm time and keep the current fireworks time."""
        fireworks = self.coordinator.data["alarms"].get(
            "fireworks", DEFAULT_FIREWORKS
        )
        try:
            await self.coordinator.api.async_set_alarm(
                value.strftime("%H:%M"), fireworks
            )
        except QlocktwoError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="communication_error",
                translation_placeholders={"error": str(err)},
            ) from err
        await self.coordinator.async_refresh()
