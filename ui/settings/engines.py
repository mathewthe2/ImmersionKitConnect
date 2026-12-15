"""Search-engine list, engine settings, and profile-local webpage engines."""
import re
from urllib.parse import urlsplit

from aqt.qt import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout,
    QLabel, QLineEdit, QMessageBox, QPushButton, QSpinBox, QVBoxLayout, QWidget,
)

from ...engines.registry import get_engine_registry
from .profiles import get_setting, set_setting


ENGINE_SETTINGS_KEY = "search_engine_settings"
ENGINE_ENABLED_KEY = "search_engine_enabled"
WEBPAGE_ENGINES_KEY = "webpage_search_engines"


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


def _webpage_engines():
    stored = get_setting(WEBPAGE_ENGINES_KEY, [])
    return [dict(item) for item in stored if isinstance(item, dict)] if isinstance(stored, list) else []


class AddWebpageEngineDialog(QDialog):
    """Small form for creating a webpage search engine from a URL template."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add Webpage Search Engine")
        self.setMinimumWidth(520)
        self.name_input = QLineEdit(self)
        self.name_input.setPlaceholderText("e.g. CUHK Lexi-CAN")
        self.url_input = QLineEdit(self)
        self.url_input.setPlaceholderText("https://example.com/search?q={q}")
        self.url_input.setText(
            "https://humanum.arts.cuhk.edu.hk/Lexis/lexi-can/search.php?q={q}"
        )

        root = QVBoxLayout(self)
        form = QFormLayout()
        form.addRow("Name", self.name_input)
        form.addRow("URL template", self.url_input)
        root.addLayout(form)
        help_text = QLabel(
            "Use {q} where the search term should go. The query is URL-encoded "
            "automatically. Example: https://example.com/search?q={q}",
            self,
        )
        help_text.setWordWrap(True)
        root.addWidget(help_text)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel,
            parent=self,
        )
        buttons.accepted.connect(self._validate_and_accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def _validate_and_accept(self):
        name = self.name_input.text().strip()
        template = self.url_input.text().strip()
        if not name:
            QMessageBox.warning(self, "Missing name", "Enter a name for this search engine.")
            return
        if "{q}" not in template:
            QMessageBox.warning(self, "Missing placeholder", "The URL template must contain {q}.")
            return
        if re.search(r"\{(?!q\})[^{}]*\}", template):
            QMessageBox.warning(self, "Unsupported placeholder", "Only {q} is supported.")
            return
        try:
            sample_url = template.replace("{q}", "test")
            parsed = urlsplit(sample_url)
            if parsed.scheme not in ("http", "https") or not parsed.netloc:
                raise ValueError()
        except ValueError:
            QMessageBox.warning(self, "Invalid URL", "Enter a valid http or https URL template.")
            return
        self.accept()

    def values(self):
        name = self.name_input.text().strip()
        template = self.url_input.text().strip()
        engine_id = "webpage_" + re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
        return {"id": engine_id, "name": name, "url_template": template}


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
    """One entry per engine plus a form to add webpage search engines."""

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
                widget.deleteLater()
        self._engine_registry = get_engine_registry(refresh=True)

        add_button = QPushButton("Add Webpage Search Engine", self)
        add_button.clicked.connect(self._add_webpage_engine)
        self.root.addWidget(add_button)

        for engine in self._engine_registry.list():
            entry = QWidget(self)
            entry_layout = QVBoxLayout(entry)
            entry_layout.setContentsMargins(2, 4, 2, 4)
            entry_layout.setSpacing(5)
            controls = QHBoxLayout()
            name = QLabel("<b>{}</b>".format(engine.name), entry)
            controls.addWidget(name, 1)
            enabled = QCheckBox("Enabled", entry)
            enabled.setChecked(is_engine_enabled(engine))
            enabled.toggled.connect(
                lambda value, item=engine: set_engine_enabled(item, value)
            )
            controls.addWidget(enabled)
            if engine.settings:
                settings_button = QPushButton("Settings", entry)
                settings_button.clicked.connect(
                    lambda _checked=False, item=engine: self._open_settings(item)
                )
                controls.addWidget(settings_button)
            if getattr(engine.module, "IS_WEBPAGE", False):
                remove_button = QPushButton("Remove", entry)
                remove_button.clicked.connect(
                    lambda _checked=False, item=engine: self._remove_webpage_engine(item.id)
                )
                controls.addWidget(remove_button)
            entry_layout.addLayout(controls)
            if engine.description:
                description = QLabel(engine.description, entry)
                description.setWordWrap(True)
                entry_layout.addWidget(description)
            self.root.addWidget(entry)
        self.root.addStretch()

    def _add_webpage_engine(self):
        dialog = AddWebpageEngineDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        values = dialog.values()
        engines = _webpage_engines()
        if any(item.get("id") == values["id"] for item in engines):
            QMessageBox.warning(self, "Already exists", "A webpage engine with this name already exists.")
            return
        if any(item.get("name", "").casefold() == values["name"].casefold() for item in engines):
            QMessageBox.warning(self, "Already exists", "A webpage engine with this name already exists.")
            return
        engines.append(values)
        set_setting(WEBPAGE_ENGINES_KEY, engines)
        self.refresh()

    def _remove_webpage_engine(self, engine_id):
        engines = [item for item in _webpage_engines() if item.get("id") != engine_id]
        set_setting(WEBPAGE_ENGINES_KEY, engines)
        enabled = dict(get_engine_enabled())
        enabled.pop(engine_id, None)
        set_setting(ENGINE_ENABLED_KEY, enabled)
        settings = get_setting(ENGINE_SETTINGS_KEY, {})
        if isinstance(settings, dict):
            settings = dict(settings)
            settings.pop(engine_id, None)
            set_setting(ENGINE_SETTINGS_KEY, settings)
        self.refresh()

    def _open_settings(self, engine):
        self._settings_dialog = EngineSettingsDialog(engine, self)
        self._settings_dialog.exec()
        self._settings_dialog = None
