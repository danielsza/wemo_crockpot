"""Shared Home Assistant and pywemo stubs for standalone unit tests."""
from __future__ import annotations

from enum import IntEnum
from pathlib import Path
import sys
import types
from unittest.mock import AsyncMock, MagicMock

REPO_ROOT = Path(__file__).resolve().parent.parent


class StubCrockPotMode(IntEnum):
    """Stub for pywemo.ouimeaux_device.crockpot.CrockPotMode."""

    OFF = 0
    WARM = 50
    LOW = 51
    HIGH = 52


class StubCrockPot:
    """Base stub class for pywemo.CrockPot."""


class FakeCrockPot(StubCrockPot):
    """Fake pywemo CrockPot device supporting mode and timer operations."""

    _MODES = {0: "Off", 50: "Warm", 51: "Low", 52: "High"}

    def __init__(
        self,
        mode: StubCrockPotMode = StubCrockPotMode.OFF,
        remaining_time: int = 65535,
        cooked_time: int = 65535,
        serial_number: str = "SN123456",
        name: str = "Kitchen Crockpot",
        mac: str | None = "AA:BB:CC:DD:EE:FF",
    ) -> None:
        self.name = name
        self.model_name = "Crockpot"
        self.serial_number = serial_number
        self.firmware_version = "WeMo_WW_2.00"
        self.mac = mac
        self.mode = mode
        self.remaining_time = remaining_time
        self.cooked_time = cooked_time
        self.update_calls: list[tuple[StubCrockPotMode, int]] = []
        self.fail_on_update = False
        self.fail_on_poll = False

    @property
    def mode_string(self) -> str:
        return self._MODES.get(int(self.mode), "Unknown")

    def get_state(self, force_update: bool = False) -> int:
        if self.fail_on_poll:
            raise OSError("Device unreachable")
        return 0 if self.mode == StubCrockPotMode.OFF else 1

    def update_settings(self, mode: StubCrockPotMode, time: int) -> None:
        if self.fail_on_update:
            raise OSError("SOAP error")
        self.update_calls.append((mode, time))
        self.mode = mode
        if mode == StubCrockPotMode.OFF:
            self.remaining_time = 65535
        elif time > 0:
            self.remaining_time = time


def install_stubs() -> None:
    """Install lightweight Home Assistant and pywemo stubs once."""
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))

    if "homeassistant" in sys.modules:
        return

    # --- pywemo stubs ---
    pywemo_mod = types.ModuleType("pywemo")
    pywemo_mod.CrockPot = StubCrockPot
    ouimeaux_mod = types.ModuleType("pywemo.ouimeaux_device")
    ouimeaux_mod.probe_wemo = MagicMock(return_value=49153)
    crockpot_mod = types.ModuleType("pywemo.ouimeaux_device.crockpot")
    crockpot_mod.CrockPotMode = StubCrockPotMode
    discovery_mod = types.ModuleType("pywemo.discovery")
    discovery_mod.device_from_description = MagicMock()

    pywemo_mod.ouimeaux_device = ouimeaux_mod
    pywemo_mod.discovery = discovery_mod

    sys.modules["pywemo"] = pywemo_mod
    sys.modules["pywemo.ouimeaux_device"] = ouimeaux_mod
    sys.modules["pywemo.ouimeaux_device.crockpot"] = crockpot_mod
    sys.modules["pywemo.discovery"] = discovery_mod

    # --- voluptuous stub ---
    vol_mod = types.ModuleType("voluptuous")
    vol_mod.Schema = lambda x: x
    vol_mod.Required = lambda key, default=None: key
    vol_mod.Optional = lambda key, default=None: key
    vol_mod.In = lambda vals: vals
    vol_mod.All = lambda *args: args
    vol_mod.Coerce = lambda t: t
    vol_mod.Range = lambda min=None, max=None: (min, max)
    sys.modules["voluptuous"] = vol_mod

    # --- Home Assistant stubs ---
    ha_mod = types.ModuleType("homeassistant")
    sys.modules["homeassistant"] = ha_mod

    config_entries_mod = types.ModuleType("homeassistant.config_entries")

    class ConfigEntry:
        def __class_getitem__(cls, item):
            return cls

        def __init__(self, data=None, options=None, entry_id="entry_1", unique_id="SN123456"):
            self.data = dict(data or {})
            self.options = dict(options or {})
            self.entry_id = entry_id
            self.unique_id = unique_id
            self.runtime_data = None
            self._unload_callbacks = []

        def add_update_listener(self, fn):
            return fn

        def async_on_unload(self, fn):
            self._unload_callbacks.append(fn)

    class AbortFlow(Exception):
        def __init__(self, reason: str):
            super().__init__(reason)
            self.reason = reason

    class ConfigFlow:
        def __init_subclass__(cls, domain=None, **kwargs):
            cls.domain = domain

        def __init__(self):
            self.hass = None
            self._unique_id = None
            self._configured_unique_ids = set()
            self._reconfigure_entry = None

        async def async_set_unique_id(self, unique_id):
            self._unique_id = unique_id

        def _abort_if_unique_id_configured(self, updates=None):
            if self._unique_id in self._configured_unique_ids:
                raise AbortFlow("already_configured")

        def _abort_if_unique_id_mismatch(self, reason="wrong_account"):
            if self._reconfigure_entry and self._reconfigure_entry.unique_id != self._unique_id:
                raise AbortFlow(reason)

        def _get_reconfigure_entry(self):
            return self._reconfigure_entry

        def async_create_entry(self, title="", data=None):
            return {"type": "create_entry", "title": title, "data": data}

        def async_show_form(self, step_id="", data_schema=None, errors=None):
            return {"type": "form", "step_id": step_id, "errors": errors or {}}

        def async_update_reload_and_abort(self, entry, title=None, data_updates=None):
            if data_updates:
                entry.data.update(data_updates)
            return {
                "type": "abort",
                "reason": "reconfigure_successful",
                "title": title,
                "data": entry.data,
            }

    class OptionsFlow:
        def async_create_entry(self, title="", data=None):
            return {"type": "create_entry", "title": title, "data": data}

        def async_show_form(self, step_id="", data_schema=None, errors=None):
            return {"type": "form", "step_id": step_id, "errors": errors or {}}

    config_entries_mod.ConfigEntry = ConfigEntry
    config_entries_mod.ConfigFlow = ConfigFlow
    config_entries_mod.OptionsFlow = OptionsFlow
    config_entries_mod.AbortFlow = AbortFlow
    sys.modules["homeassistant.config_entries"] = config_entries_mod

    const_mod = types.ModuleType("homeassistant.const")
    const_mod.CONF_HOST = "host"

    class Platform:
        SENSOR = "sensor"
        SELECT = "select"
        NUMBER = "number"

    class UnitOfTime:
        HOURS = "h"
        MINUTES = "min"

    const_mod.Platform = Platform
    const_mod.UnitOfTime = UnitOfTime
    sys.modules["homeassistant.const"] = const_mod

    core_mod = types.ModuleType("homeassistant.core")

    class HomeAssistant:
        def __init__(self):
            self.config_entries = types.SimpleNamespace(
                async_forward_entry_setups=AsyncMock(return_value=True),
                async_unload_platforms=AsyncMock(return_value=True),
                async_reload=AsyncMock(return_value=True),
            )

        async def async_add_executor_job(self, func, *args):
            return func(*args)

    core_mod.HomeAssistant = HomeAssistant
    core_mod.callback = lambda fn: fn
    sys.modules["homeassistant.core"] = core_mod

    data_entry_flow_mod = types.ModuleType("homeassistant.data_entry_flow")
    data_entry_flow_mod.FlowResult = dict
    sys.modules["homeassistant.data_entry_flow"] = data_entry_flow_mod

    exceptions_mod = types.ModuleType("homeassistant.exceptions")

    class HomeAssistantError(Exception):
        pass

    class ConfigEntryError(HomeAssistantError):
        pass

    class ConfigEntryNotReady(HomeAssistantError):
        pass

    exceptions_mod.HomeAssistantError = HomeAssistantError
    exceptions_mod.ConfigEntryError = ConfigEntryError
    exceptions_mod.ConfigEntryNotReady = ConfigEntryNotReady
    sys.modules["homeassistant.exceptions"] = exceptions_mod

    helpers_mod = types.ModuleType("homeassistant.helpers")
    sys.modules["homeassistant.helpers"] = helpers_mod

    device_registry_mod = types.ModuleType("homeassistant.helpers.device_registry")
    device_registry_mod.CONNECTION_NETWORK_MAC = "mac"
    device_registry_mod.DeviceInfo = dict
    sys.modules["homeassistant.helpers.device_registry"] = device_registry_mod

    entity_platform_mod = types.ModuleType("homeassistant.helpers.entity_platform")
    entity_platform_mod.AddEntitiesCallback = object
    entity_platform_mod.async_get_current_platform = MagicMock()
    sys.modules["homeassistant.helpers.entity_platform"] = entity_platform_mod
    helpers_mod.entity_platform = entity_platform_mod

    uc_mod = types.ModuleType("homeassistant.helpers.update_coordinator")

    class UpdateFailed(Exception):
        pass

    class DataUpdateCoordinator:
        def __class_getitem__(cls, item):
            return cls

        def __init__(self, hass, logger, name, update_interval=None):
            self.hass = hass
            self.logger = logger
            self.name = name
            self.update_interval = update_interval
            self.data = None
            self.refresh_count = 0

        async def async_request_refresh(self):
            self.refresh_count += 1
            self.data = await self._async_update_data()

        async def async_config_entry_first_refresh(self):
            self.data = await self._async_update_data()

    class CoordinatorEntity:
        def __class_getitem__(cls, item):
            return cls

        def __init__(self, coordinator):
            self.coordinator = coordinator

    uc_mod.DataUpdateCoordinator = DataUpdateCoordinator
    uc_mod.CoordinatorEntity = CoordinatorEntity
    uc_mod.UpdateFailed = UpdateFailed
    sys.modules["homeassistant.helpers.update_coordinator"] = uc_mod

    for name in ("select", "number", "sensor"):
        comp_mod = types.ModuleType(f"homeassistant.components.{name}")
        if name == "select":
            comp_mod.SelectEntity = type("SelectEntity", (), {})
        elif name == "number":
            comp_mod.NumberEntity = type("NumberEntity", (), {})
            comp_mod.NumberMode = types.SimpleNamespace(BOX="box")
        elif name == "sensor":
            comp_mod.SensorEntity = type("SensorEntity", (), {})
            comp_mod.SensorDeviceClass = types.SimpleNamespace(DURATION="duration")
        sys.modules[f"homeassistant.components.{name}"] = comp_mod
