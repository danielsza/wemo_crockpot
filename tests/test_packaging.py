"""Packaging and metadata tests for WeMo Crockpot."""
from __future__ import annotations

import json
from pathlib import Path
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
INTEGRATION_DIR = REPO_ROOT / "custom_components" / "wemo_crockpot"


class TestPackaging(unittest.TestCase):
    """Verify HACS-compatible repository layout and JSON metadata."""

    def test_no_trailing_space_custom_components_dir(self):
        self.assertFalse((REPO_ROOT / "custom_components ").exists())
        self.assertTrue(INTEGRATION_DIR.is_dir())

    def test_hacs_json_valid(self):
        hacs = json.loads((REPO_ROOT / "hacs.json").read_text(encoding="utf-8"))
        self.assertEqual(hacs["name"], "WeMo Crockpot")
        self.assertTrue(hacs["render_readme"])
        self.assertTrue((REPO_ROOT / "README.md").is_file())

    def test_manifest_json_valid_and_unpinned_pywemo(self):
        manifest = json.loads(
            (INTEGRATION_DIR / "manifest.json").read_text(encoding="utf-8")
        )
        self.assertEqual(manifest["domain"], "wemo_crockpot")
        self.assertEqual(manifest["iot_class"], "local_polling")
        self.assertIn("pywemo>=1.4.0", manifest["requirements"])
        self.assertNotIn("pywemo==1.4.0", manifest["requirements"])
        self.assertNotIn("yourusername", manifest["documentation"])

    def test_strings_json_valid(self):
        strings = json.loads(
            (INTEGRATION_DIR / "strings.json").read_text(encoding="utf-8")
        )
        self.assertIn("config", strings)


if __name__ == "__main__":
    unittest.main()
