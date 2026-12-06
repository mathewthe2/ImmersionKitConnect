import importlib.util
import sys
import types
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class _AddonManager:
    def __init__(self, config=None):
        self.config = config or {}
        self.writes = 0

    def getConfig(self, _name):
        return self.config

    def writeConfig(self, _name, config):
        self.config = config
        self.writes += 1


class SettingsProfilesTest(unittest.TestCase):
    def setUp(self):
        self.manager = _AddonManager({"show_dictionary_names": True})
        aqt = types.ModuleType("aqt")
        aqt.mw = types.SimpleNamespace(addonManager=self.manager)
        self.previous_aqt = sys.modules.get("aqt")
        sys.modules["aqt"] = aqt

        profiles_path = PROJECT_ROOT / "ui" / "settings" / "profiles.py"
        spec = importlib.util.spec_from_file_location(
            "settings_profiles_under_test",
            profiles_path,
        )
        self.profiles = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.profiles)

    def tearDown(self):
        if self.previous_aqt is None:
            sys.modules.pop("aqt", None)
        else:
            sys.modules["aqt"] = self.previous_aqt

    def test_migrates_legacy_preferences_into_default_profile(self):
        self.assertEqual(self.profiles.get_active_profile(), "Default")
        self.assertEqual(self.profiles.get_setting("show_dictionary_names"), True)
        self.assertEqual(
            self.manager.config["profiles"],
            {"Default": {"show_dictionary_names": True}},
        )
        self.assertNotIn("show_dictionary_names", self.manager.config)

    def test_profiles_have_independent_settings_and_switch_persists(self):
        self.profiles.set_setting("show_dictionary_names", True)
        self.profiles.create_profile("Compact")
        self.assertEqual(self.profiles.get_active_profile(), "Compact")
        self.profiles.set_setting("show_dictionary_names", False)

        self.profiles.set_active_profile("Default")
        self.assertTrue(self.profiles.get_setting("show_dictionary_names"))
        self.profiles.set_active_profile("Compact")
        self.assertFalse(self.profiles.get_setting("show_dictionary_names"))
        self.assertEqual(self.manager.config["active_profile"], "Compact")

    def test_rename_preserves_active_profile_and_settings(self):
        self.profiles.create_profile("Study")
        self.profiles.set_setting("custom_option", "value")
        self.profiles.rename_profile("Study", "Work")
        self.assertEqual(self.profiles.get_active_profile(), "Work")
        self.assertEqual(self.profiles.get_setting("custom_option"), "value")

    def test_remove_active_profile_selects_remaining_profile(self):
        self.profiles.create_profile("Temporary")
        selected = self.profiles.remove_profile("Temporary")
        self.assertEqual(selected, "Default")
        self.assertEqual(self.profiles.get_active_profile(), "Default")

    def test_cannot_remove_last_profile_or_create_duplicate(self):
        with self.assertRaises(ValueError):
            self.profiles.remove_profile("Default")
        with self.assertRaises(ValueError):
            self.profiles.create_profile("default")

    def test_profile_name_validation(self):
        with self.assertRaises(ValueError):
            self.profiles.create_profile("  ")
        with self.assertRaises(ValueError):
            self.profiles.create_profile("x" * 41)


if __name__ == "__main__":
    unittest.main()
