"""Unit tests for config flow, reconfigure flow, and options flow."""
from __future__ import annotations

import importlib
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

from ha_stubs import FakeCrockPot, install_stubs

install_stubs()

const = importlib.import_module("custom_components.wemo_crockpot.const")
coordinator_mod = importlib.import_module("custom_components.wemo_crockpot.coordinator")
config_flow_mod = importlib.import_module("custom_components.wemo_crockpot.config_flow")
AbortFlow = sys.modules["homeassistant.config_entries"].AbortFlow

INTEGRATION_DIR = (
    Path(__file__).resolve().parent.parent / "custom_components" / "wemo_crockpot"
)


class TestConfigAndOptionsFlow(unittest.IsolatedAsyncioTestCase):
    """Verify user setup, reconfigure, options flow, and translation parity."""

    def _make_flow(self):
        flow = config_flow_mod.WeMoCrockpotConfigFlow()
        flow.hass = sys.modules["homeassistant.core"].HomeAssistant()
        return flow

    async def test_user_flow_valid_crockpot(self):
        flow = self._make_flow()
        fake = FakeCrockPot(serial_number="SN999")
        with patch.object(
            config_flow_mod, "discover_crockpot_device", return_value=fake
        ):
            result = await flow.async_step_user({"host": " 192.168.1.50 "})

        self.assertEqual(result["type"], "create_entry")
        self.assertEqual(result["data"], {"host": "192.168.1.50"})
        self.assertEqual(flow._unique_id, "SN999")

    async def test_user_flow_rejects_invalid_host_and_non_crockpot(self):
        flow = self._make_flow()

        res_bad_host = await flow.async_step_user({"host": "http://192.168.1.50/evil"})
        self.assertEqual(res_bad_host["type"], "form")
        self.assertEqual(res_bad_host["errors"], {"base": "invalid_host"})

        with patch.object(
            config_flow_mod,
            "discover_crockpot_device",
            side_effect=coordinator_mod.NotACrockpotError("not a crockpot"),
        ):
            res_wrong = await flow.async_step_user({"host": "192.168.1.50"})
        self.assertEqual(res_wrong["errors"], {"base": "not_crockpot"})

        with patch.object(
            config_flow_mod,
            "discover_crockpot_device",
            side_effect=coordinator_mod.CannotConnectError("offline"),
        ):
            res_offline = await flow.async_step_user({"host": "192.168.1.50"})
        self.assertEqual(res_offline["errors"], {"base": "cannot_connect"})

    async def test_reconfigure_flow_updates_host_and_blocks_wrong_device(self):
        flow = self._make_flow()
        entry = sys.modules["homeassistant.config_entries"].ConfigEntry(
            data={"host": "192.168.1.50"}, unique_id="SN123456"
        )
        flow._reconfigure_entry = entry

        # Same serial number updates host cleanly
        same_device = FakeCrockPot(serial_number="SN123456")
        with patch.object(
            config_flow_mod, "discover_crockpot_device", return_value=same_device
        ):
            result = await flow.async_step_reconfigure({"host": "192.168.1.99"})
        self.assertEqual(result["type"], "abort")
        self.assertEqual(result["reason"], "reconfigure_successful")
        self.assertEqual(entry.data["host"], "192.168.1.99")

        # Different serial number aborts with wrong_device
        different_device = FakeCrockPot(serial_number="SN_OTHER")
        with patch.object(
            config_flow_mod, "discover_crockpot_device", return_value=different_device
        ):
            with self.assertRaises(AbortFlow) as ctx:
                await flow.async_step_reconfigure({"host": "192.168.1.100"})
        self.assertEqual(ctx.exception.reason, "wrong_device")

    async def test_options_flow_saves_safety_settings(self):
        entry = sys.modules["homeassistant.config_entries"].ConfigEntry(
            data={"host": "192.168.1.50"}, options={}
        )
        opt_flow = config_flow_mod.WeMoCrockpotConfigFlow.async_get_options_flow(entry)

        form = await opt_flow.async_step_init()
        self.assertEqual(form["type"], "form")
        self.assertEqual(form["step_id"], "init")

        saved = await opt_flow.async_step_init(
            {
                const.CONF_MAX_TIMER_MINUTES: 600,
                const.CONF_REQUIRE_TIMER_FOR_HEAT: True,
            }
        )
        self.assertEqual(saved["type"], "create_entry")
        self.assertEqual(saved["data"][const.CONF_MAX_TIMER_MINUTES], 600)
        self.assertTrue(saved["data"][const.CONF_REQUIRE_TIMER_FOR_HEAT])

    def test_strings_and_en_translations_match(self):
        strings = json.loads(
            (INTEGRATION_DIR / "strings.json").read_text(encoding="utf-8")
        )
        en = json.loads(
            (INTEGRATION_DIR / "translations" / "en.json").read_text(encoding="utf-8")
        )
        self.assertEqual(strings, en)
        self.assertIn("invalid_host", strings["config"]["error"])
        self.assertIn("not_crockpot", strings["config"]["error"])
        self.assertIn("reconfigure", strings["config"]["step"])
        self.assertIn("options", strings)


if __name__ == "__main__":
    unittest.main()
