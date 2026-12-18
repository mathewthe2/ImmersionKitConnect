"""Paths for the independent full-text search index."""
from pathlib import Path

FULLTEXT_DATABASE_FILENAME = "fulltext.sqlite3"


def get_fulltext_database_path(profile_folder):
    """Return the full-text index path without reusing the dictionary DB."""
    return Path(profile_folder).expanduser().resolve() / "immersionkitconnect" / FULLTEXT_DATABASE_FILENAME
