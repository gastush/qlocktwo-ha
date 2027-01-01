"""Light platform for the Qlocktwo integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_RGB_COLOR,
    ColorMode,
    LightEntity,
)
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
    """Set up the Qlocktwo light."""
    async_add_entities([QlocktwoLight(entry.runtime_data)])


class QlocktwoLight(QlocktwoEntity, LightEntity):
    """Color, brightness and power of the Qlocktwo LED panel."""

    _attr_name = None
    _attr_supported_color_modes = {ColorMode.RGB}
    _attr_color_mode = ColorMode.RGB

    def __init__(self, coordinator: QlocktwoCoordinator) -> None:
        """Initialize the light."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_light"

    @property
    def is_on(self) -> bool:
        """Return true if the display is on."""
        return bool(self.coordinator.data["power"].get("on"))

    @property
    def brightness(self) -> int | None:
        """Return the brightness (0-255)."""
        value = self.coordinator.data["color"].get("brightness")
        return int(value) if value is not None else None

    @property
    def rgb_color(self) -> tuple[int, int, int] | None:
        """Return the RGB color."""
        color = self.coordinator.data["color"]
        try:
            return (int(color["r"]), int(color["g"]), int(color["b"]))
        except (KeyError, TypeError, ValueError):
            return None

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the display on and apply color or brightness."""
        color = self.coordinator.data["color"]
        rgb = kwargs.get(ATTR_RGB_COLOR) or (
            color.get("r", 255),
            color.get("g", 255),
            color.get("b", 255),
        )
        brightness = kwargs.get(ATTR_BRIGHTNESS)
        api = self.coordinator.api
        try:
            if ATTR_RGB_COLOR in kwargs or ATTR_BRIGHTNESS in kwargs:
                await api.async_set_color(
                    int(rgb[0]),
                    int(rgb[1]),
                    int(rgb[2]),
                    int(brightness) if brightness is not None else None,
                )
            if not self.is_on:
                await api.async_set_power(True)
        except QlocktwoError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="communication_error",
                translation_placeholders={"error": str(err)},
            ) from err
        await self.coordinator.async_refresh()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the display off."""
        try:
            await self.coordinator.api.async_set_power(False)
        except QlocktwoError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="communication_error",
                translation_placeholders={"error": str(err)},
            ) from err
        await self.coordinator.async_refresh()
