import importlib.util
import sys
import types
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
THEME_PATH = ROOT / "dictionaries" / "rendering" / "theme.py"


class DictionaryThemeTest(unittest.TestCase):
    def setUp(self):
        self.aqt = types.ModuleType("aqt")
        self.aqt.__path__ = []
        self.theme_module = types.ModuleType("aqt.theme")
        self.theme_module.theme_manager = types.SimpleNamespace(night_mode=False)
        self.previous_aqt = sys.modules.get("aqt")
        self.previous_theme = sys.modules.get("aqt.theme")
        sys.modules["aqt"] = self.aqt
        sys.modules["aqt.theme"] = self.theme_module

        spec = importlib.util.spec_from_file_location(
            "dictionary_theme_under_test",
            THEME_PATH,
        )
        self.theme = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.theme)

    def tearDown(self):
        if self.previous_aqt is None:
            sys.modules.pop("aqt", None)
        else:
            sys.modules["aqt"] = self.previous_aqt
        if self.previous_theme is None:
            sys.modules.pop("aqt.theme", None)
        else:
            sys.modules["aqt.theme"] = self.previous_theme

    def test_light_theme_uses_light_colors(self):
        self.theme_module.theme_manager.night_mode = False
        css = self.theme.get_dictionary_theme_css()
        self.assertIn("color-scheme:light", css)
        self.assertIn("--ik-background:#ffffff", css)
        self.assertIn("--ik-text:#222222", css)

    def test_dark_theme_uses_readable_dark_colors(self):
        self.theme_module.theme_manager.night_mode = True
        css = self.theme.get_dictionary_theme_css()
        self.assertIn("color-scheme:dark", css)
        self.assertIn("--ik-background:#2b2b2b", css)
        self.assertIn("--ik-text:#eeeeee", css)
        self.assertIn("--ik-border:#555555", css)
        self.assertIn("color:var(--ik-link)", css)

    def test_both_lookup_windows_use_shared_theme_styles(self):
        lookup = (ROOT / "ui" / "lookup" / "dialog.py").read_text(
            encoding="utf-8"
        )
        popup = (ROOT / "ui" / "reviewer" / "popup.py").read_text(
            encoding="utf-8"
        )
        self.assertIn("get_dictionary_theme_css()", lookup)
        self.assertIn("get_dictionary_theme_css()", popup)

    def test_entry_styles_use_theme_variables(self):
        source = (ROOT / "dictionaries" / "rendering" / "entry.py").read_text(
            encoding="utf-8"
        )
        self.assertIn("var(--ik-text", source)
        self.assertIn("var(--ik-border", source)
        self.assertIn("var(--ik-muted", source)
        self.assertIn("var(--ik-background", source)


if __name__ == "__main__":
    unittest.main()
