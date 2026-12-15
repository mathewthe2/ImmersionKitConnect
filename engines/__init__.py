"""Custom lookup engine registry and plugin contract.

Engines are trusted Python modules shipped with the add-on or installed in the
profile's custom_engines directory. Each engine module exports ENGINE metadata
and a render(query, settings) function returning an HTML fragment.
"""
from .registry import EngineRegistry, get_engine_registry

__all__ = ["EngineRegistry", "get_engine_registry"]
