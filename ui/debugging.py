from pathlib import Path

from aqt import mw
from aqt.qt import (
    QDialog,
    QHBoxLayout,
    QKeySequence,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QTextCharFormat,
    QTextCursor,
    QTextEdit,
    QPushButton,
    QShortcut,
    QVBoxLayout,
)


def _log_path():
    return (
        Path(mw.pm.profileFolder())
        / "immersionkitconnect"
        / "reviewer-shortcut.log"
    )


class DebuggingWindow(QDialog):
    """Searchable viewer for reviewer shortcut diagnostic logs."""

    def __init__(self, parent=None):
        super().__init__(parent or mw)
        self.setWindowTitle("ImmersionKit Connect - Debugging")
        self.resize(850, 550)
        self._all_log_text = ""

        layout = QVBoxLayout(self)
        self.search_edit = QLineEdit(self)
        self.search_edit.setPlaceholderText("Filter logs… (Ctrl+F)")
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.textChanged.connect(self._apply_filter)
        layout.addWidget(self.search_edit)

        self.log_view = QPlainTextEdit(self)
        self.log_view.setReadOnly(True)
        self.log_view.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        layout.addWidget(self.log_view)

        buttons = QHBoxLayout()
        clear_button = QPushButton("Clear logs", self)
        clear_button.clicked.connect(self.clear_logs)
        buttons.addWidget(clear_button)
        copy_button = QPushButton("Copy to clipboard", self)
        copy_button.clicked.connect(self.copy_to_clipboard)
        buttons.addWidget(copy_button)
        buttons.addStretch()
        refresh_button = QPushButton("Refresh", self)
        refresh_button.clicked.connect(self.refresh)
        buttons.addWidget(refresh_button)
        close_button = QPushButton("Close", self)
        close_button.clicked.connect(self.close)
        buttons.addWidget(close_button)
        layout.addLayout(buttons)

        self.find_shortcut = QShortcut(QKeySequence(QKeySequence.StandardKey.Find), self)
        self.find_shortcut.activated.connect(self._focus_search)

        self.refresh()

    def _focus_search(self):
        self.search_edit.setFocus()
        self.search_edit.selectAll()

    def _apply_filter(self, query):
        if not query:
            self.log_view.setPlainText(self._all_log_text)
        else:
            normalized_query = query.casefold()
            filtered = [
                line for line in self._all_log_text.splitlines()
                if normalized_query in line.casefold()
            ]
            self.log_view.setPlainText("\n".join(filtered))
        self._highlight_matches(query)

    def _highlight_matches(self, query):
        """Highlight every case-insensitive occurrence in the visible log text."""
        if not query:
            self.log_view.setExtraSelections([])
            return

        highlight_format = QTextCharFormat()
        palette = self.log_view.palette()
        highlight_format.setBackground(palette.color(palette.ColorRole.Highlight))
        highlight_format.setForeground(
            palette.color(palette.ColorRole.HighlightedText)
        )

        selections = []
        cursor = QTextCursor(self.log_view.document())
        while True:
            match = self.log_view.document().find(query, cursor)
            if match.isNull():
                break
            selection = QTextEdit.ExtraSelection()
            selection.cursor = match
            selection.format = highlight_format
            selections.append(selection)
            cursor = match
        self.log_view.setExtraSelections(selections)

    def refresh(self):
        path = _log_path()
        try:
            if path.exists():
                self._all_log_text = path.read_text(
                    encoding="utf-8", errors="replace"
                )
            else:
                self._all_log_text = (
                    "No debugging log exists yet. Trigger the reviewer "
                    "headword shortcut while debugging is enabled."
                )
            self._apply_filter(self.search_edit.text())
            if not self.search_edit.text():
                cursor = self.log_view.textCursor()
                cursor.movePosition(cursor.MoveOperation.End)
                self.log_view.setTextCursor(cursor)
        except OSError as error:
            self._all_log_text = (
                "Could not read the debugging log:\n{}".format(error)
            )
            self._apply_filter(self.search_edit.text())

    def clear_logs(self):
        answer = QMessageBox.question(
            self,
            "Clear debugging logs",
            "Permanently delete the reviewer shortcut log?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            path = _log_path()
            if path.exists():
                path.unlink()
            self._all_log_text = ""
            self._apply_filter(self.search_edit.text())
        except OSError as error:
            QMessageBox.warning(
                self, "Clear debugging logs",
                "Could not delete the log file:\n{}".format(error),
            )

    def copy_to_clipboard(self):
        mw.app.clipboard().setText(self.log_view.toPlainText())


def open_debugging():
    window = getattr(mw, "_immersionkitconnect_debugging_window", None)
    if window is None:
        window = DebuggingWindow(mw)
        mw._immersionkitconnect_debugging_window = window
    window.refresh()
    window.show()
    window.raise_()
    window.activateWindow()
