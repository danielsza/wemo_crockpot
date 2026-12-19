"""Unit tests for CrockpotCoordinator, discovery, and entry setup."""
from __future__ import annotations

import importlib
import sys
import types
import unittest
from unittest.mock import patch

from ha_stubs import FakeCrockPot, StubCrockPotMode, install_stubs

install_stubs()

init_mod = importlib.import_module("custom_components.wemo_crockpot")
const = importlib.import_module("custom_components.wemo_crockpot.const")
coordinator_mod = importlib.import_module("custom_components.wemo_crockpot.coordinator")
entity_mod = importlib.import_module("custom_components.wemo_crockpot.entity")
ha_exceptions = sys.modules["homeassistant.exceptions"]
uc_mod = sys.modules["homeassistant.helpers.update_coordinator"]


class TestDiscoveryAndSetup(unittest.IsolatedAsyncioTestCase):
    """Verify discovery validation and ConfigEntry setup/unload behavior."""

    def test_discover_crockpot_device_success(self):
        fake = FakeCrockPot()
        with (
            patch.object(sys.modules["pywemo.ouimeaux_device"], "probe_wemo", return_value=49153),
            patch.object(sys.modules["pywemo.discovery"], "device_from_description", return_value=fake),
        ):
            device = coordinator_mod.discover_crockpot_device("192.168.1.50")
            self.assertIs(device, fake)

    def test_discover_crockpot_device_errors(self):
        with self.assertRaises(ValueError):
            coordinator_mod.discover_crockpot_device("http://192.168.1.50/evil")

        with patch.object(sys.modules["pywemo.ouimeaux_device"], "probe_wemo", return_value=None):
            with self.assertRaises(coordinator_mod.CannotConnectError):
                coordinator_mod.discover_crockpot_device("192.168.1.50")

        plug = types.SimpleNamespace(model_name="Socket", device_type="Switch")
        with (
            patch.object(sys.modules["pywemo.ouimeaux_device"], "probe_wemo", return_value=49153),
            patch.object(sys.modules["pywemo.discovery"], "device_from_description", return_value=plug),
        ):
            with self.assertRaises(coordinator_mod.NotACrockpotError):
                coordinator_mod.discover_crockpot_device("192.168.1.50")

    async def test_setup_entry_raises_not_ready_when_unplugged(self):
        hass = sys.modules["homeassistant.core"].HomeAssistant()
        entry = sys.modules["homeassistant.config_entries"].ConfigEntry(
            data={"host": "192.168.1.50"}
        )
        with patch.object(
            init_mod,
            "discover_crockpot_device",
            side_effect=coordinator_mod.CannotConnectError("offline"),
        ):
            with self.assertRaises(ha_exceptions.ConfigEntryNotReady):
                await init_mod.async_setup_entry(hass, entry)

    async def test_setup_entry_raises_config_error_for_non_crockpot(self):
        hass = sys.modules["homeassistant.core"].HomeAssistant()
        entry = sys.modules["homeassistant.config_entries"].ConfigEntry(
            data={"host": "192.168.1.50"}
        )
        with patch.object(
            init_mod,
            "discover_crockpot_device",
            side_effect=coordinator_mod.NotACrockpotError("wrong device"),
        ):
            with self.assertRaises(ha_exceptions.ConfigEntryError):
                await init_mod.async_setup_entry(hass, entry)

    async def test_setup_and_unload_entry_success(self):
        hass = sys.modules["homeassistant.core"].HomeAssistant()
        entry = sys.modules["homeassistant.config_entries"].ConfigEntry(
            data={"host": "192.168.1.50"}
        )
        fake = FakeCrockPot(mode=StubCrockPotMode.LOW, remaining_time=180, cooked_time=60)

        with patch.object(init_mod, "discover_crockpot_device", return_value=fake):
            result = await init_mod.async_setup_entry(hass, entry)

        self.assertTrue(result)
        self.assertIsInstance(entry.runtime_data, coordinator_mod.CrockpotCoordinator)
        self.assertEqual(entry.runtime_data.data.remaining_time, 180)
        hass.config_entries.async_forward_entry_setups.assert_awaited_once()

        unloaded = await init_mod.async_unload_entry(hass, entry)
        self.assertTrue(unloaded)
        hass.config_entries.async_unload_platforms.assert_awaited_once()


class TestCrockpotCoordinator(unittest.IsolatedAsyncioTestCase):
    """Verify polling, live-mode preservation, safety interlocks, and error handling."""

    async def _make_coordinator(self, device=None, options=None):
        hass = sys.modules["homeassistant.core"].HomeAssistant()
        entry = sys.modules["homeassistant.config_entries"].ConfigEntry(
            data={"host": "192.168.1.50"},
            options=options or {},
        )
        dev = device or FakeCrockPot()
        coord = coordinator_mod.CrockpotCoordinator(hass, entry, dev, "192.168.1.50")
        await coord.async_config_entry_first_refresh()
        return coord, dev

    async def test_device_info_and_base_entity(self):
        coord, _ = await self._make_coordinator()
        self.assertEqual(coord.device_info["serial_number"], "SN123456")
        self.assertEqual(coord.device_info["sw_version"], "WeMo_WW_2.00")
        self.assertEqual(coord.device_info["connections"], {("mac", "AA:BB:CC:DD:EE:FF")})

        ent = entity_mod.CrockpotEntity(coord, "test")
        self.assertTrue(ent._attr_has_entity_name)
        self.assertEqual(ent._attr_unique_id, "SN123456_test")
        self.assertEqual(ent._attr_device_info, coord.device_info)

    async def test_poll_normalizes_sentinel_and_raises_update_failed(self):
        coord, dev = await self._make_coordinator()
        self.assertEqual(coord.data.remaining_time, 0)
        self.assertEqual(coord.data.cooked_time, 0)

        dev.fail_on_poll = True
        with self.assertRaises(uc_mod.UpdateFailed):
            await coord._async_update_data()

    async def test_timer_preserves_live_physical_mode(self):
        dev = FakeCrockPot(mode=StubCrockPotMode.OFF, remaining_time=65535)
        coord, _ = await self._make_coordinator(device=dev)

        # Simulate physical dial changed to HIGH between polls
        dev.mode = StubCrockPotMode.HIGH
        await coord.async_set_timer(240)

        self.assertEqual(dev.update_calls[-1], (StubCrockPotMode.HIGH, 240))
        self.assertEqual(coord.data.mode, int(StubCrockPotMode.HIGH))

    async def test_safety_interlock_and_max_timer_enforcement(self):
        coord, dev = await self._make_coordinator(
            options={
                const.CONF_MAX_TIMER_MINUTES: 600,
                const.CONF_REQUIRE_TIMER_FOR_HEAT: True,
            }
        )

        # Mode switch to High with 0 remaining timer blocked
        with self.assertRaises(ha_exceptions.HomeAssistantError):
            await coord.async_set_mode("High")

        # Warm is allowed without timer
        await coord.async_set_mode("Warm")
        self.assertEqual(dev.mode, StubCrockPotMode.WARM)

        # Atomic set_cooking rejects timer > max_timer_minutes (600)
        with self.assertRaises(ha_exceptions.HomeAssistantError):
            await coord.async_set_cooking("Low", 720)

        # Atomic set_cooking rejects Low with 0 timer when interlock enabled
        with self.assertRaises(ha_exceptions.HomeAssistantError):
            await coord.async_set_cooking("Low", 0)

        # Atomic set_cooking succeeds with valid timer
        await coord.async_set_cooking("Low", 480)
        self.assertEqual(dev.update_calls[-1], (StubCrockPotMode.LOW, 480))

        # Off always clears timer to 0
        await coord.async_set_cooking("Off", 300)
        self.assertEqual(dev.update_calls[-1], (StubCrockPotMode.OFF, 0))

    async def test_invalid_mode_and_device_errors_raise_ha_error(self):
        coord, dev = await self._make_coordinator()

        with self.assertRaises(ha_exceptions.HomeAssistantError):
            await coord.async_set_mode("Turbo")

        dev.fail_on_update = True
        with self.assertRaises(ha_exceptions.HomeAssistantError):
            await coord.async_set_mode("Low")
        with self.assertRaises(ha_exceptions.HomeAssistantError):
            await coord.async_set_timer(60)
        with self.assertRaises(ha_exceptions.HomeAssistantError):
            await coord.async_set_cooking("High", 120)


if __name__ == "__main__":
    unittest.main()
