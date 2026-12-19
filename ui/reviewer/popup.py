import json
import html
from collections import OrderedDict
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlparse, quote
from pathlib import Path

from aqt import mw
from aqt.qt import (
    QDialog, QFrame, QHBoxLayout, QLabel, QPoint, QComboBox,
    QApplication, QEvent, QPushButton, QTimer, QVBoxLayout, QWidget, Qt, QWebEngineSettings,
)
from aqt.webview import AnkiWebView

from ...dictionaries.rendering import render_lookup_results_by_source
from ...dictionaries.rendering.resources import get_dictionary_resource_server
from ...dictionaries.rendering.theme import (
    get_dictionary_theme_css,
    is_dictionary_dark_theme,
)
from ...dictionaries.runtime import create_dictionary_runtime
from ...engines.registry import get_engine_registry
from ..settings.engines import get_engine_settings, is_engine_enabled
from ..settings.preferences import (
    get_show_dictionary_names,
    get_popup_dictionary_theme,
)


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


class _ResizeHandle(QWidget):
    """Small native resize target placed over one edge or corner."""

    def __init__(self, parent, edges, cursor):
        super().__init__(parent)
        self.edges = edges
        self.setCursor(cursor)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setStyleSheet("background: transparent;")

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            if self.parentWidget()._start_system_resize(self.edges):
                event.accept()
                return
        super().mousePressEvent(event)


def _safe_selected_text(webview):
    """Read selection text without allowing deleted Qt wrappers to escape."""
    try:
        return str(webview.selectedText() or "")
    except RuntimeError:
        return ""


class ReviewerDictionaryPopup(QDialog):
    """Small, navigable dictionary popup anchored to a reviewer selection."""

    def __init__(self, parent=None):
        # Keep the reviewer WebView focused while the dictionary is visible.
        # Besides preserving the platform's normal active text-selection
        # appearance, this lets the reviewer receive Cmd/Ctrl+C directly.
        # The application event filter below handles that shortcut.
        # WindowDoesNotAcceptFocus still allows mouse interaction with the
        # popup, without making its tool window the active window.
        self._popup_window_flags = (
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        super().__init__(parent or mw, self._popup_window_flags)

        self.setObjectName("immersionkitconnect-reviewer-popup")
        self.setWindowTitle("ImmersionKit Dictionary")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)
        self.setMinimumSize(340, 150)
        self.resize(500, 320)

        self._current_word = ""
        self._current_body = ""
        self._active_engine_id = "dictionary"
        self._massif_max_results = 0
        self._massif_loading = False
        self._kanji_map_view = "kanji"
        self._engine_registry = get_engine_registry()
        self._engine_by_index = []
        self._history = []
        self._history_index = -1
        self._last_position = None
        self._content_cache = OrderedDict()
        self._content_cache_limit = 64
        self._prefetch_generation = 0
        self._prefetch_queue = []

        root = QVBoxLayout(self)
        # Keep a small, empty border around the content so mouse events reach
        # this frameless window instead of the embedded WebView or header.
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(0)

        header = QFrame(self)
        header.setObjectName("ik-popup-header")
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

        self.engine_select = QComboBox(header)
        self.engine_select.setToolTip("Select a custom lookup engine.")
        self.engine_select.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToContents
        )
        self.engine_select.currentIndexChanged.connect(self._on_engine_changed)
        header_layout.addWidget(self.engine_select)

        # Populate the selector and its index-to-engine mapping before the
        # popup can be used. Without this, the combo can display stale UI
        # state while _on_engine_changed has no matching engine entries.
        self._refresh_engine_selector()

        self.close_button = QPushButton("×", header)
        self.close_button.setToolTip("Close")
        self.close_button.clicked.connect(self.hide)
        header_layout.addWidget(self.close_button)
        root.addWidget(header)
        self._apply_native_theme()

        self.webview = AnkiWebView(self, title="ImmersionKit Reviewer Popup")
        self.webview.requiresCol = False
        # The offline Kanji Map is served from a loopback HTTP server so its
        # root-relative Next.js assets work. Permit this embedded local content
        # to reach that loopback origin in Qt WebEngine.
        self.webview.page().settings().setAttribute(
            QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls,
            True,
        )
        root.addWidget(self.webview, 1)

        self.webview.setHtml(self._document(
            "<p>Select a word in a review card to look it up.</p>"
        ))
        self._update_navigation_buttons()
        self._create_resize_handles()

        # Watch application mouse presses so an outside click dismisses this
        # tool window without consuming the click intended for Anki.
        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)

    def set_owner(self, parent):
        """Make the popup owned by the window whose card initiated lookup.

        On Windows, a tool window owned by the main Anki window can bring
        that window to the foreground even when the selection came from the
        separate Browser previewer. Reparenting the tool window to the
        originating top-level window keeps it in that window's z-order.
        """
        parent = parent or mw
        if self.parentWidget() is parent:
            return

        # QWidget.setParent() hides a top-level window. lookup() will show it
        # again after the new owner has been assigned.
        self.setParent(parent, self._popup_window_flags)

    def _copy_selected_text(self):
        """Copy popup text first, then the selection in the originating card."""
        selected_text = _safe_selected_text(self.webview)
        if not selected_text:
            selected_text = ""
            lookup_webviews = getattr(
                mw, "_immersionkitconnect_lookup_webviews", ()
            )
            stale_webviews = []
            for webview in tuple(lookup_webviews):
                try:
                    selected_text = str(webview.selectedText() or "")
                except RuntimeError:
                    # Browser preview/reviewer WebViews can be destroyed
                    # while the popup remains alive. Ignore stale wrappers.
                    stale_webviews.append(webview)
                    continue
                if selected_text:
                    break

            if stale_webviews:
                mw._immersionkitconnect_lookup_webviews = [
                    webview for webview in lookup_webviews
                    if not any(webview is stale for stale in stale_webviews)
                ]

        if not selected_text:
            return False

        QApplication.clipboard().setText(selected_text)
        return True

    def keyPressEvent(self, event):
        """Handle copy even when the popup's non-activating WebView has focus."""
        if (
            event.key() == Qt.Key.Key_C
            and event.modifiers() & (
                Qt.KeyboardModifier.ControlModifier
                | Qt.KeyboardModifier.MetaModifier
            )
            and self._copy_selected_text()
        ):
            event.accept()
            return
        super().keyPressEvent(event)

    def eventFilter(self, watched, event):
        if (
            self.isVisible()
            and event.type() == QEvent.Type.KeyPress
            and event.key() == Qt.Key.Key_C
            and event.modifiers() & (
                Qt.KeyboardModifier.ControlModifier
                | Qt.KeyboardModifier.MetaModifier
            )
            and self._copy_selected_text()
        ):
            event.accept()
            return True

        if (
            self.isVisible()
            and event.type() == QEvent.Type.MouseButtonPress
            and hasattr(event, "globalPosition")
        ):
            global_position = event.globalPosition().toPoint()
            if not self.frameGeometry().contains(global_position):
                self.hide()
                # Do not consume the event: Anki must receive the same click.
                return False
        return super().eventFilter(watched, event)

    def _start_system_resize(self, edges):
        """Delegate resizing to the native window manager."""
        handle = self.windowHandle()
        return bool(handle and handle.startSystemResize(edges))

    def _create_resize_handles(self):
        self._resize_handles = {
            "top_left": _ResizeHandle(
                self, Qt.Edge.TopEdge | Qt.Edge.LeftEdge,
                Qt.CursorShape.SizeFDiagCursor,
            ),
            "top": _ResizeHandle(
                self, Qt.Edge.TopEdge, Qt.CursorShape.SizeVerCursor,
            ),
            "top_right": _ResizeHandle(
                self, Qt.Edge.TopEdge | Qt.Edge.RightEdge,
                Qt.CursorShape.SizeBDiagCursor,
            ),
            "right": _ResizeHandle(
                self, Qt.Edge.RightEdge, Qt.CursorShape.SizeHorCursor,
            ),
            "bottom_right": _ResizeHandle(
                self, Qt.Edge.BottomEdge | Qt.Edge.RightEdge,
                Qt.CursorShape.SizeFDiagCursor,
            ),
            "bottom": _ResizeHandle(
                self, Qt.Edge.BottomEdge, Qt.CursorShape.SizeVerCursor,
            ),
            "bottom_left": _ResizeHandle(
                self, Qt.Edge.BottomEdge | Qt.Edge.LeftEdge,
                Qt.CursorShape.SizeBDiagCursor,
            ),
            "left": _ResizeHandle(
                self, Qt.Edge.LeftEdge, Qt.CursorShape.SizeHorCursor,
            ),
        }
        self._position_resize_handles()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._position_resize_handles()

    def _position_resize_handles(self):
        if not hasattr(self, "_resize_handles"):
            return

        width = self.width()
        height = self.height()
        corner = 14
        edge = 8
        geometries = {
            "top_left": (0, 0, corner, corner),
            "top": (corner, 0, max(0, width - 2 * corner), edge),
            "top_right": (width - corner, 0, corner, corner),
            "right": (width - edge, corner, edge, max(0, height - 2 * corner)),
            "bottom_right": (width - corner, height - corner, corner, corner),
            "bottom": (
                corner, height - edge, max(0, width - 2 * corner), edge,
            ),
            "bottom_left": (0, height - corner, corner, corner),
            "left": (0, corner, edge, max(0, height - 2 * corner)),
        }
        for name, geometry in geometries.items():
            handle = self._resize_handles[name]
            handle.setGeometry(*geometry)
            handle.raise_()

    def _document(self, body):
        theme_css = (
            "<style>"
            + get_dictionary_theme_css(get_popup_dictionary_theme())
            + "html{overflow-y:scroll !important;scrollbar-gutter:stable;"
            "overflow-x:hidden;overscroll-behavior-y:none;}"
            "body{overscroll-behavior-y:none;}"
            "body{font-family:sans-serif;line-height:1.5;padding:8px 12px;margin:0;}"
            "</style>"
        )

        link_script = """
        <script>
        (function () {
            if (window.__ikDictionaryLinksInstalled) return;
            window.__ikDictionaryLinksInstalled = true;

            window.__ikAppendMassifResults = function (markup) {
                const sentinel = document.querySelector("[data-massif-more]");
                if (sentinel) {
                    const template = document.createElement("template");
                    template.innerHTML = markup;
                    sentinel.replaceWith(template.content);
                    observeMassifSentinel();
                }
            };

            let massifObserver = null;
            function observeMassifSentinel() {
                const sentinel = document.querySelector("[data-massif-more]");
                if (!sentinel || !("IntersectionObserver" in window)) return;
                if (massifObserver) massifObserver.disconnect();
                massifObserver = new IntersectionObserver(function (entries) {
                    if (!entries.some(entry => entry.isIntersecting)) return;
                    const target = entries[0].target;
                    if (target.dataset.loading === "true") return;
                    target.dataset.loading = "true";
                    if (typeof pycmd === "function") {
                        pycmd("immersionkitconnect:massif-more");
                    }
                }, { root: null, rootMargin: "250px 0px", threshold: 0 });
                massifObserver.observe(sentinel);
            }
            if (document.readyState === "loading") {
                document.addEventListener("DOMContentLoaded", observeMassifSentinel);
            } else {
                observeMassifSentinel();
            }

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

    def _apply_native_theme(self):
        """Apply the selected appearance to the native popup and toolbar."""
        dark = is_dictionary_dark_theme(get_popup_dictionary_theme())
        if dark:
            background, foreground = "#2b2b2b", "#eeeeee"
            border, toolbar = "#555555", "#242424"
            control, hover, control_border = "#414141", "#505050", "#555555"
            disabled_foreground = "#777777"
        else:
            background, foreground = "#ffffff", "#222222"
            border, toolbar = "#d0d0d0", "#f2f2f2"
            control, hover, control_border = "#e7e7e7", "#dcdcdc", "#c8c8c8"
            disabled_foreground = "#999999"
        self.setStyleSheet(
            "#immersionkitconnect-reviewer-popup {"
            f"background-color:{background};border:1px solid {border};"
            "}"
            "QFrame#ik-popup-header {"
            f"background-color:{toolbar};color:{foreground};border-bottom:1px solid {border};"
            "}"
            "QLabel#ik-popup-title {"
            f"color:{foreground};font-weight:600;padding:7px 6px;background:transparent;border:0;"
            "}"
            "QPushButton {"
            f"background-color:{toolbar};color:{foreground};border:1px solid transparent;"
            "border-radius:5px;padding:5px 9px;"
            "}"
            "QPushButton:hover:!disabled {"
            f"background-color:{hover};"
            "}"
            "QPushButton:disabled {"
            f"background-color:{toolbar};color:{disabled_foreground};"
            "border:1px solid transparent;"
            "}"
            "QComboBox {"
            f"background-color:{toolbar};color:{foreground};border:1px solid transparent;"
            "border-radius:5px;padding:4px 7px;"
            "}"
            "QComboBox:hover {"
            f"background-color:{hover};"
            "}"
            "QComboBox::drop-down {"
            "background:transparent;border:0;width:22px;"
            "}"
            "QComboBox QAbstractItemView {"
            f"background-color:{toolbar};color:{foreground};"
            f"selection-background-color:{hover};selection-color:{foreground};"
            f"border:1px solid {border};outline:0;"
            "}"
        )

    def refresh_theme(self):
        self._apply_native_theme()
        if self._current_body:
            self.webview.setHtml(self._document(self._current_body))

    def lookup(self, word, global_position=None, add_history=True):
        word = str(word or "").strip()
        if not word:
            return

        if add_history:
            self._history = self._history[:self._history_index + 1]
            if not self._history or self._history[-1] != word:
                self._history.append(word)
            self._history_index = len(self._history) - 1

        if word != self._current_word:
            self._massif_max_results = 0
            self._massif_loading = False
        self._current_word = word
        self._current_body = ""
        self.title_label.setText(word)
        if global_position is not None:
            self._last_position = global_position

        engine_id = self._active_engine_id
        cache_key = "{}:{}".format(engine_id, word)

        # Present the selected engine immediately. Do not make the user wait
        # for its network lookup before the popup switches to that engine.
        if self._last_position is not None:
            self._move_into_screen(self._last_position)
        self.show()
        self.raise_()

        cached = (
            None if engine_id == "massif"
            else self._content_cache.get(cache_key)
        )
        if cached is not None:
            self._content_cache.move_to_end(cache_key)
            self._current_body = cached
            self.webview.setHtml(self._document(cached))
            if engine_id == "dictionary":
                self._schedule_link_prefetch(cached, word)
        else:
            # No loading placeholder or worker thread: defer the lookup one
            # event-loop turn so Qt can paint the popup before the request.
            self.webview.setHtml(self._document(""))
            QTimer.singleShot(
                50, lambda w=word, e=engine_id, k=cache_key:
                    self._perform_lookup(w, e, k)
            )

        self._update_navigation_buttons()

    def _perform_lookup(self, word, engine_id, cache_key):
        if word != self._current_word or engine_id != self._active_engine_id:
            return
        body = self._render_active_engine_body(word, engine_id)
        if word != self._current_word or engine_id != self._active_engine_id:
            return
        if engine_id != "massif":
            self._cache_content(cache_key, body)
        self._current_body = body
        self.webview.setHtml(self._document(body))
        if engine_id == "dictionary":
            self._schedule_link_prefetch(body, word)
        QTimer.singleShot(100, self._reset_scroll_position)

    def _refresh_engine_selector(self):
        self._engine_registry = get_engine_registry(refresh=True)
        self._engine_by_index = [("dictionary", "Dictionary")]
        for engine in self._engine_registry.list():
            if is_engine_enabled(engine):
                self._engine_by_index.append((engine.id, engine.name))
        self.engine_select.blockSignals(True)
        self.engine_select.clear()
        for _engine_id, name in self._engine_by_index:
            self.engine_select.addItem(name)
        selected = next(
            (index for index, item in enumerate(self._engine_by_index)
             if item[0] == self._active_engine_id),
            0,
        )
        self.engine_select.setCurrentIndex(selected)
        self.engine_select.blockSignals(False)
        self._active_engine_id = self._engine_by_index[selected][0]
        if hasattr(self, "engine_select"):
            self.engine_select.setEnabled(len(self._engine_by_index) > 1)

    def _update_engine_header_visibility(self):
        """Keep the same native popup header for every lookup engine."""
        self.back_button.setVisible(True)
        self.forward_button.setVisible(True)
        self.title_label.setVisible(True)
        self.engine_select.setVisible(True)
        self.close_button.setVisible(True)

    def _on_engine_changed(self, index):
        if index < 0 or index >= len(self._engine_by_index):
            return
        engine_id = self._engine_by_index[index][0]
        if engine_id == self._active_engine_id:
            return
        self._active_engine_id = engine_id
        self._update_engine_header_visibility()
        self._massif_max_results = 0
        self._massif_loading = False
        self._content_cache.clear()
        if self._current_word:
            self.lookup(self._current_word, add_history=False)

    def _render_active_engine_body(self, word, engine_id=None):
        engine_id = engine_id or self._active_engine_id
        if engine_id == "dictionary":
            return self._render_lookup_body(word)
        engine = self._engine_registry.get(engine_id)
        if engine is None or not is_engine_enabled(engine):
            return "<p>The selected lookup engine is unavailable or disabled.</p>"
        try:
            settings = get_engine_settings(engine)
            if engine_id == "massif":
                body = engine.module.render(
                    word,
                    settings,
                    max_results=self._massif_max_results or None,
                )
            else:
                body = engine.render(word, settings)
            return str(body or "<p>No results.</p>")
        except Exception as exc:
            return (
                "<p>Lookup engine failed:</p><pre>"
                + html.escape(str(exc)) + "</pre>"
            )

    def load_more_massif(self):
        """Append the next Massif result batch without resetting scroll."""
        if (
            self._active_engine_id != "massif"
            or not self._current_word
            or self._massif_loading
        ):
            return
        engine = self._engine_registry.get("massif")
        if engine is None:
            return
        settings = get_engine_settings(engine)
        try:
            batch_size = max(1, min(100, int(settings.get("limit", 10))))
        except (TypeError, ValueError):
            batch_size = 10

        current_limit = self._massif_max_results or batch_size
        next_limit = min(10000, current_limit + batch_size)
        if next_limit <= current_limit:
            return

        self._massif_loading = True
        word = self._current_word
        engine_id = self._active_engine_id
        try:
            body = engine.module.render(
                word,
                settings,
                max_results=next_limit,
                offset=current_limit,
            )
        except Exception as exc:
            body = "<p>Could not load more Massif results: {}</p>".format(
                html.escape(str(exc))
            )

        if word != self._current_word or engine_id != self._active_engine_id:
            self._massif_loading = False
            return

        self._massif_max_results = next_limit
        javascript = (
            "if (window.__ikAppendMassifResults) "
            "window.__ikAppendMassifResults({});"
        ).format(json.dumps(str(body or "")))
        self.webview.page().runJavaScript(
            javascript,
            lambda _result: setattr(self, "_massif_loading", False),
        )

    def _render_lookup_body(self, word):
        db = None
        try:
            db, service = create_dictionary_runtime(mw.pm.profileFolder())
            results = service.lookup_all(word)
            installed = service.get_installed()
            source_paths = {
                source_id: path
                for source_id, _title, path, _enabled in installed
            }
            resource_server = get_dictionary_resource_server(
                source_paths,
                Path(mw.pm.profileFolder()) / "immersionkitconnect" / "media",
            )
            kanji_results = service.lookup_kanji(word)
            pitch_results = service.lookup_pitch_accents_all(word)
            if results or kanji_results or pitch_results:
                return render_lookup_results_by_source(
                    results,
                    kanji_results=kanji_results,
                    pitch_results=pitch_results,
                    show_dictionary_names=get_show_dictionary_names(),
                    resource_url_factory=resource_server.url_for,
                )
            return (
                "<p>No dictionary entries found for <strong>"
                + html.escape(word) + "</strong>.</p>"
            )
        except Exception as exc:
            return (
                "<p>Dictionary lookup failed:</p><pre>"
                + html.escape(str(exc)) + "</pre>"
            )
        finally:
            if db is not None:
                db.close()

    def _cache_content(self, key, body):
        self._content_cache[key] = body
        self._content_cache.move_to_end(key)
        while len(self._content_cache) > self._content_cache_limit:
            self._content_cache.popitem(last=False)

    def prefetch(self, word):
        """Render a linked entry into the cache."""
        word = str(word or "").strip()
        key = word
        if not word or len(word) > 80 or key in self._content_cache:
            return
        self._cache_content(key, self._render_lookup_body(word))

    def _schedule_link_prefetch(self, body, current_word):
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
        word = self._history[self._history_index]
        self.lookup(word, global_position=self._last_position, add_history=False)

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


def _clear_reviewer_popup(popup):
    """Forget the singleton when Qt destroys its underlying C++ object."""
    if getattr(mw, "_immersionkitconnect_reviewer_popup", None) is popup:
        delattr(mw, "_immersionkitconnect_reviewer_popup")


def get_reviewer_popup(parent=None):
    """Return a live shared popup, optionally owned by the initiating window.

    The popup is a child of its owner. Closing a Browser preview therefore
    destroys its Qt object even though the Python singleton may otherwise
    keep a wrapper reference. Clear that reference from QObject.destroyed so
    the next lookup creates a fresh popup instead of calling methods on a
    deleted C++ object.
    """
    popup = getattr(mw, "_immersionkitconnect_reviewer_popup", None)
    if popup is None:
        popup = ReviewerDictionaryPopup(parent or mw)
        mw._immersionkitconnect_reviewer_popup = popup
        popup.destroyed.connect(
            lambda *_args, destroyed_popup=popup:
                _clear_reviewer_popup(destroyed_popup)
        )
    elif parent is not None:
        popup.set_owner(parent)
    return popup


def close_reviewer_popup():
    popup = getattr(mw, "_immersionkitconnect_reviewer_popup", None)
    if popup is not None:
        popup.hide()
