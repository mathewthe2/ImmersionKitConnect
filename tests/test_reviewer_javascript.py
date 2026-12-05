import unittest
from pathlib import Path


class ReviewerJavascriptTest(unittest.TestCase):
    def test_selection_bridge_is_scoped_and_uses_anki_pycmd(self):
        path = (
            Path(__file__).resolve().parents[1]
            / "ui"
            / "reviewer"
            / "reviewer.js"
        )
        source = path.read_text(encoding="utf-8")

        self.assertIn('document.getElementById("qa")', source)
        self.assertIn('qa.addEventListener("mouseup"', source)
        self.assertIn('pycmd("immersionkitconnect:lookup:"', source)
        self.assertIn("range.getBoundingClientRect()", source)
        self.assertIn("MAX_SELECTION_LENGTH = 80", source)


if __name__ == "__main__":
    unittest.main()
