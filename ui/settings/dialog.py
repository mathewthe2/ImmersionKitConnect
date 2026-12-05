from aqt import mw
from aqt.qt import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QTabWidget,
    QPushButton,
    QWidget,
    QLabel,
)

from .dictionaries import DictionariesTab


class ImmersionKitSettings(QDialog):

    def __init__(self, parent=None, dictionary_service=None):
        super().__init__(parent or mw)

        self.setWindowTitle("ImmersionKit Connect Settings")
        self.setMinimumSize(700, 500)

        layout = QVBoxLayout(self)

        self.tabs = QTabWidget()

        # General
        general_tab = QWidget()
        general_layout = QVBoxLayout(general_tab)
        general_layout.addWidget(QLabel("General settings"))

        self.tabs.addTab(general_tab, "General")

        # Dictionaries
        self.dictionaries_tab = DictionariesTab(
            dictionary_service,
            self,
        )

        self.tabs.addTab(
            self.dictionaries_tab,
            "Dictionaries",
        )

        layout.addWidget(self.tabs)

        buttons = QHBoxLayout()
        buttons.addStretch()

        close_button = QPushButton("Close")
        close_button.clicked.connect(self.accept)

        buttons.addWidget(close_button)
        layout.addLayout(buttons)