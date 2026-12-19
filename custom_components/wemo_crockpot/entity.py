"""Shared base entity for WeMo Crockpot."""
from __future__ import annotations

from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import CrockpotCoordinator


class CrockpotEntity(CoordinatorEntity[CrockpotCoordinator]):
    """Base entity for all WeMo Crockpot platforms."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: CrockpotCoordinator, unique_id_suffix: str) -> None:
        """Initialize the shared entity attributes."""
        super().__init__(coordinator)
        serial_number = getattr(coordinator.device, "serial_number", coordinator.host)
        self._attr_unique_id = f"{serial_number}_{unique_id_suffix}"
        self._attr_device_info = coordinator.device_info
