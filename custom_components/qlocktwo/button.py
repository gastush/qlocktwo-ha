"""Button platform for the Qlocktwo integration."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import QlocktwoError
from .const import DOMAIN
from .coordinator import QlocktwoCoordinator
from .entity import QlocktwoEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Qlocktwo buttons."""
    coordinator: QlocktwoCoordinator = entry.runtime_data
    async_add_entities(
        [
            QlocktwoCancelCountdownButton(coordinator),
            QlocktwoClearAlarmButton(coordinator),
        ]
    )


class QlocktwoButton(QlocktwoEntity, ButtonEntity):
    """Base class for Qlocktwo buttons."""

    def __init__(self, coordinator: QlocktwoCoordinator, key: str) -> None:
        """Initialize the button."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{key}"

    async def _async_press_device(self) -> None:
        """Run the device API call of this button."""
        raise NotImplementedError

    async def async_press(self) -> None:
        """Press the button."""
        try:
            await self._async_press_device()
        except QlocktwoError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="communication_error",
                translation_placeholders={"error": str(err)},
            ) from err
        await self.coordinator.async_refresh()


class QlocktwoCancelCountdownButton(QlocktwoButton):
    """Cancel the running countdown."""

    _attr_translation_key = "cancel_countdown"
    _attr_icon = "mdi:timer-cancel"

    def __init__(self, coordinator: QlocktwoCoordinator) -> None:
        """Initialize the cancel countdown button."""
        super().__init__(coordinator, "cancel_countdown")

    @property
    def available(self) -> bool:
        """Return true while a countdown is pending or runs."""
        return super().available and self.coordinator.data["countdown"].get(
            "state", "idle"
        ) != "idle"

    async def _async_press_device(self) -> None:
        """Cancel the countdown."""
        await self.coordinator.api.async_cancel_countdown()


class QlocktwoClearAlarmButton(QlocktwoButton):
    """Clear the daily alarm."""

    _attr_translation_key = "clear_alarm"
    _attr_icon = "mdi:alarm-off"

    def __init__(self, coordinator: QlocktwoCoordinator) -> None:
        """Initialize the clear alarm button."""
        super().__init__(coordinator, "clear_alarm")

    @property
    def available(self) -> bool:
        """Return true while a daily alarm is set."""
        return super().available and (
            self.coordinator.data["alarms"].get("at") is not None
        )

    async def _async_press_device(self) -> None:
        """Clear the daily alarm."""
        await self.coordinator.api.async_set_alarm(None)
