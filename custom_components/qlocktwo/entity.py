"""Base entity for the Qlocktwo integration."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import QlocktwoCoordinator


class QlocktwoEntity(CoordinatorEntity[QlocktwoCoordinator]):
    """Base entity for all Qlocktwo entities."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: QlocktwoCoordinator) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)

    @property
    def device_info(self) -> DeviceInfo:
        """Return the device information."""
        return DeviceInfo(
            identifiers={(DOMAIN, self.coordinator.config_entry.entry_id)},
            name=self.coordinator.config_entry.title,
            manufacturer="gastush",
            model="Qlocktwo word clock",
            configuration_url=self.coordinator.api.base_url,
        )
