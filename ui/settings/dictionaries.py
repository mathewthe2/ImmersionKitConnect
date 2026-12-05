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
    QMessageBox,
    Qt,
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
        self.table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.table.setSelectionMode(
            QTableWidget.SelectionMode.SingleSelection
        )
        layout.addWidget(self.table)

        buttons = QHBoxLayout()

        self.import_button = QPushButton("Import ZIP")
        self.remove_button = QPushButton("Remove")
        self.remove_button.setEnabled(False)
        refresh_button = QPushButton("Refresh")

        buttons.addWidget(self.import_button)
        buttons.addWidget(self.remove_button)
        buttons.addWidget(refresh_button)
        layout.addLayout(buttons)

        self.import_button.clicked.connect(self.import_dictionary)
        self.remove_button.clicked.connect(self.remove_dictionary)
        refresh_button.clicked.connect(self.refresh)
        self.table.itemSelectionChanged.connect(
            self._update_remove_button
        )

        self.refresh()

    def refresh(self):
        dictionaries = self.service.get_installed()
        self.table.setRowCount(len(dictionaries))

        for row, (source_id, title, path, enabled) in enumerate(dictionaries):
            title_item = QTableWidgetItem(str(title))
            title_item.setData(Qt.ItemDataRole.UserRole, int(source_id))
            self.table.setItem(row, 0, title_item)
            self.table.setItem(row, 1, QTableWidgetItem(str(path)))
            self.table.setItem(
                row,
                2,
                QTableWidgetItem("Enabled" if enabled else "Disabled"),
            )
        self._update_remove_button()

    def _update_remove_button(self):
        self.remove_button.setEnabled(
            self.table.currentRow() >= 0
            and self.table.rowCount() > 0
        )

    def remove_dictionary(self):
        row = self.table.currentRow()
        if row < 0:
            return

        title_item = self.table.item(row, 0)
        source_id = title_item.data(Qt.ItemDataRole.UserRole)
        title = title_item.text()

        answer = QMessageBox.question(
            self,
            "Remove Dictionary",
            "Remove '{}' and all of its indexed entries from this profile?\n\n"
            "The original ZIP file will not be deleted.".format(title),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        profile_folder = mw.pm.profileFolder()
        self.import_button.setEnabled(False)
        self.remove_button.setEnabled(False)

        def remove_in_background(_collection):
            db, service = create_dictionary_runtime(profile_folder)
            try:
                return service.remove_dictionary(source_id)
            finally:
                db.close()

        def remove_finished(removed):
            self.import_button.setEnabled(True)
            self.refresh()
            if removed:
                tooltip("Removed dictionary: {}".format(title))
            else:
                tooltip("Dictionary was already removed.")

        def remove_failed(error):
            self.import_button.setEnabled(True)
            self._update_remove_button()
            from aqt.utils import showWarning
            showWarning("Dictionary removal failed:\n\n{}".format(error))

        (
            QueryOp(
                parent=self,
                op=remove_in_background,
                success=remove_finished,
            )
            .without_collection()
            .with_progress("Removing dictionary...")
            .failure(remove_failed)
            .run_in_background()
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
        self.remove_button.setEnabled(False)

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
                "Imported {}: {:,} entries".format(
                    result["title"], result["count"]
                )
            )

        def import_failed(error):
            self.import_button.setEnabled(True)
            self._update_remove_button()
            from aqt.utils import showWarning
            showWarning("Dictionary import failed:\n\n{}".format(error))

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
