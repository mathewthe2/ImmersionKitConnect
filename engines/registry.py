"""Discover bundled and user-installed custom lookup engines."""
import importlib.util
import os
import re
import sys
from pathlib import Path

from .base import validate_engine_module


def _addon_root():
    return Path(__file__).resolve().parents[1]


def _profile_engine_dir():
    try:
        from aqt import mw
        return Path(mw.pm.profileFolder()) / "immersionkitconnect" / "search_engines"
    except (ImportError, AttributeError, RuntimeError):
        return None


class EngineRegistry:
    def __init__(self):
        self._engines = {}
        self.discover()

    def discover(self):
        self._engines.clear()
        bundled = _addon_root() / "search_engines"
        self._load_directory(bundled, "immersionkitconnect_search_engine")
        user_dir = _profile_engine_dir()
        if user_dir is not None:
            self._load_directory(user_dir, "immersionkitconnect_user_engine")
        return self.list()

    def _load_directory(self, directory, namespace):
        if not directory.is_dir():
            return
        for path in sorted(directory.glob("*.py")):
            if path.name.startswith("_") or path.stem == "__init__":
                continue
            module_name = "{}_{}".format(namespace, re.sub(r"\W", "_", path.stem))
            try:
                spec = importlib.util.spec_from_file_location(module_name, str(path))
                if spec is None or spec.loader is None:
                    continue
                module = importlib.util.module_from_spec(spec)
                sys.modules[module_name] = module
                spec.loader.exec_module(module)
                engine = validate_engine_module(module)
                # A user-installed engine can override a bundled implementation
                # only by using a distinct ID; duplicate IDs are ignored.
                if engine.id not in self._engines:
                    self._engines[engine.id] = engine
            except Exception as error:
                print("ImmersionKitConnect: could not load engine {}: {}".format(path.name, error))
        return

    def list(self):
        return list(self._engines.values())

    def get(self, engine_id):
        return self._engines.get(str(engine_id or ""))


_registry = None


def get_engine_registry(refresh=False):
    global _registry
    if _registry is None or refresh:
        _registry = EngineRegistry()
    return _registry
