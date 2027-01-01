"""Constants for the Qlocktwo integration."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "qlocktwo"

DEFAULT_HOST: Final = "qlocktwo"
DEFAULT_PORT: Final = 8080
CONF_SCAN_INTERVAL: Final = "scan_interval"
DEFAULT_SCAN_INTERVAL: Final = 2
SCAN_INTERVAL_MIN: Final = 1
SCAN_INTERVAL_MAX: Final = 300
DEFAULT_FIREWORKS: Final = 10
MAX_IMAGE_BYTES: Final = 10 * 1024 * 1024

# Service action names.
SERVICE_SET_COLOR: Final = "set_color"
SERVICE_SET_POWER: Final = "set_power"
SERVICE_SET_COUNTDOWN: Final = "set_countdown"
SERVICE_CANCEL_COUNTDOWN: Final = "cancel_countdown"
SERVICE_SET_ALARM: Final = "set_alarm"
SERVICE_UPLOAD_IMAGE: Final = "upload_image"
SERVICE_CLEAR_IMAGE: Final = "clear_image"

# Service action fields.
ATTR_ENTRY_ID: Final = "entry_id"
ATTR_R: Final = "r"
ATTR_G: Final = "g"
ATTR_B: Final = "b"
ATTR_BRIGHTNESS: Final = "brightness"
ATTR_ON: Final = "on"
ATTR_AT: Final = "at"
ATTR_MINUTES: Final = "minutes"
ATTR_SECONDS: Final = "seconds"
ATTR_FIREWORKS: Final = "fireworks"
ATTR_IMAGE_PATH: Final = "image_path"
ATTR_IMAGE_BASE64: Final = "image_base64"

# Event names fired on the Home Assistant event bus.
EVENT_COUNTDOWN_STARTED: Final = "qlocktwo_countdown_started"
EVENT_COUNTDOWN_CANCELLED: Final = "qlocktwo_countdown_cancelled"
EVENT_FIREWORKS_STARTED: Final = "qlocktwo_fireworks_started"
EVENT_FIREWORKS_ENDED: Final = "qlocktwo_fireworks_ended"
EVENT_ALARM_CHANGED: Final = "qlocktwo_alarm_changed"
