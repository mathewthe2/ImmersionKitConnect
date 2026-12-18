import tempfile
import unittest
from pathlib import Path

from immersionkitconnect.database.paths import (
    get_database_path,
    get_fulltext_database_path,
    get_media_cache_dir,
    get_profile_data_dir,
)


class DatabasePathsTest(unittest.TestCase):
    def test_profile_data_paths(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            profile = Path(temp_dir) / "AnkiProfile"

            data_dir = get_profile_data_dir(profile)
            database_path = get_database_path(profile)
            fulltext_path = get_fulltext_database_path(profile)
            media_dir = get_media_cache_dir(profile)

            self.assertEqual(data_dir, profile.resolve() / "immersionkitconnect")
            self.assertEqual(database_path, data_dir / "dictionaries.sqlite3")
            self.assertEqual(fulltext_path, data_dir / "fulltext.sqlite3")
            self.assertNotEqual(database_path, fulltext_path)
            self.assertEqual(media_dir, data_dir / "media")


if __name__ == "__main__":
    unittest.main()
