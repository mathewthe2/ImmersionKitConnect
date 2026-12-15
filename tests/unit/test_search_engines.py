import importlib.util
import sys
import tempfile
import types
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class _AddonManager:
    def __init__(self):
        self.config = {"profiles": {"Default": {}}, "active_profile": "Default"}
    def getConfig(self, _name):
        return self.config
    def writeConfig(self, _name, value):
        self.config = value


class SearchEnginesTest(unittest.TestCase):
    def setUp(self):
        aqt = types.ModuleType("aqt")
        self.profile_dir = tempfile.TemporaryDirectory()
        aqt.mw = types.SimpleNamespace(
            addonManager=_AddonManager(),
            pm=types.SimpleNamespace(profileFolder=lambda: self.profile_dir.name),
        )
        self.previous_aqt = sys.modules.get("aqt")
        sys.modules["aqt"] = aqt

        profiles_path = PROJECT_ROOT / "ui" / "settings" / "profiles.py"
        spec = importlib.util.spec_from_file_location("engine_profiles_test", profiles_path)
        self.profiles = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.profiles)
        sys.modules["ui.settings.profiles"] = self.profiles

        base_path = PROJECT_ROOT / "engines" / "base.py"
        spec = importlib.util.spec_from_file_location("engine_base_test", base_path)
        self.base = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.base)

    def tearDown(self):
        self.profile_dir.cleanup()
        if self.previous_aqt is None:
            sys.modules.pop("aqt", None)
        else:
            sys.modules["aqt"] = self.previous_aqt
        sys.modules.pop("ui.settings.profiles", None)

    def _load_module(self, path, name):
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_youglish_engine_uses_selected_default_language(self):
        module = self._load_module(
            PROJECT_ROOT / "search_engines" / "youglish.py",
            "youglish_engine_test",
        )
        engine = self.base.validate_engine_module(module)
        self.assertEqual(engine.id, "youglish")
        self.assertEqual(engine.defaults()["language"], "Japanese")
        self.assertIn("English", engine.settings[0].options)
        rendered = module.render("言葉", {"language": "Korean"})
        self.assertIn('var query = "\\u8a00\\u8449";', rendered)
        self.assertIn('var language = "korean";', rendered)
        self.assertIn("widget.fetch(query, language)", rendered)
        self.assertIn("Powered by YouGlish.com", rendered)

    def test_youglish_language_falls_back_to_default_for_invalid_value(self):
        module = self._load_module(
            PROJECT_ROOT / "search_engines" / "youglish.py",
            "youglish_invalid_language_test",
        )
        rendered = module.render("hello", {"language": "Not a language"})
        self.assertIn('var language = "japanese";', rendered)

    def test_engine_settings_are_saved_per_profile_and_engine(self):
        self.profiles.set_setting(
            "search_engine_settings",
            {"youglish": {"language": "Korean"}},
        )
        self.profiles.create_profile("Work")
        self.profiles.set_setting(
            "search_engine_settings",
            {"youglish": {"language": "English"}},
        )
        self.profiles.set_active_profile("Default")
        settings = self.profiles.get_setting("search_engine_settings")
        self.assertEqual(settings["youglish"]["language"], "Korean")
        self.profiles.set_active_profile("Work")
        settings = self.profiles.get_setting("search_engine_settings")
        self.assertEqual(settings["youglish"]["language"], "English")

    def test_select_settings_require_valid_options_and_default(self):
        valid = types.SimpleNamespace(
            ENGINE={
                "id": "select-test", "name": "Select", "description": "Select",
                "settings": [{
                    "key": "language", "type": "select", "default": "Japanese",
                    "options": ["Japanese", "English"],
                }],
            },
            render=lambda query, settings: query,
        )
        engine = self.base.validate_engine_module(valid)
        self.assertEqual(engine.settings[0].options, ["Japanese", "English"])
        invalid = types.SimpleNamespace(
            ENGINE={
                "id": "invalid-select", "name": "Invalid", "description": "Invalid",
                "settings": [{
                    "key": "language", "type": "select", "default": "French",
                    "options": ["Japanese", "English"],
                }],
            },
            render=lambda query, settings: query,
        )
        with self.assertRaises(ValueError):
            self.base.validate_engine_module(invalid)
