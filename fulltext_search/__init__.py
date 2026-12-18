"""Local SQLite FTS5 sentence search prototype."""
from .database import FullTextDatabase
from .service import FullTextSearchService

__all__ = ["FullTextDatabase", "FullTextSearchService"]
