"""Search-engine list with compact entries and dedicated settings dialogs."""
from aqt.qt import (
    QCheckBox, QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QSpinBox, QVBoxLayout, QWidget, QSizePolicy, Qt,
)

from ...engines.registry import get_engine_registry
from .profiles import get_setting, set_setting


ENGINE_SETTINGS_KEY = "search_engine_settings"
ENGINE_ENABLED_KEY = "search_engine_enabled"


def get_engine_settings(engine):
    all_values = get_setting(ENGINE_SETTINGS_KEY, {})
    all_values = all_values if isinstance(all_values, dict) else {}
    values = all_values.get(engine.id, {})
    values = values if isinstance(values, dict) else {}
    result = engine.defaults()
    result.update(values)
    return result


def set_engine_setting(engine_id, key, value):
    all_values = get_setting(ENGINE_SETTINGS_KEY, {})
    all_values = all_values if isinstance(all_values, dict) else {}
    engine_values = dict(all_values.get(engine_id, {}))
    engine_values[key] = value
    all_values = dict(all_values)
    all_values[engine_id] = engine_values
    set_setting(ENGINE_SETTINGS_KEY, all_values)


def get_engine_enabled():
    stored = get_setting(ENGINE_ENABLED_KEY, {})
    return stored if isinstance(stored, dict) else {}


def is_engine_enabled(engine):
    return bool(get_engine_enabled().get(engine.id, engine.enabled_by_default))


def set_engine_enabled(engine, enabled):
    stored = dict(get_engine_enabled())
    stored[engine.id] = bool(enabled)
    set_setting(ENGINE_ENABLED_KEY, stored)


class EngineSettingsDialog(QDialog):
    """Dedicated modal settings dialog for one engine."""

    def __init__(self, engine, parent=None):
        super().__init__(parent)
        self.engine = engine
        self.setWindowTitle("{} Settings".format(engine.name))
        self.setMinimumWidth(440)
        root = QVBoxLayout(self)
        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        root.addLayout(form)

        values = get_engine_settings(engine)
        for setting in engine.settings:
            if setting.kind == "checkbox":
                widget = QCheckBox(self)
                widget.setChecked(bool(values.get(setting.key, setting.default)))
                widget.toggled.connect(
                    lambda value, e=engine, k=setting.key:
                        set_engine_setting(e.id, k, bool(value))
                )
            elif setting.kind == "number":
                widget = QSpinBox(self)
                widget.setRange(1, 1000)
                try:
                    widget.setValue(int(values.get(setting.key, setting.default)))
                except (TypeError, ValueError):
                    widget.setValue(max(1, int(setting.default or 1)))
                widget.valueChanged.connect(
                    lambda value, e=engine, k=setting.key:
                        set_engine_setting(e.id, k, int(value))
                )
            elif setting.kind == "select":
                widget = QComboBox(self)
                widget.addItems(setting.options)
                selected = str(values.get(setting.key, setting.default))
                index = widget.findText(selected)
                widget.setCurrentIndex(index if index >= 0 else 0)
                widget.currentTextChanged.connect(
                    lambda value, e=engine, k=setting.key:
                        set_engine_setting(e.id, k, value)
                )
            else:
                widget = QLineEdit(self)
                widget.setText(str(values.get(setting.key, setting.default) or ""))
                if setting.kind == "password":
                    widget.setEchoMode(QLineEdit.EchoMode.Password)
                widget.textChanged.connect(
                    lambda value, e=engine, k=setting.key:
                        set_engine_setting(e.id, k, value)
                )
            form.addRow(setting.label, widget)
            if setting.description:
                description = QLabel(setting.description, self)
                description.setWordWrap(True)
                description.setStyleSheet("color: palette(mid);")
                form.addRow("", description)

        buttons = QHBoxLayout()
        buttons.addStretch()
        close_button = QPushButton("Close", self)
        close_button.clicked.connect(self.accept)
        buttons.addWidget(close_button)
        root.addLayout(buttons)


class EnginesTab(QWidget):
    """One well-formed entry per engine; settings open in a separate dialog."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._engine_registry = get_engine_registry(refresh=True)
        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(12, 12, 12, 12)
        self.root.setSpacing(14)
        self._settings_dialog = None
        self.refresh()

    def refresh(self):
        while self.root.count():
            item = self.root.takeAt(0)
            widget = item.widget()
            if widget is not None:
                # Removing a widget from a layout does not hide it. Hide and
                # detach it before deferred deletion so stale rows cannot
                # paint over newly-created rows during refresh.
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        self._engine_registry = get_engine_registry(refresh=True)

        for engine in self._engine_registry.list():
            entry = QWidget(self)
            entry_layout = QVBoxLayout(entry)
            entry_layout.setContentsMargins(2, 4, 2, 4)
            entry_layout.setSpacing(5)

            controls = QHBoxLayout()
            # Use plain text and a single fixed-height line for engine names.
            name = QLabel(entry)
            name.setTextFormat(Qt.TextFormat.PlainText)
            name.setWordWrap(False)
            name.setMinimumHeight(26)
            name.setMaximumHeight(26)
            name.setSizePolicy(
                QSizePolicy.Policy.Expanding,
                QSizePolicy.Policy.Fixed,
            )
            name.setStyleSheet("font-size: 14px; font-weight: 600;")
            name.setText(engine.name)
            controls.addWidget(name, 1)

            enabled = QCheckBox("Enabled", entry)
            enabled.setChecked(is_engine_enabled(engine))
            enabled.toggled.connect(
                lambda value, item=engine: set_engine_enabled(item, value)
            )
            controls.addWidget(enabled)

            settings_button = QPushButton("Settings", entry)
            settings_button.setEnabled(bool(engine.settings))
            settings_button.clicked.connect(
                lambda _checked=False, item=engine: self._open_settings(item)
            )
            controls.addWidget(settings_button)
            entry_layout.addLayout(controls)

            if engine.description:
                description = QLabel(engine.description, entry)
                description.setWordWrap(True)
                entry_layout.addWidget(description)

            self.root.addWidget(entry)

        self.root.addStretch()

    def _open_settings(self, engine):
        self._settings_dialog = EngineSettingsDialog(engine, self)
        self._settings_dialog.exec()
        self._settings_dialog = None
