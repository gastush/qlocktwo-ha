"""Data update coordinator for the Qlocktwo integration."""

from __future__ import annotations

import asyncio
from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import QlocktwoAPI, QlocktwoError
from .const import DEFAULT_SCAN_INTERVAL, DOMAIN

LOGGER = logging.getLogger(__name__)


class QlocktwoCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Poll all Qlocktwo API endpoints."""

    config_entry: ConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: ConfigEntry,
        api: QlocktwoAPI,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            LOGGER,
            config_entry=config_entry,
            name=f"{DOMAIN} {api.host}",
            update_interval=timedelta(seconds=DEFAULT_SCAN_INTERVAL),
        )
        self.api = api

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch color, power, countdown, alarms and image."""
        try:
            color, power, countdown, alarms, image = await asyncio.gather(
                self.api.async_get_color(),
                self.api.async_get_power(),
                self.api.async_get_countdown(),
                self.api.async_get_alarms(),
                self.api.async_get_image(),
            )
        except QlocktwoError as err:
            raise UpdateFailed(f"Error talking to Qlocktwo: {err}") from err
        return {
            "color": color,
            "power": power,
            "countdown": countdown,
            "alarms": alarms,
            "image": image,
        }
