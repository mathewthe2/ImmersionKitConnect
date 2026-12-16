"""External add-on plugin registry and manager UI.

The registry describes package formats explicitly. The initial .ankiaddon
installer uses Anki's native add-on download/install path, keeping third-party
files in Anki's normal add-on directory rather than nesting them in this add-on.
"""
import json
import logging
import os
import traceback
import tempfile
import urllib.request
import zipfile
import shutil
from pathlib import Path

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
logger = logging.getLogger("ImmersionKitConnect.kanji_map_installer")


def _log_install_failure(stage, plugin, error):
    """Write a complete diagnostic to Anki's Python log/console."""
    logger.exception(
        "Kanji Map installation failed during %s (plugin=%r, source_url=%r): %s",
        stage,
        plugin.get("id"),
        plugin.get("source_url"),
        error,
    )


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
    if plugin["package_type"] not in ("ankiaddon", "zip", "file", "managed_mecab", "managed_static"):
        raise ValueError("Unsupported plugin package type.")
    if not plugin["source_url"].startswith("https://"):
        raise ValueError("Plugin URLs must use HTTPS.")
    if plugin["package_type"] == "ankiaddon" and not str(
        plugin.get("anki_addon_id", "")
    ).isdigit():
        raise ValueError("Anki add-on packages require a numeric Anki add-on id.")


def _managed_static_dir(plugin):
    plugin_id = str(plugin.get("id", ""))
    if not plugin_id or not plugin_id.replace("-", "").replace("_", "").isalnum():
        raise ValueError("Invalid managed package id.")
    return Path(mw.pm.profileFolder()) / "immersionkitconnect" / "plugins" / plugin_id


def _managed_static_state_path(plugin):
    return _managed_static_dir(plugin) / "install.json"


def _installed_managed_static(plugin):
    target = _managed_static_dir(plugin)
    try:
        state = json.loads(_managed_static_state_path(plugin).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return (
        bool(state.get("version"))
        and (target / "index.html").is_file()
    )


def _managed_static_update_available(plugin):
    if not _installed_managed_static(plugin):
        return False
    try:
        state = json.loads(_managed_static_state_path(plugin).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return str(state.get("version", "")) != str(plugin.get("version", ""))


def _install_managed_static(plugin, progress):
    from datetime import datetime, timezone
    stage = "preparing install directory"
    target = _managed_static_dir(plugin)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, archive_path = tempfile.mkstemp(prefix="ik-static-", suffix=".zip", dir=str(target.parent))
    os.close(fd)
    staging = target.parent / ("." + target.name + "-staging")
    backup = target.parent / ("." + target.name + "-backup")
    request = urllib.request.Request(
        plugin["source_url"],
        headers={"User-Agent": "ImmersionKitConnect-PluginManager"},
    )
    try:
        stage = "downloading package"
        with urllib.request.urlopen(request, timeout=180) as response, open(archive_path, "wb") as output:
            total = int(response.headers.get("Content-Length", "0") or 0)
            received = 0
            while True:
                chunk = response.read(DOWNLOAD_CHUNK_SIZE)
                if not chunk:
                    break
                output.write(chunk)
                received += len(chunk)
                progress.setRange(0, 100 if total else 0)
                if total:
                    progress.setValue(min(70, int(received * 70 / total)))
                progress.setLabelText(
                    "Downloading {} ({:.1f} MB)".format(plugin["name"], received / 1048576)
                )
                from aqt.qt import QApplication
                QApplication.processEvents()
                if progress.wasCanceled():
                    raise InterruptedError("Plugin installation cancelled.")

        stage = "validating package archive"
        progress.setRange(0, 100)
        progress.setValue(70)
        progress.setLabelText("Validating {} package…".format(plugin["name"]))
        from aqt.qt import QApplication
        QApplication.processEvents()
        if progress.wasCanceled():
            raise InterruptedError("Plugin installation cancelled.")
        with zipfile.ZipFile(archive_path) as archive:
            # Reading each member to EOF during extraction below also verifies its
            # CRC. Doing this here with testzip() would scan the entire 128 MB
            # archive without yielding to the UI or updating progress.
            members = archive.infolist()
            total_size = sum(member.file_size for member in members)
            if total_size > 1024 * 1024 * 1024:
                raise ValueError("Package expands beyond the 1 GiB installation limit.")
            if any(
                Path(member.filename).is_absolute()
                or ".." in Path(member.filename).parts
                for member in members
            ):
                raise ValueError("Package contains an unsafe archive path.")
            if "index.html" not in {Path(member.filename).as_posix() for member in members}:
                raise ValueError(
                    "Package is missing index.html at the archive root; "
                    "the release asset may not be the expected static-site package."
                )
            stage = "extracting package"
            progress.setValue(72)
            progress.setLabelText("Extracting {} package…".format(plugin["name"]))
            QApplication.processEvents()
            if progress.wasCanceled():
                raise InterruptedError("Plugin installation cancelled.")
            if staging.exists():
                shutil.rmtree(staging)
            staging.mkdir(parents=True)
            extracted = 0
            extract_total = max(total_size, 1)
            for member in members:
                if member.is_dir():
                    continue
                destination = staging / Path(member.filename)
                destination.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(member) as source, open(destination, "wb") as output:
                    while True:
                        chunk = source.read(DOWNLOAD_CHUNK_SIZE)
                        if not chunk:
                            break
                        output.write(chunk)
                        extracted += len(chunk)
                        progress.setValue(72 + int(26 * extracted / extract_total))
                        progress.setLabelText(
                            "Extracting {} ({:.1f}/{:.1f} MB)".format(
                                plugin["name"], extracted / 1048576, total_size / 1048576
                            )
                        )
                        QApplication.processEvents()
                        if progress.wasCanceled():
                            raise InterruptedError("Plugin installation cancelled.")
        stage = "writing installation metadata"
        state = {
            "id": plugin["id"],
            "version": plugin["version"],
            "enabled": bool(plugin.get("enabled_by_default", True)),
            "installed_at": datetime.now(timezone.utc).isoformat(),
        }
        (staging / "install.json").write_text(
            json.dumps(state, indent=2) + "\n", encoding="utf-8"
        )
        stage = "replacing installed package"
        if backup.exists():
            shutil.rmtree(backup)
        if target.exists():
            target.rename(backup)
        staging.rename(target)
        if backup.exists():
            shutil.rmtree(backup)
        progress.setValue(100)
    except Exception as error:
        _log_install_failure(stage, plugin, error)
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
        if backup.exists() and not target.exists():
            backup.rename(target)
        raise
    finally:
        try:
            os.remove(archive_path)
        except OSError:
            pass


def _managed_mecab_dir():
    from pathlib import Path
    return Path(mw.pm.profileFolder()) / 'immersionkitconnect' / 'plugins' / 'mecab-unidic'

def _plugin_state_path():
    return _managed_mecab_dir() / 'install.json'

def _installed_plugin(plugin):
    if plugin.get("package_type") == "managed_static":
        return _installed_managed_static(plugin)
    if plugin.get('package_type') == 'managed_mecab':
        support = _managed_mecab_dir() / 'support'
        required = ('dicrc', 'mecabrc', 'sys.dic', 'unk.dic', 'matrix.bin', 'char.bin', 'model.bin')
        try:
            state = json.loads(_plugin_state_path().read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return False
        return state.get('version') == plugin.get('version') and support.is_dir() and all((support / name).is_file() for name in required)
    addon_id = str(plugin.get('anki_addon_id', ''))
    return bool(addon_id and addon_id in mw.addonManager.allAddons())

def _plugin_enabled(plugin):
    if plugin.get("package_type") == "managed_static":
        if not _installed_managed_static(plugin):
            return False
        try:
            state = json.loads(_managed_static_state_path(plugin).read_text(encoding="utf-8"))
            return bool(state.get("enabled", True))
        except (OSError, ValueError):
            return False
    if plugin.get('package_type') == 'managed_mecab':
        if not _installed_plugin(plugin):
            return False
        try:
            state = json.loads(_plugin_state_path().read_text(encoding='utf-8'))
            return bool(state.get('enabled', True))
        except (OSError, ValueError):
            return False
    addon_id = str(plugin.get('anki_addon_id', ''))
    return bool(addon_id and mw.addonManager.isEnabled(addon_id))

def _set_plugin_enabled(plugin, enabled):
    if plugin.get("package_type") == "managed_static":
        if not _installed_managed_static(plugin):
            raise ValueError("{} is not installed.".format(plugin["name"]))
        state_path = _managed_static_state_path(plugin)
        state = json.loads(state_path.read_text(encoding="utf-8"))
        state["enabled"] = bool(enabled)
        state_path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
        return
    if plugin.get('package_type') == 'managed_mecab':
        if not _installed_plugin(plugin):
            raise ValueError('MeCab UniDic is not installed.')
        state = json.loads(_plugin_state_path().read_text(encoding='utf-8'))
        state['enabled'] = bool(enabled)
        _plugin_state_path().write_text(json.dumps(state, indent=2) + '\n', encoding='utf-8')
        return
    addon_id = str(plugin.get('anki_addon_id', ''))
    if not addon_id:
        raise ValueError('This plugin does not expose an Anki add-on id.')
    mw.addonManager.toggleEnabled(addon_id, bool(enabled))

def _install_managed_mecab(plugin, progress):
    import shutil
    import zipfile
    from datetime import datetime, timezone
    request = urllib.request.Request(plugin['source_url'], headers={'User-Agent': 'ImmersionKitConnect-PluginManager'})
    target = _managed_mecab_dir()
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, archive_path = tempfile.mkstemp(prefix='ik-mecab-', suffix='.ankiaddon', dir=str(target.parent))
    os.close(fd)
    staging = target.parent / '.mecab-unidic-staging'
    try:
        with urllib.request.urlopen(request, timeout=120) as response, open(archive_path, 'wb') as output:
            total = int(response.headers.get('Content-Length', '0') or 0)
            received = 0
            while True:
                chunk = response.read(DOWNLOAD_CHUNK_SIZE)
                if not chunk:
                    break
                output.write(chunk)
                received += len(chunk)
                progress.setRange(0, 100 if total else 0)
                if total:
                    progress.setValue(min(99, int(received * 100 / total)))
                progress.setLabelText('Downloading {} ({:.1f} MB)'.format(plugin['name'], received / 1048576))
                if progress.wasCanceled():
                    raise InterruptedError('Plugin installation cancelled.')
        with zipfile.ZipFile(archive_path) as archive:
            bad = archive.testzip()
            if bad:
                raise ValueError('Downloaded MeCab archive is corrupt: {}'.format(bad))
            names = archive.namelist()
            required = ('support/dicrc', 'support/mecabrc', 'support/sys.dic', 'support/unk.dic', 'support/matrix.bin', 'support/char.bin', 'support/model.bin')
            missing = [name for name in required if name not in names]
            if missing:
                raise ValueError('MeCab archive is missing required files: {}'.format(', '.join(missing)))
            if staging.exists():
                shutil.rmtree(staging)
            staging.mkdir(parents=True)
            for member in names:
                if not member.startswith('support/') or member.endswith('/'):
                    continue
                basename = os.path.basename(member)
                if basename:
                    with archive.open(member) as source, open(staging / basename, 'wb') as output:
                        shutil.copyfileobj(source, output, length=1024 * 1024)
        target.mkdir(parents=True, exist_ok=True)
        support = target / 'support'
        if support.exists():
            shutil.rmtree(support)
        staging.rename(support)
        state = {'id': plugin['id'], 'version': plugin['version'], 'enabled': bool(plugin.get('enabled_by_default', True)), 'installed_at': datetime.now(timezone.utc).isoformat()}
        _plugin_state_path().write_text(json.dumps(state, indent=2) + '\n', encoding='utf-8')
        progress.setValue(100)
    except Exception:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
        raise
    finally:
        try:
            os.remove(archive_path)
        except OSError:
            pass

def _remove_managed_mecab(plugin):
    directory = _managed_mecab_dir()
    if directory.exists():
        shutil.rmtree(directory)


def _remove_managed_static(plugin):
    directory = _managed_static_dir(plugin)
    if directory.exists():
        shutil.rmtree(directory)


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
            "Managed plugin files are stored with ImmersionKitConnect and can be removed here.",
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
                "Enable or disable this installed plugin."
            )
            toggle.toggled.connect(
                lambda enabled, item=plugin: self._toggle_plugin(item, enabled)
            )
            self.table.setCellWidget(row, 2, toggle)
            self.table.setItem(
                row, 3, QTableWidgetItem("Installed" if installed else "Not installed")
            )
            managed = plugin.get("package_type") in ("managed_mecab", "managed_static")
            if plugin.get("package_type") == "managed_static" and installed:
                actions = QWidget(self.table)
                actions_layout = QHBoxLayout(actions)
                actions_layout.setContentsMargins(2, 0, 2, 0)
                update_button = QPushButton(
                    "Update" if _managed_static_update_available(plugin) else "Reinstall",
                    actions,
                )
                update_button.setToolTip(
                    "Download and install version {}.".format(plugin.get("version", ""))
                )
                update_button.clicked.connect(
                    lambda checked=False, item=plugin: self.install_plugin(item)
                )
                remove_button = QPushButton("Uninstall", actions)
                remove_button.clicked.connect(
                    lambda checked=False, item=plugin: self.remove_plugin(item)
                )
                actions_layout.addWidget(update_button)
                actions_layout.addWidget(remove_button)
                self.table.setCellWidget(row, 4, actions)
            else:
                action = QPushButton(
                    "Remove" if installed and managed else ("Installed" if installed else "Install"),
                    self.table,
                )
                action.setEnabled((installed and managed) or not installed)
                action.clicked.connect(
                    (lambda checked=False, item=plugin: self.remove_plugin(item))
                    if installed and managed
                    else (lambda checked=False, item=plugin: self.install_plugin(item))
                )
                self.table.setCellWidget(row, 4, action)
        self.table.resizeColumnsToContents()
        self.status_label.setText(
            "{} plugin(s) available".format(len(self._plugins))
        )

    def _toggle_plugin(self, plugin, enabled):
        try:
            _set_plugin_enabled(plugin, enabled)
            QMessageBox.information(self, 'Plugin setting changed', '{} has been {}.'.format(plugin['name'], 'enabled' if enabled else 'disabled'))
        except Exception as error:
            QMessageBox.warning(self, 'Plugin', str(error))
            self._populate({'plugins': self._plugins})

    def remove_plugin(self, plugin):
        answer = QMessageBox.question(self, 'Remove plugin', 'Remove {} and its managed files?'.format(plugin['name']))
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            if plugin.get("package_type") == "managed_static":
                _remove_managed_static(plugin)
            else:
                _remove_managed_mecab(plugin)
            self._populate({'plugins': self._plugins})
            QMessageBox.information(self, 'Plugin removed', '{} was removed. No Anki restart is required.'.format(plugin['name']))
        except Exception as error:
            QMessageBox.critical(self, 'Plugin removal failed', str(error))

    def install_plugin(self, plugin):
        if plugin.get("package_type") == "managed_static":
            self._run_managed_static_install(plugin)
            return
        if plugin.get('package_type') == 'managed_mecab':
            self._run_managed_install(plugin)
            return
        QMessageBox.warning(self, 'Plugin installer', 'There is no installer for this package type.')

    def _run_managed_static_install(self, plugin):
        progress = QProgressDialog(
            "Preparing {}…".format(plugin["name"]), "Cancel", 0, 100, self
        )
        progress.setWindowTitle("Installing plugin")
        progress.setWindowModality(Qt.WindowModality.WindowModal)
        progress.setMinimumDuration(0)
        progress.setAutoClose(False)
        progress.setAutoReset(False)
        try:
            _install_managed_static(plugin, progress)
            self._populate({"plugins": self._plugins})
            QMessageBox.information(
                self,
                "Plugin installed",
                "{} is installed inside the Anki profile. No restart is required.".format(
                    plugin["name"]
                ),
            )
        except InterruptedError:
            QMessageBox.information(self, "Installation cancelled", "The download was cancelled.")
        except Exception as error:
            _log_install_failure("install dialog", plugin, error)
            details = traceback.format_exc()
            QMessageBox.critical(
                self,
                "Plugin installation failed",
                "Could not install {}.\\n\\nStage: {}\\nError: {}\\n\\n"
                "Full traceback was written to the Anki debug log/console."
                .format(plugin["name"], "see Anki debug log", error),
            )
        finally:
            progress.close()

    def _run_managed_install(self, plugin):
        progress = QProgressDialog('Preparing {}…'.format(plugin['name']), 'Cancel', 0, 100, self)
        progress.setWindowTitle('Installing plugin')
        progress.setWindowModality(Qt.WindowModality.WindowModal)
        progress.setMinimumDuration(0)
        progress.setAutoClose(False)
        progress.setAutoReset(False)
        try:
            _install_managed_mecab(plugin, progress)
            self._populate({'plugins': self._plugins})
            QMessageBox.information(self, 'Plugin installed', '{} is installed inside ImmersionKitConnect. Use the managed runtime adapter; no separate Anki add-on was registered.'.format(plugin['name']))
        except InterruptedError:
            QMessageBox.information(self, 'Installation cancelled', 'The download was cancelled.')
        except Exception as error:
            QMessageBox.critical(self, 'Plugin installation failed', 'Could not install {}.\n\n{}'.format(plugin['name'], error))
        finally:
            progress.close()