import html

from aqt import mw
from aqt.qt import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPoint,
    QPushButton,
    QVBoxLayout,
    Qt,
)
from aqt.theme import theme_manager
from aqt.webview import AnkiWebView

from ...dictionaries.rendering import render_lookup_results
from ...dictionaries.runtime import get_dictionary_service


class ReviewerDictionaryPopup(QDialog):
    """Small, non-modal dictionary popup anchored to a reviewer selection."""

    def __init__(self, parent=None):
        # Qt.Popup automatically dismisses the window when the user clicks
        # outside it, including when they click elsewhere in Anki.
        flags = Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint
        super().__init__(parent or mw, flags)

        self.setObjectName("immersionkitconnect-reviewer-popup")
        self.setWindowTitle("ImmersionKit Dictionary")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)
        self.setMinimumSize(340, 150)
        self.resize(420, 320)

        self._current_word = ""

        root = QVBoxLayout(self)
        root.setContentsMargins(1, 1, 1, 1)
        root.setSpacing(0)

        self.setStyleSheet(
            "#immersionkitconnect-reviewer-popup {"
            "background: palette(base);"
            "border: 1px solid palette(mid);"
            "}"
            "QLabel#ik-popup-title { font-weight: 600; padding: 7px 10px; }"
            "QPushButton { border: none; padding: 5px 9px; }"
        )

        header = QFrame(self)
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(2, 2, 4, 2)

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

    def _document(self, body):
        if theme_manager.night_mode:
            background = "#2b2b2b"
            foreground = "#eeeeee"
            muted = "#b8b8b8"
            border = "#555555"
            link = "#8ab4f8"
            color_scheme = "dark"
        else:
            background = "#ffffff"
            foreground = "#222222"
            muted = "#666666"
            border = "#dddddd"
            link = "#145dbf"
            color_scheme = "light"

        # The renderer currently includes some fixed light-theme colors.
        # These overrides come after its markup so they also win over those
        # declarations in dark mode.
        theme_css = (
            "<style>"
            "html,body{"
            f"color-scheme:{color_scheme};"
            f"color:{foreground};"
            f"background:{background};"
            "}"
            "body{font-family:sans-serif;line-height:1.5;"
            "padding:8px 12px;margin:0;}"
            ".ik-dictionary,.ik-dictionary *{"
            f"color:{foreground} !important;"
            "}"
            ".ik-reading,.ik-source{"
            f"color:{muted} !important;"
            "}"
            ".ik-entry{"
            f"border-color:{border} !important;"
            "}"
            ".ik-definition + .ik-definition{"
            f"border-color:{border} !important;"
            "}"
            ".ik-dictionary a{"
            f"color:{link} !important;"
            "}"
            "</style>"
        )

        return (
            "<!doctype html><html lang='ja'><head>"
            "<meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width, initial-scale=1'>"
            "</head><body>"
            + body
            + theme_css
            + "</body></html>"
        )

    def lookup(self, word, global_position):
        word = str(word or "").strip()
        if not word:
            return

        self._current_word = word
        self.title_label.setText(word)

        try:
            results = get_dictionary_service().lookup(word)
            body = render_lookup_results(results) if results else (
                "<p>No dictionary entries found for <strong>"
                + html.escape(word)
                + "</strong>.</p>"
            )
            self.webview.setHtml(self._document(body))
        except Exception as exc:
            self.webview.setHtml(self._document(
                "<p>Dictionary lookup failed:</p><pre>"
                + html.escape(str(exc))
                + "</pre>"
            ))

        self.adjustSize()
        self.resize(420, 320)
        self._move_into_screen(global_position)
        self.show()
        self.raise_()

    def _move_into_screen(self, global_position):
        point = QPoint(int(global_position[0]), int(global_position[1]))
        screen = mw.screen() if mw else None
        if screen is None:
            self.move(point)
            return

        available = screen.availableGeometry()
        x = max(
            available.left() + 8,
            min(point.x(), available.right() - self.width() - 8),
        )
        y = max(
            available.top() + 8,
            min(point.y() + 14, available.bottom() - self.height() - 8),
        )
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
