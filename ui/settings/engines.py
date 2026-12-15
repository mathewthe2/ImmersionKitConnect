"""Settings UI for custom lookup engines and their per-profile options."""
from aqt import mw
from aqt.qt import (
    QCheckBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QSpinBox,
    QVBoxLayout, QWidget,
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
    stored = stored if isinstance(stored, dict) else {}
    return stored


def is_engine_enabled(engine):
    return bool(get_engine_enabled().get(engine.id, engine.enabled_by_default))


def set_engine_enabled(engine, enabled):
    stored = get_engine_enabled()
    stored[engine.id] = bool(enabled)
    set_setting(ENGINE_ENABLED_KEY, stored)


class EnginesTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._widgets = {}
        self._engine_checks = {}
        self._engine_registry = get_engine_registry(refresh=True)
        root = QVBoxLayout(self)
        root.addWidget(QLabel(
            "Custom engines are Python modules loaded from the add-on's "
            "custom_engines folder or your profile's "
            "immersionkitconnect/custom_engines folder. Each engine can "
            "declare its own settings."
        ))
        self.form_container = QWidget(self)
        self.form = QFormLayout(self.form_container)
        root.addWidget(self.form_container)
        root.addStretch()
        self.refresh()

    def refresh(self):
        while self.form.rowCount():
            self.form.removeRow(0)
        self._widgets.clear()
        self._engine_checks.clear()
        self._engine_registry = get_engine_registry(refresh=True)
        for engine in self._engine_registry.list():
            enabled = QCheckBox("Enabled", self)
            enabled.setChecked(is_engine_enabled(engine))
            enabled.toggled.connect(lambda value, item=engine: set_engine_enabled(item, value))
            self.form.addRow(QLabel("<b>{}</b>".format(engine.name)), enabled)
            if engine.description:
                self.form.addRow(QLabel(engine.description))
            for setting in engine.settings:
                if setting.kind == "checkbox":
                    widget = QCheckBox(self)
                    widget.setChecked(bool(get_engine_settings(engine).get(setting.key, setting.default)))
                    widget.toggled.connect(lambda value, e=engine, k=setting.key: set_engine_setting(e.id, k, bool(value)))
                elif setting.kind == "number":
                    widget = QSpinBox(self)
                    widget.setRange(1, 1000)
                    try:
                        widget.setValue(int(get_engine_settings(engine).get(setting.key, setting.default)))
                    except (TypeError, ValueError):
                        widget.setValue(int(setting.default or 1))
                    widget.valueChanged.connect(lambda value, e=engine, k=setting.key: set_engine_setting(e.id, k, int(value)))
                else:
                    widget = QLineEdit(self)
                    widget.setText(str(get_engine_settings(engine).get(setting.key, setting.default) or ""))
                    if setting.kind == "password":
                        widget.setEchoMode(QLineEdit.EchoMode.Password)
                    widget.textChanged.connect(lambda value, e=engine, k=setting.key: set_engine_setting(e.id, k, value))
                    if setting.description:
                        widget.setToolTip(setting.description)
                self.form.addRow(setting.label, widget)
                self._widgets[(engine.id, setting.key)] = widget
                if setting.description:
                    self.form.addRow(QLabel(setting.description))
