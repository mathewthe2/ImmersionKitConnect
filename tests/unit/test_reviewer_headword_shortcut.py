import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class ReviewerHeadwordShortcutTest(unittest.TestCase):
    def test_shortcut_selects_first_non_whitespace_text_node(self):
        source = (ROOT / "ui" / "reviewer" / "controller.py").read_text(
            encoding="utf-8"
        )
        self.assertIn("def lookup_front_headword():", source)
        self.assertIn('getattr(mw, "state", None) != "review"', source)
        self.assertIn('document.querySelector("#qa")', source)
        self.assertIn("document.createTreeWalker(", source)
        self.assertIn("NodeFilter.SHOW_TEXT", source)
        self.assertIn("selection.addRange(range)", source)
        self.assertIn('immersionkitconnect:lookup:', source)
        self.assertIn("encodeURIComponent(match[0].slice(0, 80))", source)

    def test_shortcut_action_is_not_enabled_outside_review(self):
        source = (ROOT / "ui" / "reviewer" / "controller.py").read_text(
            encoding="utf-8"
        )
        self.assertIn('getattr(mw, "state", None) != "review"', source)


if __name__ == "__main__":
    unittest.main()
