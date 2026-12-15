"""Minimal contract implemented by search engines."""
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass(frozen=True)
class Setting:
    key: str
    label: str
    kind: str = "text"  # text, password, checkbox, number, select
    default: Any = ""
    description: str = ""
    options: List[str] = field(default_factory=list)


@dataclass(frozen=True)
class Engine:
    id: str
    name: str
    description: str
    module: Any
    settings: List[Setting] = field(default_factory=list)
    enabled_by_default: bool = True

    def render(self, query, values):
        renderer = getattr(self.module, "render", None)
        if not callable(renderer):
            raise ValueError("Engine '{}' does not provide render(query, settings).".format(self.id))
        return renderer(str(query or "").strip(), values or {})

    def defaults(self):
        return {setting.key: setting.default for setting in self.settings}


def validate_engine_module(module):
    metadata = getattr(module, "ENGINE", None)
    if not isinstance(metadata, dict):
        raise ValueError("Search engine module must define an ENGINE dictionary.")
    for key in ("id", "name", "description"):
        if not isinstance(metadata.get(key), str) or not metadata[key].strip():
            raise ValueError("Engine metadata requires a non-empty '{}'.".format(key))
    engine_id = metadata["id"]
    if not engine_id.replace("_", "").replace("-", "").isalnum():
        raise ValueError("Engine id may contain only letters, numbers, '_' and '-'.")
    raw_settings = metadata.get("settings", [])
    if not isinstance(raw_settings, list):
        raise ValueError("Engine settings must be a list.")
    settings = []
    seen = set()
    for item in raw_settings:
        if not isinstance(item, dict):
            raise ValueError("Each engine setting must be an object.")
        key = item.get("key")
        kind = item.get("type", "text")
        if not isinstance(key, str) or not key.strip() or key in seen:
            raise ValueError("Engine setting keys must be unique non-empty strings.")
        if kind not in ("text", "password", "checkbox", "number", "select"):
            raise ValueError("Unsupported engine setting type: {}".format(kind))
        options = item.get("options", [])
        if kind == "select" and (
            not isinstance(options, list) or not options
            or any(not isinstance(option, str) for option in options)
        ):
            raise ValueError("Select settings require a non-empty list of string options.")
        default = item.get("default", False if kind == "checkbox" else "")
        if kind == "select" and default not in options:
            raise ValueError("Select setting default must be one of its options.")
        seen.add(key)
        settings.append(Setting(
            key=key,
            label=str(item.get("label") or key),
            kind=kind,
            default=default,
            description=str(item.get("description") or ""),
            options=list(options),
        ))
    if not callable(getattr(module, "render", None)):
        raise ValueError("Search engine module must define render(query, settings).")
    return Engine(
        id=engine_id,
        name=metadata["name"].strip(),
        description=str(metadata["description"]),
        module=module,
        settings=settings,
        enabled_by_default=bool(metadata.get("enabled_by_default", True)),
    )
