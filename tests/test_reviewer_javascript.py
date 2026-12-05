import unittest
from pathlib import Path


class ReviewerJavascriptTest(unittest.TestCase):
    def test_selection_listener_handles_dynamic_reviewer_card(self):
        path = (
            Path(__file__).resolve().parents[1]
            / "ui"
            / "reviewer"
            / "reviewer.js"
        )
        source = path.read_text(encoding="utf-8")

        self.assertIn('document.addEventListener("mouseup"', source)
        self.assertIn('element.closest("#qa")', source)
        self.assertIn('pycmd(', source)
        self.assertIn('"immersionkitconnect:lookup:"', source)
        self.assertIn("MAX_SELECTION_LENGTH = 80", source)
        self.assertIn("window.__immersionKitConnectSelectionInstalled", source)


if __name__ == "__main__":
    unittest.main()
