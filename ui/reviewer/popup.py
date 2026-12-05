import html
from collections import OrderedDict
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlparse

from aqt import mw
from aqt.qt import (
    QDialog, QFrame, QHBoxLayout, QLabel, QPoint,
    QPushButton, QTimer, QVBoxLayout, Qt,
)
from aqt.theme import theme_manager
from aqt.webview import AnkiWebView

from ...dictionaries.rendering import render_lookup_results
from ...dictionaries.runtime import get_dictionary_service


class _DictionaryLinkParser(HTMLParser):
    """Extract internal dictionary cross-reference targets from rendered HTML."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.words = []
        self._anchor = None

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "a" and self._anchor is None:
            self._anchor = dict(attrs)
            self._anchor["_text"] = []

    def handle_data(self, data):
        if self._anchor is not None:
            self._anchor["_text"].append(data)

    def handle_endtag(self, tag):
        if tag.lower() != "a" or self._anchor is None:
            return

        anchor = self._anchor
        self._anchor = None
        href = anchor.get("href", "")
        if href.lower().startswith(("http://", "https://")):
            return

        word = (anchor.get("data-content") or "").strip()
        if not word and href:
            params = parse_qs(urlparse(href).query)
            for key in ("query", "word", "term"):
                values = params.get(key)
                if values and values[0].strip():
                    word = values[0].strip()
                    break
        if not word:
            word = "".join(anchor["_text"]).strip()

        if word and word not in self.words:
            self.words.append(word)


class ReviewerDictionaryPopup(QDialog):
    """Small, navigable dictionary popup anchored to a reviewer selection."""

    def __init__(self, parent=None):
        flags = Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint
        super().__init__(parent or mw, flags)

        self.setObjectName("immersionkitconnect-reviewer-popup")
        self.setWindowTitle("ImmersionKit Dictionary")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)
        self.setMinimumSize(340, 150)
        self.resize(420, 320)

        self._current_word = ""
        self._history = []
        self._history_index = -1
        self._last_position = None
        self._content_cache = OrderedDict()
        self._content_cache_limit = 64
        self._prefetch_generation = 0
        self._prefetch_queue = []

        root = QVBoxLayout(self)
        root.setContentsMargins(1, 1, 1, 1)
        root.setSpacing(0)

        self.setStyleSheet(
            "#immersionkitconnect-reviewer-popup {"
            "background: palette(base); border: 1px solid palette(mid);"
            "}"
            "QLabel#ik-popup-title { font-weight: 600; padding: 7px 6px; }"
            "QPushButton { border: none; padding: 5px 9px; }"
            "QPushButton:disabled { color: palette(mid); }"
        )

        header = QFrame(self)
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(2, 2, 4, 2)
        header_layout.setSpacing(2)

        self.back_button = QPushButton("←", header)
        self.back_button.setToolTip("Back")
        self.back_button.setAccessibleName("Back")
        self.back_button.clicked.connect(self.go_back)
        header_layout.addWidget(self.back_button)

        self.forward_button = QPushButton("→", header)
        self.forward_button.setToolTip("Forward")
        self.forward_button.setAccessibleName("Forward")
        self.forward_button.clicked.connect(self.go_forward)
        header_layout.addWidget(self.forward_button)

        self.title_label = QLabel("Dictionary", header)
        self.title_label.setObjectName("ik-popup-title")
        header_layout.addWidget(self.title_label, 1)

        close_button = QPushButton("×", header)
        close_button.setToolTip("Close")
        close_button.clicked.connect(self.hide)
        header_layout.addWidget(close_button)
        root.addWidget(header)

        self.webview = AnkiWebView(self, title="ImmersionKit Reviewer Popup")
        self.webview.requiresCol = False
        root.addWidget(self.webview, 1)

        self.webview.setHtml(self._document(
            "<p>Select a word in a review card to look it up.</p>"
        ))
        self._update_navigation_buttons()

    def _document(self, body, animate=False):
        if theme_manager.night_mode:
            background, foreground = "#2b2b2b", "#eeeeee"
            muted, border, link, color_scheme = (
                "#b8b8b8", "#555555", "#8ab4f8", "dark"
            )
        else:
            background, foreground = "#ffffff", "#222222"
            muted, border, link, color_scheme = (
                "#666666", "#dddddd", "#145dbf", "light"
            )

        animation_css = (
            "@keyframes ik-popup-fade-in{from{opacity:0;}to{opacity:1;}}"
            "body{animation:ik-popup-fade-in 80ms ease-out both;}"
            "@media(prefers-reduced-motion:reduce){body{animation:none;}}"
            if animate else ""
        )

        theme_css = (
            "<style>"
            "html,body{"
            f"color-scheme:{color_scheme};color:{foreground};"
            f"background:{background};"
            "scroll-behavior:auto !important;"
            "}"
            "body{font-family:sans-serif;line-height:1.5;padding:8px 12px;margin:0;}"
            + animation_css
            + ".ik-dictionary,.ik-dictionary *{"
            f"color:{foreground} !important;"
            "}"
            ".ik-reading,.ik-source{"
            f"color:{muted} !important;"
            "}"
            ".ik-entry,.ik-definition + .ik-definition{"
            f"border-color:{border} !important;"
            "}"
            ".ik-dictionary a{"
            f"color:{link} !important;"
            "}"
            "</style>"
        )

        link_script = """
        <script>
        (function () {
            if (window.__ikDictionaryLinksInstalled) return;
            window.__ikDictionaryLinksInstalled = true;

            document.addEventListener("click", function (event) {
                const anchor = event.target.closest
                    ? event.target.closest("a")
                    : null;
                if (!anchor) return;

                const href = anchor.getAttribute("href") || "";
                if (/^https?:\/\//i.test(href)) return;

                let word = anchor.getAttribute("data-content") || "";
                if (!word && href) {
                    try {
                        const parsed = new URL(href, window.location.href);
                        word = parsed.searchParams.get("query")
                            || parsed.searchParams.get("word")
                            || parsed.searchParams.get("term")
                            || "";
                    } catch (_) {}
                }
                if (!word) word = (anchor.textContent || "").trim();
                if (!word) return;

                event.preventDefault();
                event.stopPropagation();
                if (typeof pycmd === "function") {
                    pycmd("immersionkitconnect:popup-lookup:"
                        + encodeURIComponent(word));
                }
            }, true);
        })();
        </script>
        """

        return (
            "<!doctype html><html lang='ja'><head>"
            "<meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width, initial-scale=1'>"
            + theme_css + link_script
            + "</head><body>" + body + "</body></html>"
        )

    def lookup(self, word, global_position=None, add_history=True, animate=False):
        word = str(word or "").strip()
        if not word:
            return

        if add_history:
            self._history = self._history[:self._history_index + 1]
            if not self._history or self._history[-1] != word:
                self._history.append(word)
            self._history_index = len(self._history) - 1

        self._current_word = word
        self.title_label.setText(word)
        if global_position is not None:
            self._last_position = global_position

        body = self._content_cache.get(word)
        if body is not None:
            self._content_cache.move_to_end(word)
        else:
            body = self._render_lookup_body(word)
            self._cache_content(word, body)

        self.webview.setHtml(self._document(body, animate=animate))
        self._schedule_link_prefetch(body, word)

        # setHtml() loads asynchronously. Run the reset after the new document
        # has had time to replace the previous one, then repeat after layout.
        QTimer.singleShot(100, self._reset_scroll_position)
        QTimer.singleShot(250, self._reset_scroll_position)

        self._update_navigation_buttons()
        self.adjustSize()
        self.resize(420, 320)
        if self._last_position is not None:
            self._move_into_screen(self._last_position)
        self.show()
        self.raise_()

    def _render_lookup_body(self, word):
        try:
            results = get_dictionary_service().lookup(word)
            return render_lookup_results(results) if results else (
                "<p>No dictionary entries found for <strong>"
                + html.escape(word) + "</strong>.</p>"
            )
        except Exception as exc:
            return (
                "<p>Dictionary lookup failed:</p><pre>"
                + html.escape(str(exc)) + "</pre>"
            )

    def _cache_content(self, word, body):
        self._content_cache[word] = body
        self._content_cache.move_to_end(word)
        while len(self._content_cache) > self._content_cache_limit:
            self._content_cache.popitem(last=False)

    def prefetch(self, word):
        """Render a linked entry into the bounded cache without displaying it."""
        word = str(word or "").strip()
        if not word or len(word) > 80 or word in self._content_cache:
            return
        self._cache_content(word, self._render_lookup_body(word))

    def _schedule_link_prefetch(self, body, current_word):
        """Queue cross-references as soon as the current entry is displayed."""
        parser = _DictionaryLinkParser()
        try:
            parser.feed(body)
            parser.close()
        except Exception:
            parser.words = []

        self._prefetch_generation += 1
        generation = self._prefetch_generation
        self._prefetch_queue = [
            word for word in parser.words
            if word != current_word and word not in self._content_cache
        ][:32]
        if self._prefetch_queue:
            QTimer.singleShot(
                0, lambda: self._prefetch_next(generation)
            )

    def _prefetch_next(self, generation):
        # Ignore stale work if the user has already navigated to another entry.
        if generation != self._prefetch_generation or not self._prefetch_queue:
            return

        word = self._prefetch_queue.pop(0)
        self.prefetch(word)
        if self._prefetch_queue:
            QTimer.singleShot(
                0, lambda: self._prefetch_next(generation)
            )

    def _reset_scroll_position(self):
        self.webview.eval("""
            (() => {
                const reset = () => {
                    document.documentElement.scrollTop = 0;
                    if (document.body) document.body.scrollTop = 0;
                    window.scrollTo({ left: 0, top: 0, behavior: "instant" });
                };
                reset();
                requestAnimationFrame(() => {
                    reset();
                    requestAnimationFrame(reset);
                });
            })();
        """)

    def go_back(self):
        if self._history_index <= 0:
            return
        self._history_index -= 1
        self._show_history_entry()

    def go_forward(self):
        if self._history_index >= len(self._history) - 1:
            return
        self._history_index += 1
        self._show_history_entry()

    def _show_history_entry(self):
        self.lookup(
            self._history[self._history_index],
            global_position=self._last_position,
            add_history=False,
            animate=True,
        )

    def _update_navigation_buttons(self):
        self.back_button.setEnabled(self._history_index > 0)
        self.forward_button.setEnabled(
            0 <= self._history_index < len(self._history) - 1
        )

    def _move_into_screen(self, global_position):
        point = QPoint(int(global_position[0]), int(global_position[1]))
        screen = mw.screen() if mw else None
        if screen is None:
            self.move(point)
            return

        available = screen.availableGeometry()
        x = max(available.left() + 8,
                min(point.x(), available.right() - self.width() - 8))
        y = max(available.top() + 8,
                min(point.y() + 14, available.bottom() - self.height() - 8))
        self.move(x, y)

    def closeEvent(self, event):
        self.hide()
        event.ignore()


def get_reviewer_popup():
    popup = getattr(mw, "_immersionkitconnect_reviewer_popup", None)
    if popup is None:
        popup = ReviewerDictionaryPopup(mw)
        mw._immersionkitconnect_reviewer_popup = popup
    return popup


def close_reviewer_popup():
    popup = getattr(mw, "_immersionkitconnect_reviewer_popup", None)
    if popup is not None:
        popup.hide()
