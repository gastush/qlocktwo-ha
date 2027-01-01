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
from .const import (
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    EVENT_ALARM_CHANGED,
    EVENT_COUNTDOWN_CANCELLED,
    EVENT_COUNTDOWN_STARTED,
    EVENT_FIREWORKS_ENDED,
    EVENT_FIREWORKS_STARTED,
)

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
            update_interval=timedelta(
                seconds=config_entry.options.get(
                    CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL
                )
            ),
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
        data = {
            "color": color,
            "power": power,
            "countdown": countdown,
            "alarms": alarms,
            "image": image,
        }
        if self.data is not None:
            self._fire_state_events(self.data, data)
        return data

    def _fire_state_events(
        self, old: dict[str, Any], new: dict[str, Any]
    ) -> None:
        """Fire events for countdown, fireworks and alarm changes."""
        base = {"entry_id": self.config_entry.entry_id}
        old_cd = old.get("countdown", {})
        new_cd = new.get("countdown", {})
        old_state = old_cd.get("state", "idle")
        new_state = new_cd.get("state", "idle")

        if old_state != "fireworks" and new_state == "fireworks":
            self.hass.bus.async_fire(
                EVENT_FIREWORKS_STARTED,
                {
                    **base,
                    "at": new_cd.get("at"),
                    "at_text": new_cd.get("at_text"),
                    "fireworks": new_cd.get("fireworks"),
                },
            )
        if old_state == "fireworks" and new_state == "idle":
            self.hass.bus.async_fire(
                EVENT_FIREWORKS_ENDED,
                {
                    **base,
                    "at": old_cd.get("at"),
                    "fireworks": old_cd.get("fireworks"),
                },
            )
        if new_state in ("pending", "countdown") and (
            old_state == "idle" or old_cd.get("at") != new_cd.get("at")
        ):
            self.hass.bus.async_fire(
                EVENT_COUNTDOWN_STARTED,
                {
                    **base,
                    "at": new_cd.get("at"),
                    "at_text": new_cd.get("at_text"),
                    "fireworks": new_cd.get("fireworks"),
                    "state": new_state,
                },
            )
        if old_state in ("pending", "countdown") and new_state == "idle":
            self.hass.bus.async_fire(
                EVENT_COUNTDOWN_CANCELLED,
                {**base, "at": old_cd.get("at")},
            )

        old_alarms = old.get("alarms", {})
        new_alarms = new.get("alarms", {})
        if (old_alarms.get("at"), old_alarms.get("fireworks")) != (
            new_alarms.get("at"),
            new_alarms.get("fireworks"),
        ):
            self.hass.bus.async_fire(
                EVENT_ALARM_CHANGED,
                {
                    **base,
                    "at": new_alarms.get("at"),
                    "fireworks": new_alarms.get("fireworks"),
                    "previous_at": old_alarms.get("at"),
                },
            )
