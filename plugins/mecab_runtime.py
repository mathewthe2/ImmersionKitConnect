"""Runtime adapter for the managed MeCab UniDic resources."""
import os
import subprocess
import sys
from pathlib import Path

from .settings.plugins import _managed_mecab_dir, _plugin_enabled


class MecabController:
    """Small compatibility adapter exposing the mecabCmd expected by morph_util."""

    def __init__(self):
        self.mecab = None
        self.mecabCmd = []

    def setup(self):
        plugin = {"id": "mecab-unidic", "version": "3.1.0", "package_type": "managed_mecab"}
        if not _plugin_enabled(plugin):
            raise RuntimeError("MeCab UniDic is not installed or is disabled in IK Connect settings.")
        support = _managed_mecab_dir() / "support"
        if sys.platform.startswith("win"):
            binary = support / "mecab.exe"
        elif sys.platform.startswith("darwin"):
            binary = support / "mecab"
        else:
            binary = support / "mecab.lin"
        if not binary.is_file():
            raise RuntimeError("The MeCab executable for this platform is missing: {}".format(binary.name))
        if not sys.platform.startswith("win"):
            try:
                binary.chmod(binary.stat().st_mode | 0o111)
            except OSError:
                pass
        self.mecabCmd = [
            str(binary),
            "--node-format=%m[%f[10]] ",
            "--eos-format=\\n",
            "--unk-format=%m[] ",
            "-d", str(support),
            "-r", str(support / "mecabrc"),
        ]
        # The original add-on uses these variables for its bundled shared library.
        os.environ["DYLD_LIBRARY_PATH"] = str(support)
        os.environ["LD_LIBRARY_PATH"] = str(support)
        return self.mecabCmd

    def ensureOpen(self):
        if self.mecab is None:
            command = self.setup()
            startupinfo = None
            if sys.platform.startswith("win") and hasattr(subprocess, "STARTUPINFO"):
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= getattr(subprocess, "STARTF_USESHOWWINDOW", 1)
            self.mecab = subprocess.Popen(
                command, bufsize=-1, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, startupinfo=startupinfo,
            )
        return self.mecab

    def close(self):
        process = self.mecab
        self.mecab = None
        if process is not None:
            try:
                process.stdin.close()
            except Exception:
                pass
            process.terminate()


def get_mecab_controller():
    return MecabController()