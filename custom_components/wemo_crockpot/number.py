"""Number platform for WeMo Crockpot timer control."""
from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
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
    """Set up WeMo Crockpot timer number entities."""
    coordinator = entry.runtime_data
    async_add_entities(
        [
            CrockpotTimerHoursNumber(coordinator),
            CrockpotTimerMinutesNumber(coordinator),
        ]
    )


class CrockpotTimerBase(CrockpotEntity, NumberEntity):
    """Base class for Crockpot timer number entities."""

    _attr_mode = NumberMode.BOX
    _attr_native_min_value = 0
    _attr_native_step = 1

    def _get_total_minutes(self) -> int:
        """Get current remaining timer duration in minutes."""
        if self.coordinator.data is None:
            return 0
        return self.coordinator.data.remaining_time

    def _clamp_total_minutes(self, total_minutes: int) -> int:
        """Clamp combined hours + minutes to the configured max timer limit."""
        return max(0, min(total_minutes, self.coordinator.max_timer_minutes))


class CrockpotTimerHoursNumber(CrockpotTimerBase):
    """Number entity for the hours portion of the Crockpot cooking timer."""

    _attr_name = "Timer Hours"
    _attr_icon = "mdi:clock-time-four-outline"
    _attr_native_unit_of_measurement = UnitOfTime.HOURS

    def __init__(self, coordinator: CrockpotCoordinator) -> None:
        """Initialize the hours number entity."""
        super().__init__(coordinator, "timer_hours")

    @property
    def native_max_value(self) -> float:
        """Return max allowed hours based on configured safety limit."""
        return float(self.coordinator.max_timer_minutes // 60)

    @property
    def native_value(self) -> float | None:
        """Return the hours portion of the timer."""
        if self.coordinator.data is None:
            return None
        return float(self._get_total_minutes() // 60)

    async def async_set_native_value(self, value: float) -> None:
        """Set the hours portion of the timer, clamping combined total."""
        new_hours = int(value)
        current_minutes_portion = self._get_total_minutes() % 60
        new_total_minutes = self._clamp_total_minutes(
            (new_hours * 60) + current_minutes_portion
        )
        await self.coordinator.async_set_timer(new_total_minutes)


class CrockpotTimerMinutesNumber(CrockpotTimerBase):
    """Number entity for the minutes portion of the Crockpot cooking timer."""

    _attr_name = "Timer Minutes"
    _attr_icon = "mdi:clock-outline"
    _attr_native_max_value = 59
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES

    def __init__(self, coordinator: CrockpotCoordinator) -> None:
        """Initialize the minutes number entity."""
        super().__init__(coordinator, "timer_minutes")

    @property
    def native_value(self) -> float | None:
        """Return the minutes portion of the timer."""
        if self.coordinator.data is None:
            return None
        return float(self._get_total_minutes() % 60)

    async def async_set_native_value(self, value: float) -> None:
        """Set the minutes portion of the timer, clamping combined total."""
        new_minutes = int(value)
        current_hours = self._get_total_minutes() // 60
        new_total_minutes = self._clamp_total_minutes(
            (current_hours * 60) + new_minutes
        )
        await self.coordinator.async_set_timer(new_total_minutes)
