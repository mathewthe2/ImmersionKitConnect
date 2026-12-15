"""Compact custom-engine list and separate per-engine settings dialogs."""
from aqt.qt import (
    QCheckBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QSpinBox, QVBoxLayout, QWidget,
)

from ...engines.registry import get_engine_registry
from .profiles import get_setting, set_setting


ENGINE_SETTINGS_KEY = "custom_engine_settings"
ENGINE_ENABLED_KEY = "custom_engine_enabled"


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
    """Settings for one engine, shown independently from the engine list."""

    def __init__(self, engine, parent=None):
        super().__init__(parent)
        self.engine = engine
        self.setWindowTitle("{} Settings".format(engine.name))
        self.setMinimumWidth(420)
        root = QVBoxLayout(self)
        form = QFormLayout()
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
                    widget.setValue(int(setting.default or 1))
                widget.valueChanged.connect(
                    lambda value, e=engine, k=setting.key:
                        set_engine_setting(e.id, k, int(value))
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
                form.addRow(QLabel(setting.description, self))

        close_button = QPushButton("Close", self)
        close_button.clicked.connect(self.accept)
        root.addWidget(close_button)


class EnginesTab(QWidget):
    """One compact row per installed engine; details live in a dialog."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._engine_registry = get_engine_registry(refresh=True)
        self._dialogs = []
        self.root = QVBoxLayout(self)
        self.root.addStretch()
        self.refresh()

    def refresh(self):
        while self.root.count():
            item = self.root.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._dialogs.clear()
        self._engine_registry = get_engine_registry(refresh=True)

        for engine in self._engine_registry.list():
            row = QWidget(self)
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 8, 0, 2)
            name = QLabel("<b>{}</b>".format(engine.name), row)
            row_layout.addWidget(name, 1)

            enabled = QCheckBox("Enabled", row)
            enabled.setChecked(is_engine_enabled(engine))
            enabled.toggled.connect(
                lambda value, item=engine: set_engine_enabled(item, value)
            )
            row_layout.addWidget(enabled)

            settings_button = QPushButton("Settings", row)
            settings_button.setEnabled(bool(engine.settings))
            settings_button.clicked.connect(
                lambda _checked=False, item=engine: self._open_settings(item)
            )
            row_layout.addWidget(settings_button)
            self.root.insertWidget(self.root.count() - 1, row)

            if engine.description:
                description = QLabel(engine.description, self)
                description.setWordWrap(True)
                self.root.insertWidget(self.root.count() - 1, description)

    def _open_settings(self, engine):
        dialog = EngineSettingsDialog(engine, self)
        self._dialogs.append(dialog)
        dialog.finished.connect(
            lambda _result, item=dialog: self._dialogs.remove(item)
            if item in self._dialogs else None
        )
        dialog.open()
