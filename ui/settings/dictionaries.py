from aqt import mw
from aqt.operations import QueryOp
from aqt.qt import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QFileDialog, QMessageBox, Qt,
)
from aqt.utils import tooltip

from ...dictionaries.runtime import create_dictionary_runtime
from .preferences import (
    move_dictionary, set_dictionary_enabled, sync_dictionary_preferences,
)


class DictionariesTab(QWidget):
    def __init__(self, service, parent=None):
        super().__init__(parent)
        self.service = service
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(
            "Enabled dictionaries are searched together. Earlier dictionaries "
            "have higher priority in lookup results."
        ))
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Dictionary", "Archive path", "Enabled"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        layout.addWidget(self.table)

        buttons = QHBoxLayout()
        self.import_button = QPushButton("Import ZIP")
        self.remove_button = QPushButton("Remove")
        self.up_button = QPushButton("Move Up")
        self.down_button = QPushButton("Move Down")
        refresh_button = QPushButton("Refresh")
        for button in (self.import_button, self.remove_button, self.up_button,
                       self.down_button, refresh_button):
            buttons.addWidget(button)
        layout.addLayout(buttons)
        self.import_button.clicked.connect(self.import_dictionary)
        self.remove_button.clicked.connect(self.remove_dictionary)
        self.up_button.clicked.connect(lambda: self._move_selected(-1))
        self.down_button.clicked.connect(lambda: self._move_selected(1))
        refresh_button.clicked.connect(self.refresh)
        self.table.itemSelectionChanged.connect(self._update_buttons)
        self.table.itemChanged.connect(self._on_item_changed)
        self.refresh()

    def refresh(self):
        sync_dictionary_preferences(self.service)
        rows = self.service.get_installed()
        self.table.blockSignals(True)
        self.table.setRowCount(len(rows))
        for row, (source_id, title, path, enabled) in enumerate(rows):
            title_item = QTableWidgetItem(str(title))
            title_item.setData(Qt.ItemDataRole.UserRole, int(source_id))
            title_item.setData(Qt.ItemDataRole.UserRole + 1, str(path))
            title_item.setFlags(title_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 0, title_item)
            path_item = QTableWidgetItem(str(path))
            path_item.setFlags(path_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 1, path_item)
            enabled_item = QTableWidgetItem()
            enabled_item.setFlags(
                (enabled_item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                & ~Qt.ItemFlag.ItemIsEditable
            )
            enabled_item.setCheckState(
                Qt.CheckState.Checked if enabled else Qt.CheckState.Unchecked
            )
            self.table.setItem(row, 2, enabled_item)
        self.table.blockSignals(False)
        self._update_buttons()

    def _selected_path(self):
        row = self.table.currentRow()
        if row < 0:
            return None
        return self.table.item(row, 0).data(Qt.ItemDataRole.UserRole + 1)

    def _on_item_changed(self, item):
        if item.column() != 2:
            return
        path = self.table.item(item.row(), 0).data(Qt.ItemDataRole.UserRole + 1)
        set_dictionary_enabled(
            self.service, path, item.checkState() == Qt.CheckState.Checked
        )
        self.refresh()

    def _move_selected(self, offset):
        path = self._selected_path()
        if path is None:
            return
        move_dictionary(self.service, path, offset)
        self.refresh()
        for row in range(self.table.rowCount()):
            if self.table.item(row, 0).data(Qt.ItemDataRole.UserRole + 1) == path:
                self.table.selectRow(row)
                break

    def _update_buttons(self):
        row = self.table.currentRow()
        selected = row >= 0
        self.remove_button.setEnabled(selected)
        self.up_button.setEnabled(selected and row > 0)
        self.down_button.setEnabled(selected and row < self.table.rowCount() - 1)

    def remove_dictionary(self):
        row = self.table.currentRow()
        if row < 0:
            return
        item = self.table.item(row, 0)
        source_id, title = item.data(Qt.ItemDataRole.UserRole), item.text()
        answer = QMessageBox.question(
            self, "Remove Dictionary",
            "Remove '{}' and all indexed entries from this Anki profile?\n\n"
            "The original ZIP file will not be deleted.".format(title),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        profile_folder = mw.pm.profileFolder()
        self.import_button.setEnabled(False)
        self.remove_button.setEnabled(False)

        def remove_op(_collection):
            db, service = create_dictionary_runtime(profile_folder)
            try:
                return service.remove_dictionary(source_id)
            finally:
                db.close()

        def finished(removed):
            self.import_button.setEnabled(True)
            self.refresh()
            tooltip("Removed dictionary: {}".format(title) if removed
                    else "Dictionary was already removed.")

        def failed(error):
            self.import_button.setEnabled(True)
            self._update_buttons()
            from aqt.utils import showWarning
            showWarning("Dictionary removal failed:\n\n{}".format(error))

        (QueryOp(parent=self, op=remove_op, success=finished)
         .without_collection().with_progress("Removing dictionary...")
         .failure(failed).run_in_background())

    def import_dictionary(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Import Dictionary", "", "ZIP Files (*.zip)"
        )
        if not path:
            return
        profile_folder = mw.pm.profileFolder()
        self.import_button.setEnabled(False)
        self.remove_button.setEnabled(False)

        def import_op(_collection):
            db, service = create_dictionary_runtime(profile_folder)
            try:
                return service.import_zip(path)
            finally:
                db.close()

        def finished(result):
            self.import_button.setEnabled(True)
            self.refresh()
            tooltip("Imported {}: {:,} entries".format(
                result["title"], result["count"]
            ))

        def failed(error):
            self.import_button.setEnabled(True)
            self._update_buttons()
            from aqt.utils import showWarning
            showWarning("Dictionary import failed:\n\n{}".format(error))

        (QueryOp(parent=self, op=import_op, success=finished)
         .without_collection().with_progress("Importing dictionary...")
         .failure(failed).run_in_background())
