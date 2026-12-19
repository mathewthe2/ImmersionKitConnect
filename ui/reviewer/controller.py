from urllib.parse import unquote
import json
import re
from datetime import datetime
from pathlib import Path
from html.parser import HTMLParser

from aqt import gui_hooks, mw
from aqt.browser.previewer import Previewer
from aqt.qt import QCursor, QKeySequence, QPoint, QShortcut, QTimer, Qt
from aqt.reviewer import Reviewer

from ..settings.preferences import get_debugging_enabled, get_front_headword_shortcut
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


def _debug_shortcut(event, **details):
    """Append reviewer shortcut diagnostics when debugging is enabled."""
    if not get_debugging_enabled():
        return
    try:
        profile_folder = Path(mw.pm.profileFolder())
        log_path = profile_folder / "immersionkitconnect" / "reviewer-shortcut.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        if log_path.exists() and log_path.stat().st_size > 512 * 1024:
            log_path.write_text(
                "Log rotated at {}\n".format(datetime.now().isoformat()),
                encoding="utf-8",
            )
        record = {
            "time": datetime.now().isoformat(timespec="milliseconds"),
            "event": event,
            **details,
        }
        with log_path.open("a", encoding="utf-8") as log_file:
            log_file.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
    except Exception:
        # Diagnostics must never interfere with the lookup itself.
        pass


def apply_front_headword_shortcut():
    """Install or update the application-wide reviewer headword shortcut."""
    shortcut = getattr(mw, "_immersionkitconnect_front_headword_shortcut", None)
    shortcut_value = get_front_headword_shortcut()
    sequence = QKeySequence(shortcut_value)
    _debug_shortcut("shortcut_configured", shortcut=shortcut_value)
    if shortcut is None:
        shortcut = QShortcut(sequence, mw)
        shortcut.setContext(Qt.ShortcutContext.ApplicationShortcut)
        shortcut.activated.connect(lookup_front_headword)
        mw._immersionkitconnect_front_headword_shortcut = shortcut
    else:
        shortcut.setKey(sequence)


class _FieldTextParser(HTMLParser):
    """Extract readable text from a raw Anki note field value."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def _front_headword_from_current_card():
    """Get the first non-empty note field referenced by the active card's front template."""
    reviewer = getattr(mw, "reviewer", None)
    card = getattr(reviewer, "card", None) if reviewer is not None else None
    if card is None:
        _debug_shortcut("no_current_card")
        return ""

    try:
        note = card.note()
        field_names = set(note.keys())

        # card.template() is not consistently populated with qfmt across Anki
        # versions. The collection model is the canonical source for templates.
        question_format = ""
        template_source = "card.template"
        try:
            template = card.template() or {}
            question_format = str(template.get("qfmt", "") or "")
        except Exception as exc:
            _debug_shortcut("card_template_read_error", error=repr(exc))

        if not question_format:
            model = mw.col.models.get(card.mid)
            templates = (model or {}).get("tmpls", [])
            card_ord = int(getattr(card, "ord", 0))
            if 0 <= card_ord < len(templates):
                question_format = str(templates[card_ord].get("qfmt", "") or "")
                template_source = "collection_model"

        referenced_fields = []
        for match in re.finditer(r"{{\s*([^{}]+?)\s*}}", question_format):
            expression = match.group(1).strip()
            if expression.startswith(("#", "^", "/")):
                expression = expression[1:].strip()
            field_name = expression.split(":")[-1].strip()
            if field_name in field_names and field_name not in referenced_fields:
                referenced_fields.append(field_name)

        _debug_shortcut(
            "front_template_parsed",
            source=template_source,
            template_length=len(question_format),
            template_preview=question_format[:500],
            fields=referenced_fields,
            available_fields=sorted(field_names),
        )
        for field_name in referenced_fields:
            parser = _FieldTextParser()
            parser.feed(str(note[field_name] or ""))
            value = " ".join(parser.parts).strip()
            match = re.search(r"\S+", value)
            if match:
                word = match.group(0)[:80]
                _debug_shortcut("headword_extracted", field=field_name, word=word)
                return word

        _debug_shortcut("no_headword_in_front_fields")
    except Exception as exc:
        _debug_shortcut("field_extraction_error", error=repr(exc))
    return ""



def _show_headword_popup_at_card(word, webview):
    """Anchor the popup to the rendered headword, independent of the mouse."""
    state = {"finished": False}

    def show_at(position, source):
        if state["finished"]:
            return
        state["finished"] = True
        try:
            popup = get_reviewer_popup(parent=webview.window())
            popup.lookup(word, position)
            _debug_shortcut(
                "popup_lookup_called",
                word=word,
                position=position,
                source=source,
                visible=popup.isVisible(),
            )
        except Exception as exc:
            _debug_shortcut(
                "popup_open_error",
                word=word,
                source=source,
                error=repr(exc),
            )

    script = """
        (() => {
            const word = %s;
            const card = document.querySelector("#qa");
            if (!card) return null;
            const walker = document.createTreeWalker(card, NodeFilter.SHOW_TEXT);
            let node;
            while ((node = walker.nextNode())) {
                const parent = node.parentElement;
                if (!parent || parent.closest("style, script, noscript, template, [hidden], [aria-hidden='true']")) {
                    continue;
                }
                const value = node.nodeValue || "";
                const index = value.indexOf(word);
                if (index < 0) continue;
                const range = document.createRange();
                range.setStart(node, index);
                range.setEnd(node, index + word.length);
                const rect = range.getBoundingClientRect();
                if (rect && (rect.width || rect.height)) {
                    return {left: rect.left, bottom: rect.bottom, found: true};
                }
            }
            const rect = card.getBoundingClientRect();
            return {
                left: rect.left + Math.min(rect.width / 2, 160),
                bottom: rect.top + Math.min(rect.height, 40),
                found: false
            };
        })();
    """ % json.dumps(word, ensure_ascii=False)

    def on_position(result):
        try:
            if not isinstance(result, dict):
                _debug_shortcut("headword_position_unavailable", result=repr(result))
                return
            x = int(result.get("left", 0))
            y = int(result.get("bottom", 0))
            global_point = webview.mapToGlobal(QPoint(x, y))
            _debug_shortcut(
                "headword_position_resolved",
                found=bool(result.get("found")),
                x=x,
                y=y,
            )
            show_at((global_point.x(), global_point.y()), "rendered_headword" if result.get("found") else "card_fallback")
        except Exception as exc:
            _debug_shortcut("headword_position_error", error=repr(exc))

    try:
        webview.page().runJavaScript(script, on_position)
        # If the WebView callback never arrives, still show the lookup at a
        # deterministic card position instead of silently doing nothing.
        def fallback():
            if state["finished"]:
                return
            try:
                center = webview.rect().center()
                point = webview.mapToGlobal(center)
                show_at((point.x(), point.y()), "qt_card_center_fallback")
            except Exception as exc:
                _debug_shortcut("popup_fallback_error", error=repr(exc))
        QTimer.singleShot(500, fallback)
    except Exception as exc:
        _debug_shortcut("javascript_position_error", error=repr(exc))
        center = webview.rect().center()
        point = webview.mapToGlobal(center)
        show_at((point.x(), point.y()), "qt_card_center_fallback")


def lookup_front_headword():
    """Look up the first front-field token and anchor it to the card."""
    _debug_shortcut("shortcut_activated", state=getattr(mw, "state", None))
    if getattr(mw, "state", None) != "review":
        _debug_shortcut("ignored_outside_review")
        return

    word = _front_headword_from_current_card()
    if not word:
        _debug_shortcut("lookup_aborted_empty_headword")
        return

    reviewer = getattr(mw, "reviewer", None)
    webview = getattr(reviewer, "web", None)
    if webview is None:
        _debug_shortcut("lookup_aborted_no_reviewer_webview", word=word)
        return

    _debug_shortcut("lookup_start", word=word)
    _show_headword_popup_at_card(word, webview)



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
