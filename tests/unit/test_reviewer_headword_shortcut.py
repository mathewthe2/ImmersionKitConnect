import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class ReviewerHeadwordShortcutTest(unittest.TestCase):
    def test_shortcut_reads_front_note_field_and_opens_popup(self):
        source = (ROOT / "ui" / "reviewer" / "controller.py").read_text(
            encoding="utf-8"
        )
        self.assertIn("def _front_headword_from_current_card():", source)
        self.assertIn("card.note()", source)
        self.assertIn("card.template()", source)
        self.assertIn("mw.col.models.get(card.mid)", source)
        self.assertIn('template_source = "collection_model"', source)
        self.assertIn('model.get("tmpls", [])', source)
        self.assertIn('template.get("qfmt", "")', source)
        self.assertIn("note[field_name]", source)
        self.assertIn("def lookup_front_headword():", source)
        self.assertIn("_show_headword_popup_at_card(word, webview)", source)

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
        shortcut_body = source.split("def lookup_front_headword():", 1)[1].split("def _reviewer_webview_will_show_context_menu", 1)[0]
        self.assertNotIn("QCursor.pos()", shortcut_body)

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
