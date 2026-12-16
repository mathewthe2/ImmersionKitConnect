"""Search-engine list with compact entries and dedicated settings dialogs."""
import json
import logging
from pathlib import Path

from aqt import mw
from aqt.qt import (
    QCheckBox, QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QSpinBox, QVBoxLayout, QWidget,
)

from ...engines.registry import get_engine_registry
from .profiles import get_setting, set_setting


ENGINE_SETTINGS_KEY = "search_engine_settings"
ENGINE_ENABLED_KEY = "search_engine_enabled"
logger = logging.getLogger("ImmersionKitConnect.kanji_map_installer")


def _installed_kanji_map():
    root = Path(mw.pm.profileFolder()) / "immersionkitconnect" / "plugins" / "kanji-map"
    try:
        import json
        state = json.loads((root / "install.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return state.get("version") == "6.3.1" and (root / "index.html").is_file()


def _kanji_map_enabled():
    if not _installed_kanji_map():
        return False
    try:
        import json
        root = Path(mw.pm.profileFolder()) / "immersionkitconnect" / "plugins" / "kanji-map"
        state = json.loads((root / "install.json").read_text(encoding="utf-8"))
        return bool(state.get("enabled", True))
    except (OSError, ValueError):
        return False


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
    if engine.id == "kanji-map":
        return _kanji_map_enabled()
    return bool(get_engine_enabled().get(engine.id, engine.enabled_by_default))


def set_engine_enabled(engine, enabled):
    if engine.id == "kanji-map":
        if not _installed_kanji_map():
            raise ValueError("Kanji Map must be installed before it can be enabled.")
        import json
        root = Path(mw.pm.profileFolder()) / "immersionkitconnect" / "plugins" / "kanji-map"
        state_path = root / "install.json"
        state = json.loads(state_path.read_text(encoding="utf-8"))
        state["enabled"] = bool(enabled)
        state_path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
        return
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
                widget.deleteLater()
        self._engine_registry = get_engine_registry(refresh=True)

        for engine in self._engine_registry.list():
            entry = QWidget(self)
            entry_layout = QVBoxLayout(entry)
            entry_layout.setContentsMargins(2, 4, 2, 4)
            entry_layout.setSpacing(5)

            controls = QHBoxLayout()
            name = QLabel("<b>{}</b>".format(engine.name), entry)
            controls.addWidget(name, 1)

            enabled = QCheckBox("Enabled", entry)
            installed = _installed_kanji_map() if engine.id == "kanji-map" else True
            enabled.setEnabled(installed)
            enabled.setChecked(is_engine_enabled(engine) if installed else False)
            enabled.toggled.connect(
                lambda value, item=engine: set_engine_enabled(item, value)
            )
            controls.addWidget(enabled)

            if engine.id == "kanji-map" and not installed:
                install_button = QPushButton("Install", entry)
                install_button.clicked.connect(self._install_kanji_map)
                controls.addWidget(install_button)

            settings_button = QPushButton("Settings", entry)
            settings_button.setEnabled(installed and bool(engine.settings))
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

    def _install_kanji_map(self):
        from .plugins import get_manifest, PluginsTab
        from aqt.qt import QMessageBox

        stage = "loading bundled plugin manifest"
        try:
            # The remote registry is hosted on main. During development of this
            # feature it cannot contain the Kanji Map entry until this PR merges.
            # Read the manifest shipped with this add-on first.
            manifest_path = Path(__file__).resolve().parents[2] / "plugins" / "manifest.json"
            manifest = None
            if manifest_path.is_file():
                with manifest_path.open("r", encoding="utf-8") as source:
                    manifest = json.load(source)

            stage = "finding Kanji Map package in plugin manifest"
            plugin = next(
                (
                    item for item in (manifest or {}).get("plugins", [])
                    if item.get("id") == "kanji-map"
                ),
                None,
            )

            # Keep compatibility with installations where the bundled
            # manifest is absent or older than the remote registry.
            if plugin is None:
                manifest = get_manifest(use_cache=False)
                plugin = next(
                    (
                        item for item in manifest.get("plugins", [])
                        if item.get("id") == "kanji-map"
                    ),
                    None,
                )
            if plugin is None:
                raise ValueError(
                    "Kanji Map is missing from both the bundled and remote plugin manifests."
                )

            stage = "starting package installation"
            manager = PluginsTab(self)
            manager.install_plugin(plugin)
        except Exception as error:
            logger.exception(
                "Kanji Map install action failed during %s: %s", stage, error
            )
            QMessageBox.warning(
                self,
                "Kanji Map installation failed",
                "Could not install Kanji Map.\n\nStage: {}\nError: {}\n\n"
                "Full traceback was written to the Anki debug log/console."
                .format(stage, error),
            )
        self.refresh()

    def _open_settings(self, engine):
        self._settings_dialog = EngineSettingsDialog(engine, self)
        self._settings_dialog.exec()
        self._settings_dialog = None
