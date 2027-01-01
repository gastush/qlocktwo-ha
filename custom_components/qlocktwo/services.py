"""Service actions for the Qlocktwo integration."""

from __future__ import annotations

import base64
import binascii
from datetime import datetime
from pathlib import Path
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv

from .api import QlocktwoError
from .const import (
    ATTR_AT,
    ATTR_B,
    ATTR_BRIGHTNESS,
    ATTR_ENTRY_ID,
    ATTR_FIREWORKS,
    ATTR_G,
    ATTR_IMAGE_BASE64,
    ATTR_IMAGE_PATH,
    ATTR_MINUTES,
    ATTR_ON,
    ATTR_R,
    ATTR_SECONDS,
    DEFAULT_FIREWORKS,
    DOMAIN,
    MAX_IMAGE_BYTES,
    SERVICE_CANCEL_COUNTDOWN,
    SERVICE_CLEAR_IMAGE,
    SERVICE_SET_ALARM,
    SERVICE_SET_COLOR,
    SERVICE_SET_COUNTDOWN,
    SERVICE_SET_POWER,
    SERVICE_UPLOAD_IMAGE,
)
from .coordinator import QlocktwoCoordinator

try:
    import probatio as vol
except ImportError:  # Home Assistant Core before 2026.9
    import voluptuous as vol

ENTRY_ID_FIELD = vol.Optional(ATTR_ENTRY_ID)

SERVICE_SET_COLOR_SCHEMA = vol.Schema(
    {
        ENTRY_ID_FIELD: cv.string,
        vol.Required(ATTR_R): vol.All(vol.Coerce(int), vol.Range(min=0, max=255)),
        vol.Required(ATTR_G): vol.All(vol.Coerce(int), vol.Range(min=0, max=255)),
        vol.Required(ATTR_B): vol.All(vol.Coerce(int), vol.Range(min=0, max=255)),
        vol.Optional(ATTR_BRIGHTNESS): vol.All(
            vol.Coerce(int), vol.Range(min=0, max=255)
        ),
    }
)

SERVICE_SET_POWER_SCHEMA = vol.Schema(
    {
        ENTRY_ID_FIELD: cv.string,
        vol.Required(ATTR_ON): cv.boolean,
    }
)

SERVICE_SET_COUNTDOWN_SCHEMA = vol.Schema(
    {
        ENTRY_ID_FIELD: cv.string,
        vol.Optional(ATTR_AT): cv.string,
        vol.Optional(ATTR_MINUTES): vol.All(
            vol.Coerce(float), vol.Range(min=0.01, max=100000)
        ),
        vol.Optional(ATTR_SECONDS): vol.All(
            vol.Coerce(float), vol.Range(min=1, max=100000)
        ),
        vol.Optional(ATTR_FIREWORKS, default=DEFAULT_FIREWORKS): vol.All(
            vol.Coerce(float), vol.Range(min=1, max=3600)
        ),
    }
)

SERVICE_NO_FIELDS_SCHEMA = vol.Schema({ENTRY_ID_FIELD: cv.string})

SERVICE_SET_ALARM_SCHEMA = vol.Schema(
    {
        ENTRY_ID_FIELD: cv.string,
        vol.Optional(ATTR_AT): vol.Any(None, cv.string),
        vol.Optional(ATTR_FIREWORKS, default=DEFAULT_FIREWORKS): vol.All(
            vol.Coerce(float), vol.Range(min=1, max=3600)
        ),
    }
)

SERVICE_UPLOAD_IMAGE_SCHEMA = vol.Schema(
    {
        ENTRY_ID_FIELD: cv.string,
        vol.Optional(ATTR_IMAGE_PATH): cv.string,
        vol.Optional(ATTR_IMAGE_BASE64): cv.string,
    }
)


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the Qlocktwo service actions."""

    def _get_coordinator(call: ServiceCall) -> QlocktwoCoordinator:
        """Return the coordinator of the targeted config entry."""
        entry_id = call.data.get(ATTR_ENTRY_ID)
        if entry_id:
            entry: ConfigEntry | None = hass.config_entries.async_get_entry(entry_id)
            if entry is None or entry.domain != DOMAIN:
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key="entry_not_found",
                )
        else:
            entries = [
                item
                for item in hass.config_entries.async_entries(DOMAIN)
                if item.state is ConfigEntryState.LOADED
            ]
            if not entries:
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key="no_entry",
                )
            if len(entries) > 1:
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key="multiple_entries",
                )
            entry = entries[0]
        if entry.state is not ConfigEntryState.LOADED:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="entry_not_loaded",
            )
        return entry.runtime_data

    async def _call(
        coordinator: QlocktwoCoordinator, awaitable: Any
    ) -> None:
        """Run an API call, raise a user error, then refresh the state."""
        try:
            await awaitable
        except QlocktwoError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="communication_error",
                translation_placeholders={"error": str(err)},
            ) from err
        await coordinator.async_refresh()

    async def async_set_color(call: ServiceCall) -> None:
        """Set the RGB color and optional brightness."""
        coordinator = _get_coordinator(call)
        await _call(
            coordinator,
            coordinator.api.async_set_color(
                call.data[ATTR_R],
                call.data[ATTR_G],
                call.data[ATTR_B],
                call.data.get(ATTR_BRIGHTNESS),
            ),
        )

    async def async_set_power(call: ServiceCall) -> None:
        """Turn the display on or off."""
        coordinator = _get_coordinator(call)
        await _call(coordinator, coordinator.api.async_set_power(call.data[ATTR_ON]))

    async def async_set_countdown(call: ServiceCall) -> None:
        """Start a countdown to a date and time, or a minutes/seconds timer."""
        coordinator = _get_coordinator(call)
        at = call.data.get(ATTR_AT)
        minutes = call.data.get(ATTR_MINUTES)
        seconds = call.data.get(ATTR_SECONDS)
        given = [value for value in (at, minutes, seconds) if value is not None]
        if not given:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="countdown_time_required",
            )
        if len(given) > 1:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="countdown_time_multiple",
            )
        body: dict[str, Any] = {"fireworks": call.data[ATTR_FIREWORKS]}
        if at is not None:
            body["at"] = at
        elif minutes is not None:
            body["minutes"] = minutes
        else:
            body["seconds"] = seconds
        await _call(coordinator, coordinator.api.async_set_countdown(body))

    async def async_cancel_countdown(call: ServiceCall) -> None:
        """Cancel the countdown."""
        coordinator = _get_coordinator(call)
        await _call(coordinator, coordinator.api.async_cancel_countdown())

    async def async_set_alarm(call: ServiceCall) -> None:
        """Set the daily alarm (HH:MM), or clear it with at=null."""
        coordinator = _get_coordinator(call)
        at = call.data.get(ATTR_AT)
        if at is None or at == "":
            await _call(coordinator, coordinator.api.async_set_alarm(None))
            return
        if len(at) != 5 or at[2] != ":":
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="invalid_alarm_time",
            )
        try:
            datetime.strptime(at, "%H:%M")
        except ValueError as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="invalid_alarm_time",
            ) from err
        await _call(
            coordinator,
            coordinator.api.async_set_alarm(at, call.data[ATTR_FIREWORKS]),
        )

    async def async_upload_image(call: ServiceCall) -> None:
        """Upload an image file from a path on the Home Assistant host or base64."""
        coordinator = _get_coordinator(call)
        image_path = call.data.get(ATTR_IMAGE_PATH)
        image_base64 = call.data.get(ATTR_IMAGE_BASE64)
        if bool(image_path) == bool(image_base64):
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="image_source",
            )
        if image_path:
            try:
                data = await hass.async_add_executor_job(
                    Path(image_path).read_bytes
                )
            except OSError as err:
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key="image_read_error",
                    translation_placeholders={"error": str(err)},
                ) from err
        else:
            try:
                data = base64.b64decode(image_base64, validate=True)
            except (binascii.Error, ValueError) as err:
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key="invalid_image_base64",
                ) from err
        if not data or len(data) > MAX_IMAGE_BYTES:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="invalid_image_size",
            )
        await _call(coordinator, coordinator.api.async_upload_image(data))

    async def async_clear_image(call: ServiceCall) -> None:
        """Clear the uploaded image."""
        coordinator = _get_coordinator(call)
        await _call(coordinator, coordinator.api.async_clear_image())

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_COLOR,
        async_set_color,
        schema=SERVICE_SET_COLOR_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_POWER,
        async_set_power,
        schema=SERVICE_SET_POWER_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_COUNTDOWN,
        async_set_countdown,
        schema=SERVICE_SET_COUNTDOWN_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_CANCEL_COUNTDOWN,
        async_cancel_countdown,
        schema=SERVICE_NO_FIELDS_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_ALARM,
        async_set_alarm,
        schema=SERVICE_SET_ALARM_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_UPLOAD_IMAGE,
        async_upload_image,
        schema=SERVICE_UPLOAD_IMAGE_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_CLEAR_IMAGE,
        async_clear_image,
        schema=SERVICE_NO_FIELDS_SCHEMA,
    )
