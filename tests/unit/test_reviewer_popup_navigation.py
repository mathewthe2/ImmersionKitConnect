import unittest
from pathlib import Path


class ReviewerPopupNavigationTest(unittest.TestCase):
    def setUp(self):
        self.project_root = Path(__file__).resolve().parents[2]
        self.popup_source = (
            self.project_root / "ui" / "reviewer" / "popup.py"
        ).read_text(encoding="utf-8")
        self.controller_source = (
            self.project_root / "ui" / "reviewer" / "controller.py"
        ).read_text(encoding="utf-8")

    def test_popup_intercepts_relative_dictionary_links(self):
        self.assertIn("immersionkitconnect:popup-lookup:", self.popup_source)
        self.assertIn('searchParams.get("query")', self.popup_source)
        self.assertIn("event.target.closest", self.popup_source)
        self.assertIn('closest("a")', self.popup_source)
        self.assertIn("event.preventDefault()", self.popup_source)
        self.assertIn("event.stopPropagation()", self.popup_source)

    def test_popup_has_back_forward_history(self):
        self.assertIn('QPushButton("←"', self.popup_source)
        self.assertIn('QPushButton("→"', self.popup_source)
        self.assertIn("def go_back(self):", self.popup_source)
        self.assertIn("def go_forward(self):", self.popup_source)
        self.assertIn("self._history_index", self.popup_source)

    def test_popup_looks_up_all_languages_without_language_selector(self):
        self.assertNotIn("language_select", self.popup_source)
        self.assertIn("service.lookup_all(word)", self.popup_source)
        self.assertIn("service.lookup_pitch_accents_all(word)", self.popup_source)

    def test_popup_prefetches_link_targets_and_uses_bounded_cache(self):
        self.assertIn("class _DictionaryLinkParser(HTMLParser):", self.popup_source)
        self.assertIn(
            "def _schedule_link_prefetch(self, body, current_word):",
            self.popup_source,
        )
        self.assertIn(
            "self._schedule_link_prefetch(body, word)",
            self.popup_source,
        )
        self.assertIn('addEventListener("click"', self.popup_source)
        self.assertNotIn('addEventListener("mouseover"', self.popup_source)
        self.assertIn("def prefetch(self, word):", self.popup_source)
        self.assertIn("self._content_cache_limit = 64", self.popup_source)
        self.assertIn("self._prefetch_queue", self.popup_source)
        self.assertNotIn("popup-prefetch", self.controller_source)

    def test_selection_popup_is_enabled_for_reviewer_and_previewer(self):
        self.assertIn(
            "from aqt.browser.previewer import Previewer",
            self.controller_source,
        )
        self.assertIn("def _context_webview(context):", self.controller_source)
        self.assertIn("if isinstance(context, Reviewer):", self.controller_source)
        self.assertIn("if isinstance(context, Previewer):", self.controller_source)
        self.assertIn("return context._web", self.controller_source)
        self.assertIn("webview = _context_webview(context)", self.controller_source)
        self.assertIn("web_content.js.append(", self.controller_source)

    def test_selection_popup_uses_originating_top_level_window_as_owner(self):
        self.assertIn("popup_parent = webview.window()", self.controller_source)
        self.assertIn("get_reviewer_popup(parent=popup_parent)", self.controller_source)
        self.assertIn("def set_owner(self, parent):", self.popup_source)
        self.assertIn("self.setParent(parent, self._popup_window_flags)", self.popup_source)
        self.assertIn("def get_reviewer_popup(parent=None):", self.popup_source)

    def test_context_menu_lookup_keeps_preview_window_as_popup_owner(self):
        self.assertIn(
            "def _show_selected_text_lookup(word, source_webview=None):",
            self.controller_source,
        )
        self.assertIn("source_webview.window()", self.controller_source)
        self.assertIn("_show_selected_text_lookup(word, source)", self.controller_source)

    def test_popup_singleton_is_cleared_when_qt_destroys_popup(self):
        self.assertIn("def _clear_reviewer_popup(popup):", self.popup_source)
        self.assertIn('popup.destroyed.connect(', self.popup_source)
        self.assertIn("_clear_reviewer_popup(destroyed_popup)", self.popup_source)
        self.assertIn("delattr(mw, \"_immersionkitconnect_reviewer_popup\")", self.popup_source)

    def test_copy_shortcut_ignores_destroyed_lookup_webviews(self):
        self.assertIn("def _safe_selected_text(webview):", self.popup_source)
        self.assertIn("except RuntimeError:", self.popup_source)
        self.assertIn("for webview in tuple(lookup_webviews):", self.popup_source)
        self.assertIn("stale_webviews.append(webview)", self.popup_source)
        self.assertIn("if stale_webviews:", self.popup_source)

    def test_copy_shortcut_handles_popup_and_originating_card_selection(self):
        self.assertIn("def _copy_selected_text(self):", self.popup_source)
        self.assertIn("_safe_selected_text(self.webview)", self.popup_source)
        self.assertIn("def keyPressEvent(self, event):", self.popup_source)
        self.assertIn("self._copy_selected_text()", self.popup_source)
        self.assertIn("Qt.KeyboardModifier.MetaModifier", self.popup_source)
        self.assertIn("QApplication.clipboard().setText(selected_text)", self.popup_source)



    def test_massif_show_more_button_is_forwarded_to_popup(self):
        self.assertIn("data-massif-more", self.popup_source)
        self.assertIn("immersionkitconnect:massif-more", self.popup_source)
        self.assertIn("def load_more_massif(self):", self.popup_source)
        self.assertIn("max_results=next_limit", self.popup_source)
        self.assertIn("offset=current_limit", self.popup_source)
        self.assertIn("IntersectionObserver", self.popup_source)
        self.assertIn("__ikAppendMassifResults", self.popup_source)
        self.assertIn("self.webview.page().runJavaScript(", self.popup_source)
        self.assertIn("immersionkitconnect:massif-more", self.controller_source)
        self.assertIn("popup.load_more_massif()", self.controller_source)

    def test_controller_handles_popup_lookup_messages(self):
        self.assertIn(
            "immersionkitconnect:popup-lookup:",
            self.controller_source,
        )
        self.assertIn("popup.lookup(word)", self.controller_source)


if __name__ == "__main__":
    unittest.main()
