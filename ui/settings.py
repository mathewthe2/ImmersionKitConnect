from aqt import mw
from aqt.qt import (
    QDialog,
    QTabWidget,
    QWidget,
    QVBoxLayout,
    QLabel,
)


class ImmersionKitSettings(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.setWindowTitle("ImmersionKit Connect Settings")
        self.setMinimumSize(600, 400)

        layout = QVBoxLayout(self)

        tabs = QTabWidget()

        # General tab
        general_tab = QWidget()
        general_layout = QVBoxLayout(general_tab)
        general_layout.addWidget(QLabel("General settings"))
        general_layout.addStretch()

        # Dictionaries tab
        dictionaries_tab = QWidget()
        dictionaries_layout = QVBoxLayout(dictionaries_tab)
        dictionaries_layout.addWidget(QLabel("Dictionary settings"))
        dictionaries_layout.addStretch()

        tabs.addTab(general_tab, "General")
        tabs.addTab(dictionaries_tab, "Dictionaries")

        layout.addWidget(tabs)


def open_settings():
    dialog = ImmersionKitSettings(mw)
    dialog.exec()