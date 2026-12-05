import unittest
from pathlib import Path


class ReviewerPopupNavigationTest(unittest.TestCase):
    def test_popup_intercepts_relative_dictionary_links(self):
        path = (
            Path(__file__).resolve().parents[1]
            / "ui"
            / "reviewer"
            / "popup.py"
        )
        source = path.read_text(encoding="utf-8")

        self.assertIn("immersionkitconnect:popup-lookup:", source)
        self.assertIn('searchParams.get("query")', source)
        self.assertIn('anchor.closest("a")', source)
        self.assertIn("event.preventDefault()", source)

    def test_popup_has_back_forward_history(self):
        path = (
            Path(__file__).resolve().parents[1]
            / "ui"
            / "reviewer"
            / "popup.py"
        )
        source = path.read_text(encoding="utf-8")

        self.assertIn('QPushButton("←"', source)
        self.assertIn('QPushButton("→"', source)
        self.assertIn("def go_back(self):", source)
        self.assertIn("def go_forward(self):", source)
        self.assertIn("self._history_index", source)

    def test_controller_handles_popup_lookup_messages(self):
        path = (
            Path(__file__).resolve().parents[1]
            / "ui"
            / "reviewer"
            / "controller.py"
        )
        source = path.read_text(encoding="utf-8")

        self.assertIn("immersionkitconnect:popup-lookup:", source)
        self.assertIn("popup.lookup(word)", source)


if __name__ == "__main__":
    unittest.main()
