import html
import json
from collections import OrderedDict
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlparse

from aqt import mw
from aqt.qt import (
    QDialog, QFrame, QHBoxLayout, QLabel, QPoint, QComboBox,
    QApplication, QEvent, QPushButton, QTimer, QVBoxLayout, QWidget, Qt,
    QUrl, QWebEngineScript,
)
from aqt.webview import AnkiWebView, AnkiWebViewKind

from ...dictionaries.rendering import render_lookup_results
from ...dictionaries.rendering.theme import get_dictionary_theme_css
from ...dictionaries.runtime import create_dictionary_runtime
from ...engines.registry import get_engine_registry
from ..settings.engines import get_engine_settings, is_engine_enabled
from ..settings.preferences import get_show_dictionary_names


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
        self._active_engine_id = "dictionary"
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

        self.engine_select = QComboBox(header)
        self.engine_select.setToolTip("Select a custom lookup engine.")
        self.engine_select.currentIndexChanged.connect(self._on_engine_changed)
        header_layout.addWidget(self.engine_select)

        close_button = QPushButton("×", header)
        close_button.setToolTip("Close")
        close_button.clicked.connect(self.hide)
        header_layout.addWidget(close_button)
        self._refresh_engine_selector()
        root.addWidget(header)

        self.webpage_status = QLabel(self)
        self.webpage_status.setWordWrap(True)
        self.webpage_status.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self.webpage_status.setStyleSheet(
            "QLabel { padding: 4px 7px; color: palette(text); "
            "background: palette(alternate-base); font-size: 11px; }"
        )
        self.webpage_status.hide()
        root.addWidget(self.webpage_status)

        self.webview = AnkiWebView(
            self,
            title="ImmersionKit Reviewer Popup",
            kind=AnkiWebViewKind.EDITOR,
        )
        self.webview.requiresCol = False
        self.webview.loadStarted.connect(self._on_webpage_load_started)
        self.webview.loadProgress.connect(self._on_webpage_load_progress)
        self.webview.loadFinished.connect(self._on_webpage_load_finished)
        self.webview.urlChanged.connect(self._on_webpage_url_changed)
        page = self.webview.page()
        self._install_webpage_diagnostics(page)
        loading_changed = getattr(page, "loadingChanged", None)
        if loading_changed is not None:
            loading_changed.connect(self._on_webpage_loading_changed)
        root.addWidget(self.webview, 1)

        self._webpage_debug_active = False
        self._webpage_target_url = ""
        self._webpage_last_error = ""
        self._webpage_inspection_generation = 0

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

    def eventFilter(self, watched, event):
        if self.isVisible() and event.type() == QEvent.Type.KeyPress:
            # Showing the tool window can move keyboard focus away from the
            # reviewer WebView while leaving its text selection highlighted.
            # Route Cmd+C (macOS) / Ctrl+C (Windows and Linux) to that
            # selection, but leave normal copying inside the dictionary popup
            # to Qt/WebEngine.
            if (
                event.key() == Qt.Key.Key_C
                and event.modifiers() & (
                    Qt.KeyboardModifier.ControlModifier
                    | Qt.KeyboardModifier.MetaModifier
                )
                and not _safe_selected_text(self.webview)
            ):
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
                        # while the popup remains alive. Do not let a stale
                        # PyQt wrapper break the application's event filter.
                        stale_webviews.append(webview)
                        continue
                    if selected_text:
                        break

                if stale_webviews:
                    mw._immersionkitconnect_lookup_webviews = [
                        webview for webview in lookup_webviews
                        if not any(webview is stale for stale in stale_webviews)
                    ]

                if selected_text:
                    QApplication.clipboard().setText(selected_text)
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
            + get_dictionary_theme_css()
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

    def _set_webpage_status(self, message):
        if not self._webpage_debug_active:
            return
        self.webpage_status.setText(message)
        self.webpage_status.show()

    def _current_webpage_url(self):
        return self.webview.url()

    def _is_remote_webpage_url(self, url=None):
        """Ignore Anki's local legacyPageData document in webpage diagnostics."""
        url = url or self._current_webpage_url()
        scheme = str(url.scheme() or "").lower()
        host = str(url.host() or "").lower()
        return (
            scheme in ("http", "https")
            and host not in ("", "localhost", "127.0.0.1", "::1")
        )

    @staticmethod
    def _loading_info_value(info, name):
        """Read a QWebEngineLoadingInfo value across Qt bindings."""
        value = getattr(info, name, None)
        if callable(value):
            try:
                value = value()
            except (RuntimeError, TypeError):
                return None
        if value is None:
            return None
        if hasattr(value, "toString") and callable(value.toString):
            try:
                rendered = value.toString()
                if rendered:
                    return str(rendered)
            except RuntimeError:
                pass
        return str(value)

    def _webpage_status_context(self):
        page = self.webview.page()
        current_url = self._current_webpage_url().toString()
        requested_url = ""
        requested = getattr(page, "requestedUrl", None)
        if callable(requested):
            try:
                requested_url = requested().toString()
            except RuntimeError:
                pass
        return "Target URL: {}\nRequested URL: {}\nCurrent URL: {}".format(
            self._webpage_target_url or "(unknown)",
            requested_url or "(not available)",
            current_url or "(not available)",
        )

    def _on_webpage_load_started(self):
        if not self._webpage_debug_active:
            return
        if not self._is_remote_webpage_url():
            self._set_webpage_status(
                "Waiting for remote navigation...\n"
                + self._webpage_status_context()
            )
            return
        self._webpage_last_error = ""
        self._set_webpage_status(
            "Remote page load started.\n" + self._webpage_status_context()
        )

    def _on_webpage_load_progress(self, progress):
        if not self._webpage_debug_active:
            return
        if not self._is_remote_webpage_url():
            self._set_webpage_status(
                "Waiting for remote navigation...\n"
                + self._webpage_status_context()
            )
            return
        self._set_webpage_status(
            "Remote page loading: {}%\n{}".format(
                progress, self._webpage_status_context()
            )
        )

    def _install_webpage_diagnostics(self, page):
        """Capture page errors from document creation, before site scripts run."""
        script = QWebEngineScript()
        script.setName("immersionkitconnect-webpage-diagnostics")
        script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
        script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
        script.setRunsOnSubFrames(True)
        script.setSourceCode("""
            (() => {
                if (window.__ikWebpageDiagnostics) return;
                const diagnostics = { errors: [] };
                const record = (kind, message) => {
                    diagnostics.errors.push({
                        kind: kind,
                        message: String(message || "").slice(0, 1000)
                    });
                    if (diagnostics.errors.length > 20) diagnostics.errors.shift();
                };
                window.addEventListener("error", event => {
                    record("error", event.message || event.error || event.filename);
                });
                window.addEventListener("unhandledrejection", event => {
                    record("unhandledrejection", event.reason);
                });
                const originalError = console.error.bind(console);
                console.error = (...args) => {
                    record("console.error", args.map(String).join(" "));
                    originalError(...args);
                };
                window.__ikWebpageDiagnostics = diagnostics;
            })();
        """)
        page.scripts().insert(script)

    def _inspect_webpage(self, generation, delay_label):
        """Report DOM state and captured JavaScript errors after navigation."""
        if (
            not self._webpage_debug_active
            or generation != self._webpage_inspection_generation
            or not self._is_remote_webpage_url()
        ):
            return

        javascript = """
            (() => {
                const body = document.body;
                const text = body ? (body.innerText || "").trim() : "";
                const diagnostics = window.__ikWebpageDiagnostics || { errors: [] };
                return JSON.stringify({
                    title: document.title || "",
                    ready_state: document.readyState,
                    body_text_length: text.length,
                    body_text_excerpt: text.slice(0, 500),
                    body_html_length: body ? body.innerHTML.length : 0,
                    document_html_length: document.documentElement
                        ? document.documentElement.outerHTML.length : 0,
                    errors: diagnostics.errors || []
                });
            })();
        """

        callback_state = {"called": False}

        def on_result(raw_result):
            callback_state["called"] = True
            if (
                not self._webpage_debug_active
                or generation != self._webpage_inspection_generation
            ):
                return
            if not isinstance(raw_result, str):
                self._set_webpage_status(
                    "PAGE DIAGNOSTICS FAILED ({})\\n"
                    "JavaScript ran, but Qt returned {!r} instead of JSON.\\n"
                    .format(delay_label, raw_result)
                    + self._webpage_status_context()
                )
                return
            try:
                result = json.loads(raw_result)
            except (TypeError, ValueError) as error:
                self._set_webpage_status(
                    "PAGE DIAGNOSTICS FAILED ({})\\n"
                    "Could not parse JavaScript result: {}\\n"
                    .format(delay_label, error)
                    + self._webpage_status_context()
                )
                return
            errors = result.get("errors") or []
            lines = [
                "PAGE DIAGNOSTICS ({})".format(delay_label),
                "Title: {}".format(result.get("title") or "(empty)"),
                "Ready state: {}".format(result.get("ready_state") or "(unknown)"),
                "Body text length: {}".format(result.get("body_text_length", 0)),
                "Body HTML length: {}".format(result.get("body_html_length", 0)),
                "Document HTML length: {}".format(
                    result.get("document_html_length", 0)
                ),
                "Body text: {}".format(
                    (result.get("body_text_excerpt") or "(empty)")
                    .replace("\n", " ")[:500]
                ),
                "JavaScript errors: {}".format(len(errors)),
            ]
            for error in errors[-10:]:
                lines.append("{}: {}".format(
                    error.get("kind", "error"), error.get("message", "")
                ))
            self._set_webpage_status(
                "\n".join(lines) + "\n" + self._webpage_status_context()
            )

        try:
            self.webview.page().runJavaScript(javascript, on_result)
        except Exception as error:
            callback_state["called"] = True
            self._set_webpage_status(
                "PAGE DIAGNOSTICS FAILED ({})\\n"
                "Could not execute JavaScript: {}\\n".format(delay_label, error)
                + self._webpage_status_context()
            )
            return

        def on_timeout():
            if (
                callback_state["called"]
                or not self._webpage_debug_active
                or generation != self._webpage_inspection_generation
            ):
                return
            self._set_webpage_status(
                "PAGE DIAGNOSTICS TIMED OUT ({})\\n"
                "Qt WebEngine did not invoke the JavaScript result callback.\\n"
                .format(delay_label)
                + self._webpage_status_context()
            )

        QTimer.singleShot(2000, on_timeout)

    def _on_webpage_load_finished(self, ok):
        if not self._webpage_debug_active:
            return
        if not self._is_remote_webpage_url():
            self._set_webpage_status(
                "Local Anki placeholder loaded; remote navigation has not "
                "started.\n" + self._webpage_status_context()
            )
            return
        if ok:
            generation = self._webpage_inspection_generation
            self._set_webpage_status(
                "Remote page load finished; inspecting rendered content...\n"
                + self._webpage_status_context()
            )
            self._inspect_webpage(generation, "immediately")
            QTimer.singleShot(
                2000, lambda g=generation:
                    self._inspect_webpage(g, "after 2 seconds")
            )
            QTimer.singleShot(
                5000, lambda g=generation:
                    self._inspect_webpage(g, "after 5 seconds")
            )
        else:
            if not self._webpage_last_error:
                self._webpage_last_error = (
                    "Qt WebEngine reported loadFinished(False), but did not "
                    "provide a loading error. See the URL details below."
                )
            self._set_webpage_status(
                "REMOTE LOAD FAILED\n{}\n{}".format(
                    self._webpage_last_error, self._webpage_status_context()
                )
            )

    def _on_webpage_url_changed(self, url):
        if not self._webpage_debug_active:
            return
        if self._is_remote_webpage_url(url):
            self._set_webpage_status(
                "Remote navigation: {}\n{}".format(
                    url.toString(), self._webpage_status_context()
                )
            )
        else:
            self._set_webpage_status(
                "Anki local page (not the remote site). Waiting for remote "
                "navigation...\n" + self._webpage_status_context()
            )

    def _on_webpage_loading_changed(self, info):
        if not self._webpage_debug_active:
            return

        # Use the URL attached to this loading event. The WebView's current
        # URL can still be the local Anki placeholder while Qt is reporting
        # the remote request's failure.
        info_url = self._loading_info_value(info, "url")
        try:
            event_url = QUrl(info_url) if info_url else None
        except (RuntimeError, TypeError):
            event_url = None
        if event_url is None or not self._is_remote_webpage_url(event_url):
            return

        error = self._loading_info_value(info, "errorString")
        domain = self._loading_info_value(info, "errorDomain")
        code = self._loading_info_value(info, "errorCode")
        status = self._loading_info_value(info, "status")
        is_error_page = self._loading_info_value(info, "isErrorPage")
        if error or is_error_page == "True":
            details = [
                "Error: {}".format(error or "(no error string supplied)"),
                "Error domain: {}".format(domain or "(unavailable)"),
                "Error code: {}".format(code or "(unavailable)"),
                "Load status: {}".format(status or "(unavailable)"),
                "Error page: {}".format(is_error_page or "(unavailable)"),
                "Failed URL: {}".format(info_url),
            ]
            self._webpage_last_error = "\n".join(details)
            self._set_webpage_status(
                "REMOTE LOAD ERROR\n{}\n{}".format(
                    self._webpage_last_error, self._webpage_status_context()
                )
            )

    def _start_webpage_debug(self, url):
        self._webpage_inspection_generation += 1
        self._webpage_debug_active = True
        self._webpage_target_url = str(url)
        self._webpage_last_error = ""
        self.webpage_status.show()
        self._set_webpage_status(
            "Preparing remote navigation...\n"
            + self._webpage_status_context()
        )

    def _stop_webpage_debug(self):
        self._webpage_debug_active = False
        self.webpage_status.hide()

    def lookup(self, word, global_position=None, add_history=True):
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

        engine_id = self._active_engine_id
        cache_key = "{}:{}".format(engine_id, word)

        # Present the selected engine immediately. Do not make the user wait
        # for its network lookup before the popup switches to that engine.
        if self._last_position is not None:
            self._move_into_screen(self._last_position)
        self.show()
        self.raise_()

        cached = self._content_cache.get(cache_key)
        if cached is not None:
            self._content_cache.move_to_end(cache_key)
            if self._is_webpage_engine(engine_id):
                self._start_webpage_debug(cached)
                self.webview.set_open_links_externally(False)
                self.webview.load_url(QUrl(cached))
            else:
                self._stop_webpage_debug()
                self.webview.setHtml(self._document(cached))
            if engine_id == "dictionary":
                self._schedule_link_prefetch(cached, word)
        else:
            # No loading placeholder or worker thread: defer the lookup one
            # event-loop turn so Qt can paint the popup before the request.
            if self._is_webpage_engine(engine_id):
                self._start_webpage_debug("Preparing webpage lookup...")
                self.webview.set_open_links_externally(False)
                self.webview.setHtml(self._document("<p>Loading webpage...</p>"))
            else:
                self._stop_webpage_debug()
                self.webview.setHtml(self._document(""))
            QTimer.singleShot(
                50, lambda w=word, e=engine_id, k=cache_key:
                    self._perform_lookup(w, e, k)
            )

        self._update_navigation_buttons()

    def _is_webpage_engine(self, engine_id):
        engine = self._engine_registry.get(engine_id)
        return bool(
            engine is not None and getattr(engine.module, "IS_WEBPAGE", False)
        )

    def _perform_lookup(self, word, engine_id, cache_key):
        if word != self._current_word or engine_id != self._active_engine_id:
            return
        body = self._render_active_engine_body(word, engine_id)
        if word != self._current_word or engine_id != self._active_engine_id:
            return
        self._cache_content(cache_key, body)
        if self._is_webpage_engine(engine_id):
            self._start_webpage_debug(body)
            self.webview.set_open_links_externally(False)
            self.webview.load_url(QUrl(body))
        else:
            self._stop_webpage_debug()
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

    def _on_engine_changed(self, index):
        if index < 0 or index >= len(self._engine_by_index):
            return
        engine_id = self._engine_by_index[index][0]
        if engine_id == self._active_engine_id:
            return
        self._active_engine_id = engine_id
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
            body = engine.render(word, get_engine_settings(engine))
            return str(body or "<p>No results.</p>")
        except Exception as exc:
            return (
                "<p>Lookup engine failed:</p><pre>"
                + html.escape(str(exc)) + "</pre>"
            )

    def _render_lookup_body(self, word):
        db = None
        try:
            db, service = create_dictionary_runtime(mw.pm.profileFolder())
            results = service.lookup_all(word)
            kanji_results = service.lookup_kanji(word)
            pitch_results = service.lookup_pitch_accents_all(word)
            if results or kanji_results or pitch_results:
                return render_lookup_results(
                    results,
                    kanji_results=kanji_results,
                    pitch_results=pitch_results,
                    show_dictionary_names=get_show_dictionary_names(),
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
