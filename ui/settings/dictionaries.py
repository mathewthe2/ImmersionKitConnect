from aqt import mw
from aqt.operations import QueryOp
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
from aqt.utils import tooltip

from ...dictionaries.runtime import create_dictionary_runtime


class DictionariesTab(QWidget):
    def __init__(self, service, parent=None):
        super().__init__(parent)

        self.service = service

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Installed Dictionaries"))

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels([
            "Dictionary",
            "Archive path",
            "Status",
        ])
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table)

        buttons = QHBoxLayout()

        self.import_button = QPushButton("Import ZIP")
        refresh_button = QPushButton("Refresh")

        buttons.addWidget(self.import_button)
        buttons.addWidget(refresh_button)
        layout.addLayout(buttons)

        self.import_button.clicked.connect(self.import_dictionary)
        refresh_button.clicked.connect(self.refresh)

        self.refresh()

    def refresh(self):
        dictionaries = self.service.get_installed()
        self.table.setRowCount(len(dictionaries))

        for row, (source_id, title, path, enabled) in enumerate(dictionaries):
            self.table.setItem(row, 0, QTableWidgetItem(str(title)))
            self.table.setItem(row, 1, QTableWidgetItem(str(path)))
            self.table.setItem(
                row,
                2,
                QTableWidgetItem("Enabled" if enabled else "Disabled"),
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

        profile_folder = mw.pm.profileFolder()
        self.import_button.setEnabled(False)

        def import_in_background(_collection):
            db, service = create_dictionary_runtime(profile_folder)
            try:
                return service.import_zip(path)
            finally:
                db.close()

        def import_finished(result):
            self.import_button.setEnabled(True)
            self.refresh()
            tooltip(
                f"Imported {result['title']}: "
                f"{result['count']:,} definitions"
            )

        def import_failed(error):
            self.import_button.setEnabled(True)
            from aqt.utils import showWarning
            showWarning(f"Dictionary import failed:\n\n{error}")

        (
            QueryOp(
                parent=self,
                op=import_in_background,
                success=import_finished,
            )
            .without_collection()
            .with_progress("Importing dictionary...")
            .failure(import_failed)
            .run_in_background()
        )
