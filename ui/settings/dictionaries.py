from aqt import mw
from aqt.qt import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QFileDialog,
)


class DictionariesTab(QWidget):

    def __init__(self, service, parent=None):
        super().__init__(parent)

        self.service = service

        layout = QVBoxLayout(self)

        # Header
        layout.addWidget(QLabel("Installed Dictionaries"))

        # Installed dictionaries
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels([
            "Dictionary",
            "Language",
            "Status",
        ])

        layout.addWidget(self.table)

        # Actions
        buttons = QHBoxLayout()

        import_button = QPushButton("Import ZIP")
        manage_button = QPushButton("Manage Dictionaries")
        refresh_button = QPushButton("Refresh")

        buttons.addWidget(import_button)
        buttons.addWidget(manage_button)
        buttons.addWidget(refresh_button)

        layout.addLayout(buttons)

        import_button.clicked.connect(self.import_dictionary)
        refresh_button.clicked.connect(self.refresh)

        self.refresh()

    def refresh(self):
        dictionaries = self.service.get_installed()

        self.table.setRowCount(len(dictionaries))

        for row, dictionary in enumerate(dictionaries):
            self.table.setItem(
                row, 0, QTableWidgetItem(dictionary.title)
            )
            self.table.setItem(
                row, 1, QTableWidgetItem(getattr(dictionary, "language", ""))
            )
            self.table.setItem(
                row, 2, QTableWidgetItem(
                    "Enabled" if dictionary.enabled else "Disabled"
                )
            )

    def import_dictionary(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Import Dictionary",
            "",
            "ZIP Files (*.zip)",
        )

        if not path:
            return

        self.service.import_dictionary(path)
        self.refresh()