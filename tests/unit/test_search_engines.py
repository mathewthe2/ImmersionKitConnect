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
        registry_path = PROJECT_ROOT / "engines" / "registry.py"
        package = types.ModuleType("engines")
        package.__path__ = [str(PROJECT_ROOT / "engines")]
        sys.modules["engines"] = package
        base_spec = importlib.util.spec_from_file_location(
            "engines.base", PROJECT_ROOT / "engines" / "base.py"
        )
        base = importlib.util.module_from_spec(base_spec)
        sys.modules["engines.base"] = base
        base_spec.loader.exec_module(base)
        registry_spec = importlib.util.spec_from_file_location("engines.registry", registry_path)
        self.registry_module = importlib.util.module_from_spec(registry_spec)
        sys.modules["engines.registry"] = self.registry_module
        registry_spec.loader.exec_module(self.registry_module)

    def tearDown(self):
        self.profile_dir.cleanup()
        if self.previous_aqt is None:
            sys.modules.pop("aqt", None)
        else:
            sys.modules["aqt"] = self.previous_aqt
        for name in ("ui.settings.profiles", "engines.registry", "engines.base", "engines"):
            sys.modules.pop(name, None)

    def test_webpage_template_encodes_query_and_embeds_url(self):
        url = "https://example.com/search?q={q}"
        rendered = self.registry_module.render_webpage_template("言葉 & test", url)
        self.assertIn("q=%E8%A8%80%E8%91%89%20%26%20test", rendered)
        self.assertIn("<iframe", rendered)
        self.assertIn("Open search results in browser", rendered)

    def test_webpage_template_rejects_missing_or_unknown_placeholders(self):
        with self.assertRaises(ValueError):
            self.registry_module.render_webpage_template("word", "https://example.com/")
        with self.assertRaises(ValueError):
            self.registry_module.render_webpage_template("word", "https://example.com/?q={reading}")

    def test_cuhk_sample_uses_requested_template(self):
        engine_path = PROJECT_ROOT / "search_engines" / "cuhk_lexican.py"
        spec = importlib.util.spec_from_file_location("cuhk_lexican_test", engine_path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        expected_url = (
            "https://humanum.arts.cuhk.edu.hk/Lexis/lexi-can/search.php?q=%A5%BB"
        )
        rendered = module.render("ignored query", {})
        self.assertIn('<iframe', rendered)
        self.assertIn('src="{}"'.format(expected_url), rendered)
        self.assertIn(
            '<a href="{}"'.format(expected_url),
            rendered,
        )

    def test_webpage_engines_are_saved_per_settings_profile(self):
        self.profiles.set_setting("webpage_search_engines", [{
            "id": "webpage_alpha", "name": "Alpha",
            "url_template": "https://alpha.example/?q={q}",
        }])
        self.profiles.create_profile("Work")
        self.profiles.set_setting("webpage_search_engines", [{
            "id": "webpage_beta", "name": "Beta",
            "url_template": "https://beta.example/?q={q}",
        }])
        self.profiles.set_active_profile("Default")
        self.assertEqual(
            self.profiles.get_setting("webpage_search_engines")[0]["id"],
            "webpage_alpha",
        )
        self.profiles.set_active_profile("Work")
        self.assertEqual(
            self.profiles.get_setting("webpage_search_engines")[0]["id"],
            "webpage_beta",
        )
