"""Sensor platform for WeMo Crockpot."""
from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import CrockpotConfigEntry
from .coordinator import CrockpotCoordinator
from .entity import CrockpotEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: CrockpotConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up WeMo Crockpot sensors."""
    coordinator = entry.runtime_data
    async_add_entities(
        [
            CrockpotModeSensor(coordinator),
            CrockpotRemainingTimeSensor(coordinator),
            CrockpotRemainingTimeHoursSensor(coordinator),
            CrockpotRemainingTimeMinutesSensor(coordinator),
            CrockpotCookedTimeSensor(coordinator),
        ]
    )


class CrockpotModeSensor(CrockpotEntity, SensorEntity):
    """Sensor for the current cooking mode."""

    _attr_name = "Mode Status"
    _attr_icon = "mdi:pot-steam"

    def __init__(self, coordinator: CrockpotCoordinator) -> None:
        """Initialize the mode sensor."""
        super().__init__(coordinator, "mode_status")

    @property
    def native_value(self) -> str | None:
        """Return the current mode string."""
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.mode_string


class CrockpotRemainingTimeSensor(CrockpotEntity, SensorEntity):
    """Sensor for total remaining cooking time."""

    _attr_name = "Remaining Time"
    _attr_icon = "mdi:timer-sand"
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES

    def __init__(self, coordinator: CrockpotCoordinator) -> None:
        """Initialize the remaining time sensor."""
        super().__init__(coordinator, "remaining_time")

    @property
    def native_value(self) -> int | None:
        """Return the remaining time in minutes."""
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.remaining_time


class CrockpotRemainingTimeHoursSensor(CrockpotEntity, SensorEntity):
    """Sensor for the hours portion of remaining cooking time."""

    _attr_name = "Remaining Time Hours"
    _attr_icon = "mdi:clock-time-four-outline"
    _attr_native_unit_of_measurement = UnitOfTime.HOURS

    def __init__(self, coordinator: CrockpotCoordinator) -> None:
        """Initialize the remaining time hours sensor."""
        super().__init__(coordinator, "remaining_time_hours")

    @property
    def native_value(self) -> int | None:
        """Return the hours portion of remaining time."""
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.remaining_time // 60


class CrockpotRemainingTimeMinutesSensor(CrockpotEntity, SensorEntity):
    """Sensor for the minutes portion of remaining cooking time."""

    _attr_name = "Remaining Time Minutes"
    _attr_icon = "mdi:clock-outline"
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES

    def __init__(self, coordinator: CrockpotCoordinator) -> None:
        """Initialize the remaining time minutes sensor."""
        super().__init__(coordinator, "remaining_time_minutes")

    @property
    def native_value(self) -> int | None:
        """Return the minutes portion of remaining time."""
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.remaining_time % 60


class CrockpotCookedTimeSensor(CrockpotEntity, SensorEntity):
    """Sensor for total time already cooked."""

    _attr_name = "Cooked Time"
    _attr_icon = "mdi:clock-check"
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES

    def __init__(self, coordinator: CrockpotCoordinator) -> None:
        """Initialize the cooked time sensor."""
        super().__init__(coordinator, "cooked_time")

    @property
    def native_value(self) -> int | None:
        """Return the cooked time in minutes."""
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.cooked_time
