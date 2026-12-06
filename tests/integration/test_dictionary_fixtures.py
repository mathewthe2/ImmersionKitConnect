import json
import sqlite3
import tempfile
import unittest
import zipfile
from pathlib import Path

from immersionkitconnect.database.schema import initialize_database
from immersionkitconnect.dictionaries.importer import DictionaryImporter
from immersionkitconnect.dictionaries.repository import DictionaryRepository
from immersionkitconnect.dictionaries.service import DictionaryService

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "dictionaries"


class DictionaryFixtureTests(unittest.TestCase):
    def test_valid_fixture_contains_supported_bank_families(self):
        fixture = FIXTURES / "valid-dictionary1"
        index = json.loads((fixture / "index.json").read_text(encoding="utf-8"))
        self.assertEqual(index["format"], 3)
        for name in ("term_bank_1.json", "kanji_bank_1.json",
                     "tag_bank_1.json", "term_meta_bank_1.json"):
            with self.subTest(bank=name):
                self.assertIsInstance(json.loads((fixture / name).read_text(encoding="utf-8")), list)

    def test_invalid_fixtures_retain_malformed_json_bank_shapes(self):
        invalid = FIXTURES / "invalid-dictionary1"
        self.assertEqual(json.loads((invalid / "index.json").read_text())["format"], 0)
        self.assertEqual(json.loads((FIXTURES / "invalid-dictionary2/kanji_bank_1.json").read_text()), [[]])
        self.assertEqual(json.loads((FIXTURES / "invalid-dictionary3/kanji_meta_bank_1.json").read_text()), {})
        self.assertIsInstance(json.loads((FIXTURES / "invalid-dictionary4/tag_bank_1.json").read_text())[0][0], dict)


class DictionaryFixtureImportTests(unittest.TestCase):
    def test_fixture_imports_into_database_and_supports_lookup(self):
        fixture = FIXTURES / "valid-dictionary1"
        with tempfile.TemporaryDirectory() as temp:
            archive_path = Path(temp) / "yomichan-fixture.zip"
            with zipfile.ZipFile(archive_path, "w") as archive:
                for path in fixture.glob("*.json"):
                    archive.write(path, path.name)

            db = sqlite3.connect(":memory:")
            try:
                initialize_database(db)
                repository = DictionaryRepository(db)
                service = DictionaryService(repository, DictionaryImporter())
                result = service.import_zip(str(archive_path))
                self.assertGreater(result["term_count"], 0)
                self.assertGreater(result["kanji_count"], 0)
                self.assertGreater(result["tag_count"], 0)
                self.assertGreater(result["pitch_count"], 0)
                self.assertTrue(service.lookup("打"))
                self.assertTrue(service.lookup_kanji("打"))
                self.assertTrue(service.lookup_pitch_accents("打ち込む"))
            finally:
                db.close()


if __name__ == "__main__":
    unittest.main()
