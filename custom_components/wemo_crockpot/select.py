"""Select platform for WeMo Crockpot."""
from __future__ import annotations

import logging

import voluptuous as vol

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_platform
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import CrockpotConfigEntry
from .const import (
    ATTR_MODE,
    ATTR_TIMER_MINUTES,
    MAX_TIMER_MINUTES,
    MIN_TIMER_MINUTES,
    MODES,
    SERVICE_SET_COOKING,
)
from .coordinator import CrockpotCoordinator
from .entity import CrockpotEntity

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: CrockpotConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up WeMo Crockpot select entities and entity services."""
    coordinator = entry.runtime_data
    async_add_entities([CrockpotModeSelect(coordinator)])

    platform = entity_platform.async_get_current_platform()
    platform.async_register_entity_service(
        SERVICE_SET_COOKING,
        {
            vol.Required(ATTR_MODE): vol.In(list(MODES.values())),
            vol.Optional(ATTR_TIMER_MINUTES, default=0): vol.All(
                vol.Coerce(int),
                vol.Range(min=MIN_TIMER_MINUTES, max=MAX_TIMER_MINUTES),
            ),
        },
        "async_set_cooking",
    )


class CrockpotModeSelect(CrockpotEntity, SelectEntity):
    """Select entity for Crockpot cooking mode."""

    _attr_name = "Mode"
    _attr_icon = "mdi:pot-steam"

    def __init__(self, coordinator: CrockpotCoordinator) -> None:
        """Initialize the select entity."""
        super().__init__(coordinator, "mode")
        self._attr_options = list(MODES.values())

    @property
    def current_option(self) -> str | None:
        """Return the current cooking mode."""
        if self.coordinator.data is None:
            return None

        mode_name = MODES.get(self.coordinator.data.mode)
        if mode_name:
            return mode_name

        mode_string = self.coordinator.data.mode_string
        if mode_string in ("Turned Off", "Off"):
            return "Off"
        if mode_string in self._attr_options:
            return mode_string

        _LOGGER.warning("Unrecognized mode value: %s", self.coordinator.data.mode)
        return None

    async def async_select_option(self, option: str) -> None:
        """Change the cooking mode."""
        await self.coordinator.async_set_mode(option)

    async def async_set_cooking(self, mode: str, timer_minutes: int = 0) -> None:
        """Atomically set both cooking mode and built-in timer."""
        await self.coordinator.async_set_cooking(mode, timer_minutes)
