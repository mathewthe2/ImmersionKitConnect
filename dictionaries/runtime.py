from pathlib import Path

from ..database.connection import connect
from ..database.paths import get_database_path
from ..database.schema import initialize_database
from .importer import DictionaryImporter
from .repository import DictionaryRepository
from .service import DictionaryService


_db = None
_service = None
_profile_path = None


def create_dictionary_runtime(profile_folder):
    """Create an independent database connection and dictionary service."""
    database_path = get_database_path(profile_folder)
    db = connect(str(database_path))
    initialize_database(db)

    repository = DictionaryRepository(db)
    service = DictionaryService(repository, DictionaryImporter())

    return db, service


def get_dictionary_service():
    """Return the cached service for the currently active Anki profile."""
    global _db, _service, _profile_path

    from aqt import mw

    if mw is None or mw.pm is None:
        raise RuntimeError("An Anki profile must be open first.")

    profile_folder = Path(mw.pm.profileFolder()).expanduser().resolve()

    if _service is not None and _profile_path == profile_folder:
        from ..ui.settings.preferences import sync_dictionary_preferences
        sync_dictionary_preferences(_service)
        return _service

    close_dictionary_runtime()

    _db, _service = create_dictionary_runtime(profile_folder)
    _profile_path = profile_folder

    from ..ui.settings.preferences import sync_dictionary_preferences
    sync_dictionary_preferences(_service)
    return _service


def close_dictionary_runtime():
    """Close the cached connection, primarily when changing profiles."""
    global _db, _service, _profile_path

    if _db is not None:
        _db.close()

    _db = None
    _service = None
    _profile_path = None
