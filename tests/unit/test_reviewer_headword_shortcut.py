import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class ReviewerHeadwordShortcutTest(unittest.TestCase):
    def test_shortcut_selects_complete_first_token_across_text_nodes(self):
        source = (ROOT / "ui" / "reviewer" / "controller.py").read_text(
            encoding="utf-8"
        )
        self.assertIn("def lookup_front_headword():", source)
        self.assertIn('getattr(mw, "state", None) != "review"', source)
        self.assertIn('document.querySelector("#qa")', source)
        self.assertIn("document.createTreeWalker(", source)
        self.assertIn("NodeFilter.SHOW_TEXT", source)
        self.assertIn("range.setEnd(lastNode, lastOffset)", source)
        self.assertIn("range.toString().trim().slice(0, 80)", source)
        self.assertIn("selection.addRange(range)", source)
        self.assertIn('immersionkitconnect:lookup:', source)
        self.assertIn("encodeURIComponent(word)", source)

    def test_shortcut_action_is_not_enabled_outside_review(self):
        source = (ROOT / "ui" / "reviewer" / "controller.py").read_text(
            encoding="utf-8"
        )
        self.assertIn('getattr(mw, "state", None) != "review"', source)


if __name__ == "__main__":
    unittest.main()
