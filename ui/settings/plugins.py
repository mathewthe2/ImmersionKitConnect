"""External add-on plugin registry and manager UI.

The registry describes package formats explicitly. The initial .ankiaddon
installer uses Anki's native add-on download/install path, keeping third-party
files in Anki's normal add-on directory rather than nesting them in this add-on.
"""
import json
import os
import tempfile
import urllib.request

from aqt import mw
from aqt.qt import QThread, pyqtSignal
from aqt.qt import (
    Qt,
    QAbstractItemView,
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressDialog,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)


REGISTRY_URL = (
    "https://raw.githubusercontent.com/mathewthe2/ImmersionKitConnect/"
    "main/plugins/manifest.json"
)
MANIFEST_CACHE_KEY = "plugin_manifest_cache"
MANIFEST_UPDATED_KEY = "plugin_manifest_updated"
PLUGIN_STATE_KEY = "plugin_states"
MANIFEST_TIMEOUT_SECONDS = 15
DOWNLOAD_CHUNK_SIZE = 1024 * 1024


def _global_config():
    """Read add-on-level settings without tying plugin state to a UI profile."""
    config = mw.addonManager.getConfig("immersionkitconnect") or {}
    return config if isinstance(config, dict) else {}


def _write_global_config(config):
    mw.addonManager.writeConfig("immersionkitconnect", config)


def get_manifest(use_cache=True):
    config = _global_config()
    cached = config.get(MANIFEST_CACHE_KEY)
    if use_cache and isinstance(cached, dict) and isinstance(cached.get("plugins"), list):
        return cached
    try:
        manifest = _fetch_manifest()
    except Exception:
        if isinstance(cached, dict):
            return cached
        raise
    config[MANIFEST_CACHE_KEY] = manifest
    config[MANIFEST_UPDATED_KEY] = __import__("datetime").datetime.utcnow().isoformat() + "Z"
    _write_global_config(config)
    return manifest


def _fetch_manifest():
    request = urllib.request.Request(
        REGISTRY_URL,
        headers={"User-Agent": "ImmersionKitConnect-PluginManager"},
    )
    with urllib.request.urlopen(request, timeout=MANIFEST_TIMEOUT_SECONDS) as response:
        payload = response.read(1024 * 1024 + 1)
    if len(payload) > 1024 * 1024:
        raise ValueError("Plugin manifest is too large.")
    manifest = json.loads(payload.decode("utf-8"))
    if not isinstance(manifest, dict) or manifest.get("schema_version") != 1:
        raise ValueError("Unsupported plugin manifest format.")
    plugins = manifest.get("plugins")
    if not isinstance(plugins, list):
        raise ValueError("Plugin manifest must contain a plugins array.")
    seen = set()
    for plugin in plugins:
        _validate_plugin(plugin)
        if plugin["id"] in seen:
            raise ValueError("Duplicate plugin id: {}".format(plugin["id"]))
        seen.add(plugin["id"])
    return manifest


def _validate_plugin(plugin):
    required = ("id", "name", "version", "source_url", "package_type")
    if not isinstance(plugin, dict) or any(
        not isinstance(plugin.get(key), str) or not plugin[key].strip()
        for key in required
    ):
        raise ValueError("Invalid plugin entry in manifest.")
    if plugin["package_type"] not in ("ankiaddon", "zip", "file"):
        raise ValueError("Unsupported plugin package type.")
    if not plugin["source_url"].startswith("https://"):
        raise ValueError("Plugin URLs must use HTTPS.")
    if plugin["package_type"] == "ankiaddon" and not str(
        plugin.get("anki_addon_id", "")
    ).isdigit():
        raise ValueError("Anki add-on packages require a numeric Anki add-on id.")


def _installed_plugin(plugin):
    addon_id = str(plugin.get("anki_addon_id", ""))
    if not addon_id:
        return False
    try:
        return addon_id in mw.addonManager.allAddons()
    except Exception:
        try:
            from aqt.addons import getUserAddonsFolder
            return os.path.isdir(os.path.join(getUserAddonsFolder(), addon_id))
        except Exception:
            return False


def _plugin_enabled(plugin):
    addon_id = str(plugin.get("anki_addon_id", ""))
    if not addon_id:
        return False
    is_enabled = getattr(mw.addonManager, "isEnabled", None)
    if callable(is_enabled):
        try:
            return bool(is_enabled(addon_id))
        except Exception:
            pass
    disabled = set(_global_config().get("disabled_external_plugins", []))
    return addon_id not in disabled

def _set_plugin_enabled(plugin, enabled):
    addon_id = str(plugin.get("anki_addon_id", ""))
    if not addon_id:
        raise ValueError("This plugin does not expose an Anki add-on id.")
    config = _global_config()
    disabled = set(str(value) for value in config.get("disabled_external_plugins", []))
    if enabled:
        disabled.discard(addon_id)
    else:
        disabled.add(addon_id)
    config["disabled_external_plugins"] = sorted(disabled)
    _write_global_config(config)
    # The Add-on Manager's enabled/disabled state is the source of truth.
    # Use Anki's public API when available; stored preference is only fallback.
    setter = getattr(mw.addonManager, "setEnabled", None)
    if callable(setter):
        setter(addon_id, bool(enabled))


def _install_ankiaddon(plugin, progress):
    """Stream the package to a temporary file then delegate installation to Anki."""
    url = plugin["source_url"]
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "ImmersionKitConnect-PluginManager"},
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        total = int(response.headers.get("Content-Length", "0") or 0)
        fd, temp_path = tempfile.mkstemp(
            prefix="immersionkitconnect-", suffix=".ankiaddon"
        )
        downloaded = 0
        try:
            with os.fdopen(fd, "wb") as output:
                while True:
                    chunk = response.read(DOWNLOAD_CHUNK_SIZE)
                    if not chunk:
                        break
                    output.write(chunk)
                    downloaded += len(chunk)
                    if total:
                        progress.setRange(0, 100)
                        progress.setValue(min(99, int(downloaded * 100 / total)))
                    else:
                        # Indeterminate until the server reports a content length.
                        progress.setRange(0, 0)
                    progress.setLabelText(
                        "Downloading {} ({:.1f} MB)".format(
                            plugin["name"], downloaded / (1024 * 1024)
                        )
                    )
                    if progress.wasCanceled():
                        raise InterruptedError("Plugin installation cancelled.")
            progress.setValue(100)
            # Anki versions expose installAddonFromZip in some releases and
            # install in others. Keep the compatibility lookup explicit.
            installer = (
                getattr(mw.addonManager, "installAddonFromZip", None)
                or getattr(mw.addonManager, "install", None)
            )
            if not callable(installer):
                raise RuntimeError(
                    "This Anki version does not expose a supported add-on installer."
                )
            installer(temp_path)
        finally:
            try:
                os.remove(temp_path)
            except OSError:
                pass


class _ManifestRefreshWorker(QThread):
    finished_manifest = pyqtSignal(object, object)

    def run(self):
        try:
            self.finished_manifest.emit(_fetch_manifest(), None)
        except Exception as error:
            self.finished_manifest.emit(None, error)


def refresh_manifest_on_start():
    """Refresh the registry off the UI thread; persist only valid manifests."""
    worker = _ManifestRefreshWorker(mw)
    mw._immersionkitconnect_manifest_worker = worker

    def _finished(manifest, error):
        if manifest is not None:
            config = _global_config()
            config[MANIFEST_CACHE_KEY] = manifest
            from datetime import datetime, timezone
            config[MANIFEST_UPDATED_KEY] = datetime.now(timezone.utc).isoformat()
            _write_global_config(config)
        elif error:
            print("ImmersionKitConnect: plugin manifest refresh failed: {}".format(error))
        mw._immersionkitconnect_manifest_worker = None

    worker.finished_manifest.connect(_finished)
    worker.start()

class PluginsTab(QWidget):
    HEADERS = ("Plugin name", "Version", "Enabled", "Installed", "Action")

    def __init__(self, parent=None):
        super().__init__(parent)
        self._plugins = []
        layout = QVBoxLayout(self)
        top = QHBoxLayout()
        self.status_label = QLabel("Loading plugin registry…", self)
        top.addWidget(self.status_label, 1)
        self.refresh_button = QPushButton("Refresh", self)
        self.refresh_button.clicked.connect(self.refresh_registry)
        top.addWidget(self.refresh_button)
        layout.addLayout(top)

        self.table = QTableWidget(0, len(self.HEADERS), self)
        self.table.setHorizontalHeaderLabels(self.HEADERS)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table, 1)

        self.help_label = QLabel(
            "Plugins are installed as separate Anki add-ons. Anki may require "
            "a restart before a newly installed plugin can be used.",
            self,
        )
        self.help_label.setWordWrap(True)
        layout.addWidget(self.help_label)
        self.refresh_from_cache_then_network()

    def refresh_from_cache_then_network(self):
        try:
            manifest = get_manifest(use_cache=True)
            self._populate(manifest)
        except Exception as error:
            self.status_label.setText("Could not load plugin registry: {}".format(error))

    def refresh_registry(self, checked=False):
        self.refresh_button.setEnabled(False)
        self.status_label.setText("Refreshing plugin registry…")
        self._refresh_worker = _ManifestRefreshWorker(self)
        self._refresh_worker.finished_manifest.connect(self._on_registry_refreshed)
        self._refresh_worker.start()

    def _on_registry_refreshed(self, manifest, error):
        self.refresh_button.setEnabled(True)
        if error is not None:
            self.status_label.setText("Showing cached registry; refresh failed.")
            QMessageBox.warning(
                self, "Plugin Registry",
                "Could not refresh the plugin registry. The cached list is "
                "still available.\n\n{}".format(error),
            )
            return
        config = _global_config()
        config[MANIFEST_CACHE_KEY] = manifest
        from datetime import datetime, timezone
        config[MANIFEST_UPDATED_KEY] = datetime.now(timezone.utc).isoformat()
        _write_global_config(config)
        self._populate(manifest)
        self.status_label.setText(
            "{} plugin(s) available · registry refreshed".format(len(self._plugins))
        )
    def _populate(self, manifest):
        self._plugins = manifest.get("plugins", [])
        self.table.setRowCount(len(self._plugins))
        for row, plugin in enumerate(self._plugins):
            name = QTableWidgetItem(plugin["name"])
            name.setToolTip(plugin.get("description", ""))
            self.table.setItem(row, 0, name)
            self.table.setItem(row, 1, QTableWidgetItem(plugin["version"]))

            installed = _installed_plugin(plugin)
            toggle = QCheckBox(self.table)
            toggle.setEnabled(installed)
            toggle.setChecked(_plugin_enabled(plugin) if installed else False)
            toggle.setToolTip(
                "Enable or disable this separately installed Anki add-on."
            )
            toggle.toggled.connect(
                lambda enabled, item=plugin: self._toggle_plugin(item, enabled)
            )
            self.table.setCellWidget(row, 2, toggle)
            self.table.setItem(
                row, 3, QTableWidgetItem("Installed" if installed else "Not installed")
            )
            action = QPushButton("Installed" if installed else "Install", self.table)
            action.setEnabled(not installed)
            action.clicked.connect(
                lambda checked=False, item=plugin: self.install_plugin(item)
            )
            self.table.setCellWidget(row, 4, action)
        self.table.resizeColumnsToContents()
        self.status_label.setText(
            "{} plugin(s) available".format(len(self._plugins))
        )

    def _toggle_plugin(self, plugin, enabled):
        try:
            _set_plugin_enabled(plugin, enabled)
            QMessageBox.information(
                self, "Plugin setting changed",
                "The enabled state was updated. Restart Anki if the plugin "
                "does not respond immediately.",
            )
        except Exception as error:
            QMessageBox.warning(self, "Plugin", str(error))
            self._populate({"plugins": self._plugins})

    def install_plugin(self, plugin):
        if plugin.get("package_type") != "ankiaddon":
            QMessageBox.warning(
                self, "Plugin installer",
                "This package format is listed in the registry but does not "
                "yet have an installer.",
            )
            return

        progress = QProgressDialog(
            "Preparing {}…".format(plugin["name"]),
            "Cancel",
            0,
            100,
            self,
        )
        progress.setWindowTitle("Installing plugin")
        progress.setWindowModality(Qt.WindowModality.WindowModal)
        progress.setMinimumDuration(0)
        progress.setAutoClose(False)
        progress.setAutoReset(False)
        try:
            _install_ankiaddon(plugin, progress)
            _set_plugin_enabled(plugin, bool(plugin.get("enabled_by_default", True)))
            progress.close()
            self._populate({"plugins": self._plugins})
            QMessageBox.information(
                self, "Plugin installed",
                "{} was downloaded and passed to Anki's add-on installer. "
                "Restart Anki to load it.".format(plugin["name"]),
            )
        except InterruptedError:
            progress.close()
            QMessageBox.information(self, "Installation cancelled", "The download was cancelled.")
        except Exception as error:
            progress.close()
            QMessageBox.critical(
                self, "Plugin installation failed",
                "Could not install {}.\n\n{}".format(plugin["name"], error),
            )
