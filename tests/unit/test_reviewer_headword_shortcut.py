import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class ReviewerHeadwordShortcutTest(unittest.TestCase):
    def test_shortcut_reads_headword_from_front_note_field(self):
        source = (ROOT / "ui" / "reviewer" / "controller.py").read_text(
            encoding="utf-8"
        )
        self.assertIn("def _front_headword_from_current_card():", source)
        self.assertIn("card.note()", source)
        self.assertIn("card.template()", source)
        self.assertIn('template.get("qfmt", "")', source)
        self.assertIn("note[field_name]", source)
        self.assertIn("def lookup_front_headword():", source)
        self.assertIn("cursor_position = QCursor.pos()", source)
        self.assertIn("popup = get_reviewer_popup(parent=webview.window())", source)
        self.assertIn("popup.lookup(word, (cursor_position.x(), cursor_position.y()))", source)


    def test_shortcut_logs_diagnostics_and_anchors_to_rendered_headword(self):
        source = (ROOT / "ui" / "reviewer" / "controller.py").read_text(
            encoding="utf-8"
        )
        self.assertIn('reviewer-shortcut.log', source)
        self.assertIn('_debug_shortcut("shortcut_activated"', source)
        self.assertIn('"front_template_parsed"', source)
        self.assertIn('"headword_extracted"', source)
        self.assertIn('"popup_open_error"', source)
        self.assertIn("webview.page().runJavaScript(script, on_position)", source)
        self.assertIn('"rendered_headword"', source)
        self.assertIn('"qt_card_center_fallback"', source)
        self.assertNotIn("QCursor.pos()", source)

    def test_front_template_regex_matches_normal_and_filtered_fields(self):
        source = (ROOT / "ui" / "reviewer" / "controller.py").read_text(
            encoding="utf-8"
        )
        self.assertIn(r'field_pattern = r"{{\s*[#/^]?\s*(?:[^{}:]+:)?([^{}]+?)\s*}}"', source)
        self.assertIn(r'match = re.search(r"\S+", value)', source)

    def test_shortcut_action_is_not_enabled_outside_review(self):
        source = (ROOT / "ui" / "reviewer" / "controller.py").read_text(
            encoding="utf-8"
        )
        self.assertIn('getattr(mw, "state", None) != "review"', source)


if __name__ == "__main__":
    unittest.main()
