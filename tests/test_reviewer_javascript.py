import unittest
from pathlib import Path

from immersionkitconnect.ui.reviewer.controller import _card_will_show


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
        self.assertIn('"immersionkitconnect:lookup:"', source)
        self.assertIn("range.getBoundingClientRect()", source)
        self.assertIn("MAX_SELECTION_LENGTH = 80", source)

    def test_script_is_added_only_to_review_question_and_answer(self):
        original = "<div>card</div>"

        self.assertEqual(
            _card_will_show(original, None, "previewQuestion"),
            original,
        )
        self.assertEqual(
            _card_will_show(original, None, "clayoutAnswer"),
            original,
        )

        question = _card_will_show(original, None, "reviewQuestion")
        answer = _card_will_show(original, None, "reviewAnswer")

        self.assertIn("<script>", question)
        self.assertIn("immersionkitconnect:lookup:", question)
        self.assertIn("<script>", answer)


if __name__ == "__main__":
    unittest.main()
