from pathlib import Path

from aqt import mw
from aqt.qt import (
    QDialog,
    QHBoxLayout,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)


def _log_path():
    return (
        Path(mw.pm.profileFolder())
        / "immersionkitconnect"
        / "reviewer-shortcut.log"
    )


class DebuggingWindow(QDialog):
    """Read-only viewer for reviewer shortcut diagnostic logs."""

    def __init__(self, parent=None):
        super().__init__(parent or mw)
        self.setWindowTitle("ImmersionKit Connect - Debugging")
        self.resize(850, 550)

        layout = QVBoxLayout(self)
        self.log_view = QPlainTextEdit(self)
        self.log_view.setReadOnly(True)
        self.log_view.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        layout.addWidget(self.log_view)

        buttons = QHBoxLayout()
        buttons.addStretch()
        refresh_button = QPushButton("Refresh", self)
        refresh_button.clicked.connect(self.refresh)
        buttons.addWidget(refresh_button)
        close_button = QPushButton("Close", self)
        close_button.clicked.connect(self.close)
        buttons.addWidget(close_button)
        layout.addLayout(buttons)

        self.refresh()

    def refresh(self):
        path = _log_path()
        try:
            if path.exists():
                self.log_view.setPlainText(
                    path.read_text(encoding="utf-8", errors="replace")
                )
                cursor = self.log_view.textCursor()
                cursor.movePosition(cursor.MoveOperation.End)
                self.log_view.setTextCursor(cursor)
            else:
                self.log_view.setPlainText(
                    "No debugging log exists yet. Trigger the reviewer "
                    "headword shortcut while debugging is enabled."
                )
        except OSError as error:
            self.log_view.setPlainText(
                "Could not read the debugging log:\\n{}".format(error)
            )


def open_debugging():
    window = getattr(mw, "_immersionkitconnect_debugging_window", None)
    if window is None:
        window = DebuggingWindow(mw)
        mw._immersionkitconnect_debugging_window = window
    window.refresh()
    window.show()
    window.raise_()
    window.activateWindow()
