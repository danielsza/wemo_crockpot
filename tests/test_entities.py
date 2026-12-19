"""Unit tests for select, number, and sensor entities."""
from __future__ import annotations

import importlib
import sys
import unittest

from ha_stubs import FakeCrockPot, StubCrockPotMode, install_stubs

install_stubs()

const = importlib.import_module("custom_components.wemo_crockpot.const")
coordinator_mod = importlib.import_module("custom_components.wemo_crockpot.coordinator")
select_mod = importlib.import_module("custom_components.wemo_crockpot.select")
number_mod = importlib.import_module("custom_components.wemo_crockpot.number")
sensor_mod = importlib.import_module("custom_components.wemo_crockpot.sensor")


class TestEntities(unittest.IsolatedAsyncioTestCase):
    """Verify mode select, timer numbers, sensors, and shared device info."""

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

    async def test_select_all_modes_and_set_cooking(self):
        coord, dev = await self._make_coordinator()
        select = select_mod.CrockpotModeSelect(coord)
        self.assertEqual(select._attr_options, ["Off", "Warm", "Low", "High"])

        for option, expected in [
            ("Warm", StubCrockPotMode.WARM),
            ("Low", StubCrockPotMode.LOW),
            ("High", StubCrockPotMode.HIGH),
            ("Off", StubCrockPotMode.OFF),
        ]:
            await select.async_select_option(option)
            self.assertEqual(dev.mode, expected)
            self.assertEqual(select.current_option, option)

        await select.async_set_cooking("Low", 360)
        self.assertEqual(dev.update_calls[-1], (StubCrockPotMode.LOW, 360))
        self.assertEqual(select.current_option, "Low")

    async def test_select_handles_none_data_and_turned_off_fallback(self):
        coord, _ = await self._make_coordinator()
        select = select_mod.CrockpotModeSelect(coord)

        coord.data = None
        self.assertIsNone(select.current_option)

        coord.data = coordinator_mod.CrockpotData(
            state=0, mode=999, mode_string="Turned Off", remaining_time=0, cooked_time=0
        )
        self.assertEqual(select.current_option, "Off")

    async def test_number_timer_hours_and_minutes_clamping(self):
        dev = FakeCrockPot(mode=StubCrockPotMode.LOW, remaining_time=24 * 60)
        coord, _ = await self._make_coordinator(device=dev)
        hours = number_mod.CrockpotTimerHoursNumber(coord)
        minutes = number_mod.CrockpotTimerMinutesNumber(coord)

        self.assertEqual(hours.native_max_value, 24.0)
        self.assertEqual(hours.native_value, 24.0)
        self.assertEqual(minutes.native_value, 0.0)

        # 24h + 30m would overflow 1440 -> clamped to 1440
        await minutes.async_set_native_value(30)
        self.assertEqual(dev.update_calls[-1], (StubCrockPotMode.LOW, 1440))

        # Setting 5h with 0m -> 300m, then setting 45m -> 345m
        await hours.async_set_native_value(5)
        self.assertEqual(dev.update_calls[-1], (StubCrockPotMode.LOW, 300))
        await minutes.async_set_native_value(45)
        self.assertEqual(dev.update_calls[-1], (StubCrockPotMode.LOW, 345))
        self.assertEqual(hours.native_value, 5.0)
        self.assertEqual(minutes.native_value, 45.0)

    async def test_number_respects_custom_max_timer_option(self):
        dev = FakeCrockPot(mode=StubCrockPotMode.LOW, remaining_time=0)
        coord, _ = await self._make_coordinator(
            device=dev, options={const.CONF_MAX_TIMER_MINUTES: 480}
        )
        hours = number_mod.CrockpotTimerHoursNumber(coord)
        self.assertEqual(hours.native_max_value, 8.0)

        # Attempting 10h clamps to 480 min (8h)
        await hours.async_set_native_value(10)
        self.assertEqual(dev.update_calls[-1], (StubCrockPotMode.LOW, 480))

    async def test_sensors_report_values_and_handle_none_data(self):
        dev = FakeCrockPot(
            mode=StubCrockPotMode.HIGH, remaining_time=195, cooked_time=45
        )
        coord, _ = await self._make_coordinator(device=dev)
        mode_sensor = sensor_mod.CrockpotModeSensor(coord)
        rem_total = sensor_mod.CrockpotRemainingTimeSensor(coord)
        rem_hours = sensor_mod.CrockpotRemainingTimeHoursSensor(coord)
        rem_mins = sensor_mod.CrockpotRemainingTimeMinutesSensor(coord)
        cooked = sensor_mod.CrockpotCookedTimeSensor(coord)

        self.assertEqual(mode_sensor.native_value, "High")
        self.assertEqual(rem_total.native_value, 195)
        self.assertEqual(rem_hours.native_value, 3)
        self.assertEqual(rem_mins.native_value, 15)
        self.assertEqual(cooked.native_value, 45)

        coord.data = None
        for s in (mode_sensor, rem_total, rem_hours, rem_mins, cooked):
            self.assertIsNone(s.native_value)

    async def test_unified_device_info_and_has_entity_name(self):
        coord, _ = await self._make_coordinator()
        entities = [
            select_mod.CrockpotModeSelect(coord),
            number_mod.CrockpotTimerHoursNumber(coord),
            number_mod.CrockpotTimerMinutesNumber(coord),
            sensor_mod.CrockpotModeSensor(coord),
            sensor_mod.CrockpotRemainingTimeSensor(coord),
            sensor_mod.CrockpotRemainingTimeHoursSensor(coord),
            sensor_mod.CrockpotRemainingTimeMinutesSensor(coord),
            sensor_mod.CrockpotCookedTimeSensor(coord),
        ]
        for entity in entities:
            self.assertTrue(entity._attr_has_entity_name)
            self.assertEqual(entity._attr_device_info, coord.device_info)


if __name__ == "__main__":
    unittest.main()
