"""DataUpdateCoordinator and device helpers for WeMo Crockpot."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import timedelta
import logging
from typing import Any

import pywemo
from pywemo.ouimeaux_device.crockpot import CrockPotMode

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CONF_MAX_TIMER_MINUTES,
    CONF_REQUIRE_TIMER_FOR_HEAT,
    DEFAULT_MAX_TIMER_MINUTES,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    HEATING_MODES,
    MAX_TIMER_MINUTES,
    MIN_TIMER_MINUTES,
    MODE_OFF,
    MODE_TO_VALUE,
    MODES,
    format_setup_url,
    is_crockpot_device,
    normalize_time_value,
    validate_host,
)

_LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class CrockpotData:
    """Typed state snapshot returned by the Crockpot coordinator."""

    state: int
    mode: int
    mode_string: str
    remaining_time: int
    cooked_time: int


class NotACrockpotError(Exception):
    """Raised when a discovered WeMo device is not a Crock-Pot."""


class CannotConnectError(Exception):
    """Raised when the Crock-Pot cannot be reached on the network."""


def discover_crockpot_device(host: str) -> Any:
    """Validate host, probe WeMo port, and return a verified CrockPot device."""
    normalized_host = validate_host(host)
    port = pywemo.ouimeaux_device.probe_wemo(normalized_host)
    if not port:
        raise CannotConnectError(f"Could not probe WeMo device at {normalized_host}")

    url = format_setup_url(normalized_host, int(port))
    device = pywemo.discovery.device_from_description(url)
    if device is None:
        raise CannotConnectError(f"Could not load device description from {url}")

    crockpot_cls = getattr(pywemo, "CrockPot", None)
    if not is_crockpot_device(device, crockpot_cls):
        raise NotACrockpotError(
            f"Device at {normalized_host} ({type(device).__name__}) is not a WeMo Crock-Pot"
        )

    return device


def build_device_info(device: Any) -> DeviceInfo:
    """Build a unified DeviceInfo shared across all Crock-Pot entities."""
    serial_number = getattr(device, "serial_number", None)
    device_name = getattr(device, "name", None) or "WeMo Crockpot"
    model_name = getattr(device, "model_name", None) or "Crockpot"
    firmware_version = getattr(device, "firmware_version", None)
    mac = getattr(device, "mac", None)

    info = DeviceInfo(
        identifiers={(DOMAIN, serial_number)},
        name=device_name,
        manufacturer="Belkin",
        model=model_name,
        serial_number=serial_number,
        sw_version=firmware_version,
    )
    if mac:
        info["connections"] = {(CONNECTION_NETWORK_MAC, mac)}
    return info


def _extract_mode_value(device: Any) -> int:
    """Extract integer mode value from a pywemo CrockPot device."""
    raw_mode = getattr(device, "mode", MODE_OFF)
    if raw_mode is None:
        return MODE_OFF
    return int(raw_mode.value) if hasattr(raw_mode, "value") else int(raw_mode)


def _read_device_snapshot(device: Any) -> CrockpotData:
    """Poll the device synchronously (for execution in HA executor)."""
    state = device.get_state(True)
    mode = _extract_mode_value(device)
    mode_string = getattr(device, "mode_string", None) or MODES.get(mode, "Unknown")
    remaining_time = normalize_time_value(getattr(device, "remaining_time", 0))
    cooked_time = normalize_time_value(getattr(device, "cooked_time", 0))

    return CrockpotData(
        state=int(state) if state is not None else 0,
        mode=mode,
        mode_string=str(mode_string),
        remaining_time=remaining_time,
        cooked_time=cooked_time,
    )


class CrockpotCoordinator(DataUpdateCoordinator[CrockpotData]):
    """Coordinator managing local polling and serialized writes for a WeMo Crock-Pot."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        device: Any,
        host: str,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=f"WeMo Crockpot ({host})",
            update_interval=timedelta(seconds=DEFAULT_SCAN_INTERVAL),
        )
        self.entry = entry
        self.device = device
        self.host = host
        self.device_info = build_device_info(device)
        self._command_lock = asyncio.Lock()

    @property
    def max_timer_minutes(self) -> int:
        """Return the configured maximum timer limit (minutes)."""
        configured = int(
            self.entry.options.get(CONF_MAX_TIMER_MINUTES, DEFAULT_MAX_TIMER_MINUTES)
        )
        return max(MIN_TIMER_MINUTES, min(configured, MAX_TIMER_MINUTES))

    @property
    def require_timer_for_heat(self) -> bool:
        """Return True if a non-zero timer is required before Low/High heating."""
        return bool(self.entry.options.get(CONF_REQUIRE_TIMER_FOR_HEAT, False))

    async def _async_update_data(self) -> CrockpotData:
        """Fetch latest state from the Crock-Pot."""
        try:
            async with self._command_lock:
                data = await self.hass.async_add_executor_job(
                    _read_device_snapshot, self.device
                )
            _LOGGER.debug("Coordinator update complete: %s", data)
            return data
        except Exception as err:
            raise UpdateFailed(f"Error communicating with Crock-Pot: {err}") from err

    def _validate_timer_minutes(self, timer_minutes: int) -> int:
        """Validate timer minutes against hardware and safety bounds."""
        minutes = int(timer_minutes)
        if minutes < MIN_TIMER_MINUTES or minutes > self.max_timer_minutes:
            raise HomeAssistantError(
                f"Timer must be between {MIN_TIMER_MINUTES} and {self.max_timer_minutes} minutes"
            )
        return minutes

    async def async_set_mode(self, mode_name: str) -> None:
        """Change the Crock-Pot cooking mode safely."""
        mode_value = MODE_TO_VALUE.get(mode_name)
        if mode_value is None:
            raise HomeAssistantError(f"Unsupported cooking mode: {mode_name}")

        try:
            crockpot_mode = CrockPotMode(mode_value)
        except ValueError as err:
            raise HomeAssistantError(f"Invalid CrockPotMode value {mode_value}") from err

        async with self._command_lock:
            try:
                live = await self.hass.async_add_executor_job(
                    _read_device_snapshot, self.device
                )
                if (
                    self.require_timer_for_heat
                    and mode_value in HEATING_MODES
                    and live.remaining_time <= 0
                ):
                    raise HomeAssistantError(
                        "Safety interlock enabled: set a cooking timer before switching to Low or High mode"
                    )

                # time=0 preserves/leaves timer unchanged for Warm/Low/High and clears for Off
                await self.hass.async_add_executor_job(
                    self.device.update_settings, crockpot_mode, 0
                )
            except HomeAssistantError:
                raise
            except Exception as err:
                raise HomeAssistantError(
                    f"Failed to set Crock-Pot mode to {mode_name}: {err}"
                ) from err

        await self.async_request_refresh()

    async def async_set_timer(self, total_minutes: int) -> None:
        """Set the Crock-Pot built-in timer while preserving the live physical mode."""
        validated_minutes = self._validate_timer_minutes(total_minutes)

        async with self._command_lock:
            try:
                # Refresh live state first so we never overwrite a physical mode change
                live = await self.hass.async_add_executor_job(
                    _read_device_snapshot, self.device
                )
                current_mode = CrockPotMode(live.mode)
                await self.hass.async_add_executor_job(
                    self.device.update_settings, current_mode, validated_minutes
                )
            except HomeAssistantError:
                raise
            except Exception as err:
                raise HomeAssistantError(
                    f"Failed to set Crock-Pot timer to {validated_minutes} minutes: {err}"
                ) from err

        await self.async_request_refresh()

    async def async_set_cooking(self, mode_name: str, timer_minutes: int = 0) -> None:
        """Atomically set cooking mode and built-in timer in a single device call."""
        mode_value = MODE_TO_VALUE.get(mode_name)
        if mode_value is None:
            raise HomeAssistantError(f"Unsupported cooking mode: {mode_name}")

        validated_minutes = (
            0 if mode_value == MODE_OFF else self._validate_timer_minutes(timer_minutes)
        )

        if (
            self.require_timer_for_heat
            and mode_value in HEATING_MODES
            and validated_minutes <= 0
        ):
            raise HomeAssistantError(
                "Safety interlock enabled: timer_minutes must be > 0 when setting Low or High mode"
            )

        try:
            crockpot_mode = CrockPotMode(mode_value)
        except ValueError as err:
            raise HomeAssistantError(f"Invalid CrockPotMode value {mode_value}") from err

        async with self._command_lock:
            try:
                await self.hass.async_add_executor_job(
                    self.device.update_settings, crockpot_mode, validated_minutes
                )
            except Exception as err:
                raise HomeAssistantError(
                    f"Failed to set Crock-Pot to {mode_name} for {validated_minutes} minutes: {err}"
                ) from err

        await self.async_request_refresh()
