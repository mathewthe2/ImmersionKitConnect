import unittest
from pathlib import Path


class ReviewerPopupNavigationTest(unittest.TestCase):
    def test_popup_intercepts_relative_dictionary_links(self):
        path = (
            Path(__file__).resolve().parents[2]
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
            Path(__file__).resolve().parents[2]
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

    def test_popup_prefetches_link_targets_and_uses_bounded_cache(self):
        popup_path = (
            Path(__file__).resolve().parents[2]
            / "ui"
            / "reviewer"
            / "popup.py"
        )
        popup_source = popup_path.read_text(encoding="utf-8")
        controller_path = (
            Path(__file__).resolve().parents[2]
            / "ui"
            / "reviewer"
            / "controller.py"
        )
        controller_source = controller_path.read_text(encoding="utf-8")

        self.assertIn("class _DictionaryLinkParser(HTMLParser):", popup_source)
        self.assertIn("def _schedule_link_prefetch(self, body, current_word):", popup_source)
        self.assertIn("self._schedule_link_prefetch(body, word)", popup_source)
        self.assertNotIn('addEventListener("mouseover"', popup_source)
        self.assertNotIn("popup-prefetch", popup_source)
        self.assertIn("def prefetch(self, word):", popup_source)
        self.assertIn("self._content_cache_limit = 64", popup_source)
        self.assertNotIn("popup-prefetch", controller_source)

    def test_selection_popup_is_enabled_for_reviewer_and_previewer(self):
        path = (
            Path(__file__).resolve().parents[2]
            / "ui"
            / "reviewer"
            / "controller.py"
        )
        source = path.read_text(encoding="utf-8")

        self.assertIn("from aqt.browser.previewer import Previewer", source)
        self.assertIn("def _context_webview(context):", source)
        self.assertIn("if isinstance(context, Reviewer):", source)
        self.assertIn("if isinstance(context, Previewer):", source)
        self.assertIn("return context._web", source)
        self.assertIn("webview = _context_webview(context)", source)
        self.assertIn("web_content.js.append(", source)

    def test_controller_handles_popup_lookup_messages(self):
        path = (
            Path(__file__).resolve().parents[2]
            / "ui"
            / "reviewer"
            / "controller.py"
        )
        source = path.read_text(encoding="utf-8")

        self.assertIn("immersionkitconnect:popup-lookup:", source)
        self.assertIn("popup.lookup(word)", source)


if __name__ == "__main__":
    unittest.main()
