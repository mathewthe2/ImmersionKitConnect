import os
from urllib.parse import unquote

from aqt import gui_hooks, mw
from aqt.qt import QEvent, QTimer
from aqt.reviewer import Reviewer

from .popup import close_reviewer_popup, get_reviewer_popup


ADDON_DIR = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
REVIEWER_JS_PATH = os.path.join(
    ADDON_DIR,
    "ui",
    "reviewer",
    "reviewer.js",
)


def _load_reviewer_javascript():
    with open(REVIEWER_JS_PATH, "r", encoding="utf-8") as file:
        return file.read()


_REVIEWER_JAVASCRIPT = None


def _card_will_show(text, card, kind):
    if kind not in ("reviewQuestion", "reviewAnswer"):
        return text

    global _REVIEWER_JAVASCRIPT
    if _REVIEWER_JAVASCRIPT is None:
        _REVIEWER_JAVASCRIPT = _load_reviewer_javascript()

    # Inject into both question and answer because card content is replaced.
    return text + "<script>" + _REVIEWER_JAVASCRIPT + "</script>"


def _handle_js_message(handled, message, context):
    prefix = "immersionkitconnect:lookup:"
    if not isinstance(message, str) or not message.startswith(prefix):
        return handled

    if not isinstance(context, Reviewer):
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

    # JavaScript selection coordinates are relative to the reviewer webview.
    # Map them to desktop coordinates and open the floating popup.
    webview = context.web
    global_position = webview.mapToGlobal(
        __import__("aqt.qt", fromlist=["QPoint"]).QPoint(x, y)
    )

    def show_popup():
        popup = get_reviewer_popup()
        popup.lookup(word, (global_position.x(), global_position.y()))

    QTimer.singleShot(0, show_popup)
    return (True, None)


def _on_reviewer_state_change(state, *_):
    if state != "review":
        close_reviewer_popup()


def _on_profile_will_close():
    close_reviewer_popup()


def init_reviewer_lookup():
    # Avoid duplicate registration if Anki reloads an add-on module.
    if getattr(mw, "_immersionkitconnect_reviewer_hooks_installed", False):
        return

    gui_hooks.card_will_show.append(_card_will_show)
    gui_hooks.webview_did_receive_js_message.append(_handle_js_message)
    gui_hooks.state_did_change.append(_on_reviewer_state_change)
    gui_hooks.profile_will_close.append(_on_profile_will_close)

    mw._immersionkitconnect_reviewer_hooks_installed = True
