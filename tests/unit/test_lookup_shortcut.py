import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class LookupShortcutTest(unittest.TestCase):
    def test_menu_action_uses_active_profile_shortcut_application_wide(self):
        source = (ROOT / "ui" / "menu.py").read_text(encoding="utf-8")
        self.assertIn("QKeySequence(get_lookup_shortcut())", source)
        self.assertIn("Qt.ShortcutContext.ApplicationShortcut", source)
        self.assertIn("mw._immersionkitconnect_lookup_action = lookup_action", source)
        self.assertIn('QAction("Look up word", menu)', source)

    def test_settings_exposes_a_clearable_shortcut_editor(self):
        source = (ROOT / "ui" / "settings" / "dialog.py").read_text(encoding="utf-8")
        self.assertIn("QKeySequenceEdit", source)
        self.assertIn("keySequenceChanged.connect", source)
        self.assertIn("set_lookup_shortcut(", source)
        self.assertIn("clear_lookup_shortcut_button.clicked.connect", source)
        self.assertIn("QKeySequence(get_lookup_shortcut())", source)

    def test_shortcut_is_stored_in_the_active_settings_profile(self):
        source = (ROOT / "ui" / "settings" / "preferences.py").read_text(encoding="utf-8")
        self.assertIn('LOOKUP_SHORTCUT_KEY = "lookup_shortcut"', source)
        self.assertIn('get_setting(LOOKUP_SHORTCUT_KEY, "")', source)
        self.assertIn("set_setting(LOOKUP_SHORTCUT_KEY, shortcut)", source)
        self.assertIn("apply_lookup_shortcut()", source)

    def test_debugging_setting_is_off_by_default_and_profile_scoped(self):
        preferences = (ROOT / "ui" / "settings" / "preferences.py").read_text(encoding="utf-8")
        self.assertIn('DEBUGGING_ENABLED_KEY = "debugging_enabled"', preferences)
        self.assertIn("get_setting(DEBUGGING_ENABLED_KEY, False)", preferences)
        self.assertIn("set_setting(DEBUGGING_ENABLED_KEY, bool(enabled))", preferences)
        self.assertIn("refresh_debugging_menu()", preferences)

    def test_general_settings_exposes_debugging_checkbox(self):
        dialog = (ROOT / "ui" / "settings" / "dialog.py").read_text(encoding="utf-8")
        self.assertIn('QCheckBox("Enable debugging", general_tab)', dialog)
        self.assertGreater(dialog.index('QCheckBox("Enable debugging", general_tab)'), dialog.index('self.front_headword_shortcut_edit ='))
        self.assertIn("get_debugging_enabled()", dialog)
        self.assertIn("set_debugging_enabled", dialog)

    def test_debugging_menu_item_is_conditional(self):
        menu = (ROOT / "ui" / "menu.py").read_text(encoding="utf-8")
        self.assertIn('QAction("Debugging", menu)', menu)
        self.assertIn("if get_debugging_enabled():", menu)
        self.assertIn("menu.removeAction(action)", menu)
        self.assertIn("open_debugging", menu)

    def test_debugging_window_displays_log_file(self):
        viewer = (ROOT / "ui" / "debugging.py").read_text(encoding="utf-8")
        self.assertIn("reviewer-shortcut.log", viewer)
        self.assertIn("QPlainTextEdit", viewer)
        self.assertIn("setReadOnly(True)", viewer)
        self.assertIn("def refresh(self):", viewer)
        self.assertIn("self.search_edit.textChanged.connect(self._apply_filter)", viewer)
        self.assertIn("self._highlight_matches(query)", viewer)
        self.assertIn("def _highlight_matches(self, query):", viewer)
        self.assertIn("QTextEdit.ExtraSelection()", viewer)
        self.assertIn("document().find(query, cursor)", viewer)
        self.assertIn("setExtraSelections(selections)", viewer)
        self.assertIn("QKeySequence.StandardKey.Find", viewer)
        self.assertIn("self.find_shortcut.activated.connect(self._focus_search)", viewer)
        self.assertIn('QPushButton("Clear logs", self)', viewer)
        self.assertIn("path.unlink()", viewer)
        self.assertIn('QPushButton("Copy to clipboard", self)', viewer)
        self.assertIn("mw.app.clipboard().setText", viewer)

    def test_front_headword_shortcut_is_profile_scoped_and_clearable(self):
        preferences = (ROOT / "ui" / "settings" / "preferences.py").read_text(encoding="utf-8")
        dialog = (ROOT / "ui" / "settings" / "dialog.py").read_text(encoding="utf-8")
        menu = (ROOT / "ui" / "menu.py").read_text(encoding="utf-8")
        controller = (ROOT / "ui" / "reviewer" / "controller.py").read_text(encoding="utf-8")
        self.assertIn('FRONT_HEADWORD_SHORTCUT_KEY = "front_headword_shortcut"', preferences)
        self.assertIn('get_setting(FRONT_HEADWORD_SHORTCUT_KEY, "")', preferences)
        self.assertIn("set_setting(FRONT_HEADWORD_SHORTCUT_KEY, shortcut)", preferences)
        self.assertIn("apply_front_headword_shortcut()", preferences)
        self.assertIn("front_headword_shortcut_edit", dialog)
        self.assertIn("clear_front_headword_shortcut_button", dialog)
        self.assertNotIn("Look up front headword", menu)
        self.assertIn("QShortcut(sequence, mw)", controller)
        self.assertIn("Qt.ShortcutContext.ApplicationShortcut", controller)
        self.assertIn("shortcut.activated.connect(lookup_front_headword)", controller)
        self.assertIn("shortcut_value = get_front_headword_shortcut()", controller)
        self.assertIn("sequence = QKeySequence(shortcut_value)", controller)


if __name__ == "__main__":
    unittest.main()
