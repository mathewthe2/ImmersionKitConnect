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


    def test_shortcut_action_is_not_enabled_outside_review(self):
        source = (ROOT / "ui" / "reviewer" / "controller.py").read_text(
            encoding="utf-8"
        )
        self.assertIn('getattr(mw, "state", None) != "review"', source)


if __name__ == "__main__":
    unittest.main()
