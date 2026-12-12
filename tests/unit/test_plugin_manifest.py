import importlib.util
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class _AddonManager:
    def __init__(self):
        self.config = {}
    def getConfig(self, _name):
        return self.config
    def writeConfig(self, _name, value):
        self.config = value


class PluginManifestTest(unittest.TestCase):
    def setUp(self):
        aqt = types.ModuleType("aqt")
        aqt.mw = types.SimpleNamespace(addonManager=_AddonManager())
        self.previous_aqt = sys.modules.get("aqt")
        sys.modules["aqt"] = aqt

        # Import the module with lightweight Qt stubs: manifest validation is
        # independent from UI rendering and a running Anki instance.
        qt = types.ModuleType("aqt.qt")
        for name in (
            "Qt", "QAbstractItemView", "QCheckBox", "QHBoxLayout", "QLabel",
            "QThread",
            "QMessageBox", "QProgressDialog", "QPushButton", "QTableWidget",
            "QTableWidgetItem", "QVBoxLayout", "QWidget",
        ):
            setattr(qt, name, type(name, (), {}))
        qt.Qt = types.SimpleNamespace()
        qt.pyqtSignal = lambda *args, **kwargs: object()
        aqt.qt = qt
        sys.modules["aqt.qt"] = qt
        profiles = types.ModuleType("ui.settings.profiles")
        profiles._read_config = lambda: {}
        sys.modules["ui.settings.profiles"] = profiles

        path = PROJECT_ROOT / "ui" / "settings" / "plugins.py"
        spec = importlib.util.spec_from_file_location("plugin_manager_under_test", path)
        self.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.module)

    def test_accepts_managed_mecab_manifest_entry(self):
        self.module._validate_plugin({
            "id": "mecab-unidic",
            "name": "MeCab UniDic",
            "version": "3.1.0",
            "source_url": "https://github.com/ianki/MecabUnidic/releases/download/v3.1.0/MecabUnidic3.1.0.ankiaddon",
            "package_type": "managed_mecab",
        })

    def test_managed_install_status_requires_marker_and_real_dictionary_files(self):
        original_dir = self.module._managed_mecab_dir
        original_path = self.module._plugin_state_path
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            support = root / "support"
            support.mkdir()
            for name in ("dicrc", "mecabrc", "sys.dic", "unk.dic", "matrix.bin", "char.bin", "model.bin"):
                (support / name).write_bytes(b"test")
            state = root / "install.json"
            state.write_text(json.dumps({"version": "3.1.0", "enabled": True}), encoding="utf-8")
            self.module._managed_mecab_dir = lambda: root
            self.module._plugin_state_path = lambda: state
            try:
                plugin = {"package_type": "managed_mecab", "version": "3.1.0"}
                self.assertTrue(self.module._installed_plugin(plugin))
                self.assertTrue(self.module._plugin_enabled(plugin))
                self.module._set_plugin_enabled(plugin, False)
                self.assertFalse(self.module._plugin_enabled(plugin))
                self.assertFalse(self.module._installed_plugin({
                    "package_type": "managed_mecab", "version": "9.9"
                }))
            finally:
                self.module._managed_mecab_dir = original_dir
                self.module._plugin_state_path = original_path

    def tearDown(self):
        sys.modules.pop("aqt.qt", None)
        sys.modules.pop("ui.settings.profiles", None)
        if self.previous_aqt is None:
            sys.modules.pop("aqt", None)
        else:
            sys.modules["aqt"] = self.previous_aqt

    def test_rejects_non_https_urls(self):
        with self.assertRaises(ValueError):
            self.module._validate_plugin({
                "id": "bad", "name": "Bad", "version": "1", 
                "source_url": "http://example.com/file", "package_type": "zip"
            })

    def test_requires_numeric_anki_id_for_ankiaddon(self):
        with self.assertRaises(ValueError):
            self.module._validate_plugin({
                "id": "bad", "name": "Bad", "version": "1",
                "source_url": "https://example.com/file.ankiaddon",
                "package_type": "ankiaddon"
            })

    def test_accepts_ankiaddon_manifest_entry(self):
        self.module._validate_plugin({
            "id": "mecab", "name": "MeCab", "version": "3.1.0",
            "source_url": "https://example.com/file.ankiaddon",
            "package_type": "ankiaddon", "anki_addon_id": "123456"
        })


if __name__ == "__main__":
    unittest.main()
