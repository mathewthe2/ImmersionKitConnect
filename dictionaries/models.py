from dataclasses import dataclass
from typing import Literal


@dataclass
class DictionarySource:
    id: int
    title: str
    type: Literal["zip", "folder"]
    path: str
    enabled: bool = True
    priority: int = 1000


@dataclass
class DictionaryEntry:
    term: str
    reading: str
    glosses: list[str]
    source: str