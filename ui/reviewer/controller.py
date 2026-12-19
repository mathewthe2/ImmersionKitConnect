from urllib.parse import unquote

from aqt import gui_hooks, mw
from aqt.browser.previewer import Previewer
from aqt.qt import QCursor, QKeySequence, QPoint, QShortcut, QTimer, Qt
from aqt.reviewer import Reviewer

from ..settings.preferences import get_front_headword_shortcut
from .popup import close_reviewer_popup, get_reviewer_popup


def _context_webview(context):
    """Return the card WebView for review and browser preview contexts."""
    if isinstance(context, Reviewer):
        return context.web
    if isinstance(context, Previewer):
        return context._web
    return None


def _reviewer_webview_will_set_content(web_content, context):
    """Load the selection listener into review and browser preview WebViews."""
    webview = _context_webview(context)
    if webview is None:
        return

    webviews = getattr(mw, "_immersionkitconnect_lookup_webviews", None)
    if webviews is None:
        webviews = []
        mw._immersionkitconnect_lookup_webviews = webviews
    if not any(existing is webview for existing in webviews):
        webviews.append(webview)

    addon_package = mw.addonManager.addonFromModule(__name__)
    web_content.js.append(
        f"/_addons/{addon_package}/ui/reviewer/reviewer.js"
    )


def _handle_js_message(handled, message, context):
    if message == "immersionkitconnect:massif-more":
        def load_more():
            popup = getattr(mw, "_immersionkitconnect_reviewer_popup", None)
            if popup is not None and popup.isVisible():
                popup.load_more_massif()

        QTimer.singleShot(0, load_more)
        return (True, None)

    popup_prefix = "immersionkitconnect:popup-lookup:"
    if isinstance(message, str) and message.startswith(popup_prefix):
        word = unquote(message[len(popup_prefix):]).strip()
        if not word or len(word) > 80:
            return (True, None)

        def show_linked_entry():
            popup = get_reviewer_popup()
            if popup.isVisible():
                popup.lookup(word)

        QTimer.singleShot(0, show_linked_entry)
        return (True, None)

    prefix = "immersionkitconnect:lookup:"
    if not isinstance(message, str) or not message.startswith(prefix):
        return handled

    webview = _context_webview(context)
    if webview is None:
        return handled

    try:
        payload = message[len(prefix):].split(":")
        if len(payload) != 3:
            return (True, None)

        word = unquote(payload[0]).strip()
        x = int(payload[1])
        y = int(payload[2])
        if not word or len(word) > 80:
            return (True, None)

    except (TypeError, ValueError):
        return (True, None)

    global_position = webview.mapToGlobal(QPoint(x, y))
    popup_parent = webview.window()

    def show_popup():
        popup = get_reviewer_popup(parent=popup_parent)
        popup.lookup(word, (global_position.x(), global_position.y()))

    QTimer.singleShot(0, show_popup)
    return (True, None)


def _show_selected_text_lookup(word, source_webview=None):
    """Update the existing popup for text chosen from a context menu."""
    word = str(word or "").strip()
    if not word or len(word) > 80:
        return

    popup_parent = (
        source_webview.window() if source_webview is not None else None
    )

    def show_popup():
        popup = get_reviewer_popup(parent=popup_parent)
        if popup.isVisible():
            popup.lookup(word)
        else:
            cursor_position = QCursor.pos()
            popup.lookup(word, (cursor_position.x(), cursor_position.y()))

    QTimer.singleShot(0, show_popup)


def apply_front_headword_shortcut():
    """Install or update the application-wide reviewer headword shortcut."""
    shortcut = getattr(mw, "_immersionkitconnect_front_headword_shortcut", None)
    sequence = QKeySequence(get_front_headword_shortcut())
    if shortcut is None:
        shortcut = QShortcut(sequence, mw)
        shortcut.setContext(Qt.ShortcutContext.ApplicationShortcut)
        shortcut.activated.connect(lookup_front_headword)
        mw._immersionkitconnect_front_headword_shortcut = shortcut
    else:
        shortcut.setKey(sequence)


def lookup_front_headword():
    """Select the card's first non-whitespace run and use normal lookup flow."""
    if getattr(mw, "state", None) != "review":
        return

    reviewer = getattr(mw, "reviewer", None)
    webview = getattr(reviewer, "web", None)
    if webview is None:
        return

    webview.eval(r"""
        (() => {
            const card = document.querySelector("#qa");
            if (!card) return;

            const walker = document.createTreeWalker(
                card,
                NodeFilter.SHOW_TEXT
            );
            let firstNode = null;
            let firstOffset = 0;
            let lastNode = null;
            let lastOffset = 0;
            let finished = false;
            let textNode;

            while ((textNode = walker.nextNode())) {
                const value = textNode.nodeValue || "";
                for (let index = 0; index < value.length; index += 1) {
                    if (/\\s/.test(value[index])) {
                        if (firstNode) {
                            finished = true;
                            break;
                        }
                        continue;
                    }

                    if (!firstNode) {
                        firstNode = textNode;
                        firstOffset = index;
                    }
                    lastNode = textNode;
                    lastOffset = index + 1;
                }
                if (finished) break;
            }

            if (!firstNode || !lastNode) return;

            const range = document.createRange();
            range.setStart(firstNode, firstOffset);
            range.setEnd(lastNode, lastOffset);

            const word = range.toString().trim().slice(0, 80);
            const selection = window.getSelection();
            if (!word || !selection) return;

            selection.removeAllRanges();
            selection.addRange(range);

            const rect = range.getBoundingClientRect();
            if (!rect || (!rect.width && !rect.height)) return;

            if (typeof pycmd === "function") {
                pycmd(
                    "immersionkitconnect:lookup:"
                    + encodeURIComponent(word)
                    + ":" + Math.round(rect.left)
                    + ":" + Math.round(rect.bottom)
                );
            }
        })();
    """)

def _reviewer_webview_will_show_context_menu(webview, menu):
    """Add a dictionary action to supported review and preview WebViews."""
    reviewer = getattr(mw, "reviewer", None)
    reviewer_webview = getattr(reviewer, "web", None)
    popup = getattr(mw, "_immersionkitconnect_reviewer_popup", None)
    popup_webview = getattr(popup, "webview", None) if popup is not None else None
    lookup_webviews = getattr(mw, "_immersionkitconnect_lookup_webviews", ())

    is_lookup_webview = (
        webview is reviewer_webview
        or any(existing is webview for existing in lookup_webviews)
        or webview is popup_webview
    )
    if not is_lookup_webview:
        return
    if webview is popup_webview and (popup is None or not popup.isVisible()):
        return

    selected_text = str(webview.selectedText() or "").strip()
    if not selected_text or len(selected_text) > 80:
        return

    menu.addSeparator()
    action = menu.addAction("Look up “{}”".format(selected_text))
    action.triggered.connect(
        lambda checked=False, word=selected_text, source=webview:
            _show_selected_text_lookup(word, source)
    )


def _on_reviewer_state_change(state, *_):
    if state not in ("review", "browse"):
        close_reviewer_popup()


def _on_profile_will_close():
    close_reviewer_popup()


def init_reviewer_lookup():
    if getattr(mw, "_immersionkitconnect_reviewer_hooks_installed", False):
        return

    mw.addonManager.setWebExports(__name__, r"ui/reviewer/.*")
    gui_hooks.webview_will_set_content.append(
        _reviewer_webview_will_set_content
    )
    gui_hooks.webview_did_receive_js_message.append(_handle_js_message)
    gui_hooks.webview_will_show_context_menu.append(
        _reviewer_webview_will_show_context_menu
    )
    gui_hooks.state_did_change.append(_on_reviewer_state_change)
    gui_hooks.profile_will_close.append(_on_profile_will_close)
    mw._immersionkitconnect_reviewer_hooks_installed = True
    apply_front_headword_shortcut()
