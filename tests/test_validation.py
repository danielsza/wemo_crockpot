"""Unit tests for security validation and helper functions in const.py."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import types
import unittest

CONST_PATH = (
    Path(__file__).resolve().parent.parent
    / "custom_components"
    / "wemo_crockpot"
    / "const.py"
)
_spec = importlib.util.spec_from_file_location("wemo_crockpot_const", CONST_PATH)
const = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(const)


class TestHostValidation(unittest.TestCase):
    """Verify strict host validation against URL injection and SSRF."""

    def test_valid_ipv4_ipv6_and_hostnames(self):
        self.assertEqual(const.validate_host("192.168.1.50"), "192.168.1.50")
        self.assertEqual(const.validate_host("  10.0.0.12  "), "10.0.0.12")
        self.assertEqual(const.validate_host("crockpot.local"), "crockpot.local")
        self.assertEqual(const.validate_host("wemo-crockpot-01"), "wemo-crockpot-01")
        self.assertEqual(const.validate_host("fe80::1"), "fe80::1")
        self.assertEqual(const.validate_host("2001:db8:0:0::1"), "2001:db8::1")

    def test_rejects_url_injection_and_malformed_hosts(self):
        invalid_hosts = [
            "",
            "   ",
            None,
            12345,
            "http://192.168.1.50",
            "https://crockpot.local",
            "192.168.1.50/setup.xml",
            "192.168.1.50\\path",
            "192.168.1.50:49153",
            "user@192.168.1.50",
            "192.168.1.50?query=1",
            "192.168.1.50#fragment",
            "host with spaces",
            "host\nnewline",
            "-leading-hyphen.local",
            "trailing-hyphen-.local",
            "a" * 64 + ".local",
        ]
        for bad in invalid_hosts:
            with self.subTest(host=bad):
                with self.assertRaises(ValueError):
                    const.validate_host(bad)


class TestFormatSetupUrl(unittest.TestCase):
    """Verify safe setup.xml URL formatting."""

    def test_formats_ipv4_ipv6_and_hostname(self):
        self.assertEqual(
            const.format_setup_url("192.168.1.50", 49153),
            "http://192.168.1.50:49153/setup.xml",
        )
        self.assertEqual(
            const.format_setup_url("fe80::1", 49153),
            "http://[fe80::1]:49153/setup.xml",
        )
        self.assertEqual(
            const.format_setup_url("crockpot.local", 49152),
            "http://crockpot.local:49152/setup.xml",
        )

    def test_rejects_invalid_ports(self):
        for bad_port in (0, -1, 65536, "49153"):
            with self.subTest(port=bad_port):
                with self.assertRaises(ValueError):
                    const.format_setup_url("192.168.1.50", bad_port)


class TestTimeAndDeviceHelpers(unittest.TestCase):
    """Verify time sentinel normalization and Crock-Pot device identification."""

    def test_normalize_time_value(self):
        self.assertEqual(const.normalize_time_value(const.SENTINEL_UNSET_TIME), 0)
        self.assertEqual(const.normalize_time_value(None), 0)
        self.assertEqual(const.normalize_time_value(-10), 0)
        self.assertEqual(const.normalize_time_value("invalid"), 0)
        self.assertEqual(const.normalize_time_value(0), 0)
        self.assertEqual(const.normalize_time_value(480), 480)

    def test_is_crockpot_device(self):
        class FakeCrockPot:
            pass

        self.assertFalse(const.is_crockpot_device(None, FakeCrockPot))
        self.assertTrue(const.is_crockpot_device(FakeCrockPot(), FakeCrockPot))

        # Fallback identification requires update_settings AND crockpot model/type
        fallback_crock = types.SimpleNamespace(
            model_name="CrockPot", update_settings=lambda m, t: None
        )
        self.assertTrue(const.is_crockpot_device(fallback_crock, FakeCrockPot))

        plug = types.SimpleNamespace(
            model_name="Socket", device_type="Switch", update_settings=lambda m, t: None
        )
        self.assertFalse(const.is_crockpot_device(plug, FakeCrockPot))

        missing_api = types.SimpleNamespace(model_name="CrockPot")
        self.assertFalse(const.is_crockpot_device(missing_api, FakeCrockPot))


if __name__ == "__main__":
    unittest.main()
