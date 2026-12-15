"""Discover bundled, user-installed, and profile-configured search engines."""
import html
import importlib.util
import os
import re
import sys
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import quote, urlsplit

from .base import validate_engine_module


def _addon_root():
    return Path(__file__).resolve().parents[1]


def _profile_engine_dir():
    try:
        from aqt import mw
        return Path(mw.pm.profileFolder()) / "immersionkitconnect" / "search_engines"
    except (ImportError, AttributeError, RuntimeError):
        return None


def render_webpage_template(query, template):
    """Substitute the sole supported token ({q}) with a URL-encoded query."""
    template = str(template or "").strip()
    if not template:
        raise ValueError("Enter a URL template.")
    if "{q}" not in template:
        raise ValueError("The URL template must contain {q}.")
    if re.search(r"\{(?!q\})[^{}]*\}", template):
        raise ValueError("Only the {q} placeholder is supported.")
    url = template.replace("{q}", quote(str(query or "").strip(), safe=""))
    parsed = urlsplit(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("The URL template must produce a valid http or https URL.")
    escaped_url = html.escape(url, quote=True)
    return (
        '<div class="ik-webpage-search" style="height:100%;min-height:420px">'
        '<iframe src="{}" title="Webpage search results" '
        'style="width:100%;height:70vh;min-height:420px;border:0" '
        'referrerpolicy="no-referrer"></iframe>'
        '<p><a href="{}" target="_blank" rel="noopener noreferrer">'
        'Open search results in browser</a></p></div>'
    ).format(escaped_url, escaped_url)


def _configured_webpage_module(config):
    engine_id = str(config.get("id") or "").strip()
    name = str(config.get("name") or "").strip()
    template = str(config.get("url_template") or "").strip()

    def render(query, _settings):
        return render_webpage_template(query, template)

    return SimpleNamespace(
        ENGINE={
            "id": engine_id,
            "name": name,
            "description": "Search a website using a URL template.",
            "enabled_by_default": True,
        },
        render=render,
        IS_WEBPAGE=True,
    )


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

        # User-created webpage engines are stored in the active named settings
        # profile, not in a global add-on setting or the filesystem.
        try:
            from ..ui.settings.profiles import get_setting
            configured = get_setting("webpage_search_engines", [])
        except (ImportError, AttributeError, RuntimeError):
            configured = []
        if isinstance(configured, list):
            for item in configured:
                if not isinstance(item, dict):
                    continue
                try:
                    engine = validate_engine_module(_configured_webpage_module(item))
                    if engine.id not in self._engines:
                        self._engines[engine.id] = engine
                except Exception as error:
                    print("ImmersionKitConnect: could not load webpage engine: {}".format(error))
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
                if engine.id not in self._engines:
                    self._engines[engine.id] = engine
            except Exception as error:
                print("ImmersionKitConnect: could not load engine {}: {}".format(path.name, error))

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
