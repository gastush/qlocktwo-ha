"""Sensor platform for the Qlocktwo integration."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import QlocktwoCoordinator
from .entity import QlocktwoEntity


def _countdown_attributes(data: dict[str, Any]) -> dict[str, Any]:
    """Return all fields of the countdown response except the state."""
    return {key: value for key, value in data["countdown"].items() if key != "state"}


@dataclass(frozen=True, kw_only=True)
class QlocktwoSensorEntityDescription(SensorEntityDescription):
    """Description of a Qlocktwo sensor."""

    value_fn: Callable[[dict[str, Any]], Any]
    attrs_fn: Callable[[dict[str, Any]], dict[str, Any]]


SENSORS: tuple[QlocktwoSensorEntityDescription, ...] = (
    QlocktwoSensorEntityDescription(
        key="color",
        translation_key="color",
        icon="mdi:palette",
        value_fn=lambda data: "#{r:02x}{g:02x}{b:02x}".format(
            r=int(data["color"]["r"]),
            g=int(data["color"]["g"]),
            b=int(data["color"]["b"]),
        ),
        attrs_fn=lambda data: {
            "r": data["color"].get("r"),
            "g": data["color"].get("g"),
            "b": data["color"].get("b"),
            "brightness": data["color"].get("brightness"),
            "on": data["color"].get("on"),
        },
    ),
    QlocktwoSensorEntityDescription(
        key="power",
        translation_key="power",
        icon="mdi:power",
        value_fn=lambda data: "on" if data["power"].get("on") else "off",
        attrs_fn=lambda data: {"on": bool(data["power"].get("on"))},
    ),
    QlocktwoSensorEntityDescription(
        key="countdown",
        translation_key="countdown",
        icon="mdi:timer-sand",
        value_fn=lambda data: str(data["countdown"].get("state", "idle")),
        attrs_fn=_countdown_attributes,
    ),
    QlocktwoSensorEntityDescription(
        key="alarm",
        translation_key="alarm",
        icon="mdi:alarm",
        value_fn=lambda data: data["alarms"].get("at") or "off",
        attrs_fn=lambda data: {
            "at": data["alarms"].get("at"),
            "fireworks": data["alarms"].get("fireworks"),
        },
    ),
    QlocktwoSensorEntityDescription(
        key="image",
        translation_key="image",
        icon="mdi:image",
        value_fn=lambda data: "active" if data["image"].get("active") else "none",
        attrs_fn=lambda data: {
            "active": bool(data["image"].get("active")),
            "width": data["image"].get("width"),
            "height": data["image"].get("height"),
            "pixels": data["image"].get("pixels"),
        },
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Qlocktwo sensors."""
    coordinator: QlocktwoCoordinator = entry.runtime_data
    async_add_entities(
        QlocktwoSensor(coordinator, description) for description in SENSORS
    )


class QlocktwoSensor(QlocktwoEntity, SensorEntity):
    """Sensor that exposes one API response of the Qlocktwo."""

    entity_description: QlocktwoSensorEntityDescription

    def __init__(
        self,
        coordinator: QlocktwoCoordinator,
        description: QlocktwoSensorEntityDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{description.key}"

    @property
    def native_value(self) -> Any:
        """Return the sensor value."""
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return all attributes of the API response."""
        return self.entity_description.attrs_fn(self.coordinator.data)
