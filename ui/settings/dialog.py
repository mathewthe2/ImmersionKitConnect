from aqt import mw
from aqt.qt import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QTabWidget,
    QPushButton,
    QWidget,
    QLabel,
    QCheckBox,
)

from .dictionaries import DictionariesTab
from .preferences import get_show_dictionary_names, set_show_dictionary_names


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

        # Appearances
        appearance_tab = QWidget()
        appearance_layout = QVBoxLayout(appearance_tab)
        appearance_layout.addWidget(QLabel("Display preferences"))

        self.show_dictionary_names = QCheckBox(
            "Show dictionary names in lookup results",
            appearance_tab,
        )
        self.show_dictionary_names.setChecked(get_show_dictionary_names())
        self.show_dictionary_names.setToolTip(
            "When enabled, show the source dictionary name above entries "
            "and pitch accent graphs."
        )
        self.show_dictionary_names.toggled.connect(set_show_dictionary_names)
        appearance_layout.addWidget(self.show_dictionary_names)
        appearance_layout.addStretch()
        self.tabs.addTab(appearance_tab, "Appearances")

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