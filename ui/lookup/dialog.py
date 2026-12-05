import html

from aqt import mw
from aqt.qt import QDialog, QLabel, QLineEdit, QPushButton, QVBoxLayout
from aqt.webview import AnkiWebView

from ...dictionaries.rendering import render_lookup_results
from ...dictionaries.runtime import get_dictionary_service


class DictionaryLookupDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent or mw)

        self.setWindowTitle("ImmersionKit Dictionary Lookup")
        self.resize(760, 650)

        layout = QVBoxLayout(self)

        self.search_input = QLineEdit(self)
        self.search_input.setPlaceholderText("Enter a Japanese word...")
        self.search_input.returnPressed.connect(self.lookup)

        self.search_button = QPushButton("Search", self)
        self.search_button.clicked.connect(self.lookup)

        self.status_label = QLabel("Search your installed dictionaries.", self)

        self.webview = AnkiWebView(self, title="ImmersionKit Dictionary")
        self.webview.requiresCol = False

        layout.addWidget(self.search_input)
        layout.addWidget(self.search_button)
        layout.addWidget(self.status_label)
        layout.addWidget(self.webview, 1)

        self.webview.setHtml(self._document(
            "<p>Enter a word above to look it up.</p>"
        ))

    def _document(self, body):
        return (
            "<!doctype html><html lang='ja'><head>"
            "<meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width, initial-scale=1'>"
            "<style>"
            "body{font-family:sans-serif;line-height:1.6;padding:12px;"
            "color:var(--text);background:var(--canvas);}"
            "</style></head><body>"
            + body
            + "</body></html>"
        )

    def lookup(self):
        word = self.search_input.text().strip()

        if not word:
            self.status_label.setText("Enter a word to search.")
            return

        self.search_button.setEnabled(False)
        self.status_label.setText("Searching...")

        try:
            service = get_dictionary_service()
            results = service.lookup(word)
            rendered = render_lookup_results(results)

            if results:
                self.status_label.setText(
                    f"{len(results)} matching definition(s) for {word}"
                )
                body = rendered
            else:
                self.status_label.setText(f"No results found for {word}")
                body = (
                    "<p>No matching entries found for <strong>"
                    + html.escape(word)
                    + "</strong>.</p>"
                )

            self.webview.setHtml(self._document(body))

        except Exception as exc:
            self.status_label.setText("Lookup failed.")
            self.webview.setHtml(self._document(
                "<pre>" + html.escape(str(exc)) + "</pre>"
            ))

        finally:
            self.search_button.setEnabled(True)

    def closeEvent(self, event):
        if getattr(mw, "_immersionkitconnect_lookup_dialog", None) is self:
            mw._immersionkitconnect_lookup_dialog = None
        super().closeEvent(event)
