import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class LookupShortcutTest(unittest.TestCase):
    def test_menu_action_uses_active_profile_shortcut_application_wide(self):
        source = (ROOT / "ui" / "menu.py").read_text(encoding="utf-8")
        self.assertIn("QKeySequence(get_lookup_shortcut())", source)
        self.assertIn(
            "Qt.ShortcutContext.ApplicationShortcut",
            source,
        )
        self.assertIn("mw._immersionkitconnect_lookup_action = lookup_action", source)
        self.assertIn('QAction("Look up word", menu)', source)

    def test_settings_exposes_a_clearable_shortcut_editor(self):
        source = (ROOT / "ui" / "settings" / "dialog.py").read_text(
            encoding="utf-8"
        )
        self.assertIn("QKeySequenceEdit", source)
        self.assertIn("keySequenceChanged.connect", source)
        self.assertIn("set_lookup_shortcut(", source)
        self.assertIn("clear_lookup_shortcut_button.clicked.connect", source)
        self.assertIn("QKeySequence(get_lookup_shortcut())", source)

    def test_shortcut_is_stored_in_the_active_settings_profile(self):
        source = (ROOT / "ui" / "settings" / "preferences.py").read_text(
            encoding="utf-8"
        )
        self.assertIn('LOOKUP_SHORTCUT_KEY = "lookup_shortcut"', source)
        self.assertIn("get_setting(LOOKUP_SHORTCUT_KEY, \"\")", source)
        self.assertIn("set_setting(LOOKUP_SHORTCUT_KEY, shortcut)", source)
        self.assertIn("apply_lookup_shortcut()", source)


if __name__ == "__main__":
    unittest.main()
