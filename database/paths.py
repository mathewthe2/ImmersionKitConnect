from pathlib import Path


APP_DATA_DIRECTORY = "immersionkitconnect"
DATABASE_FILENAME = "dictionaries.sqlite3"
FULLTEXT_DATABASE_FILENAME = "fulltext.sqlite3"
MEDIA_DIRECTORY = "media"


def get_profile_data_dir(profile_folder):
    """Return the persistent add-on data directory for an Anki profile."""
    return Path(profile_folder).expanduser().resolve() / APP_DATA_DIRECTORY


def get_database_path(profile_folder):
    return get_profile_data_dir(profile_folder) / DATABASE_FILENAME


def get_fulltext_database_path(profile_folder):
    """Return the independent full-text database path for an Anki profile."""
    return get_profile_data_dir(profile_folder) / FULLTEXT_DATABASE_FILENAME


def get_media_cache_dir(profile_folder):
    return get_profile_data_dir(profile_folder) / MEDIA_DIRECTORY
