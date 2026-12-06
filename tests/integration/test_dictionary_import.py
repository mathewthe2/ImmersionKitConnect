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


class DictionaryBankImporterTest(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.archive_path = Path(self.temp_dir.name) / "banks.zip"

    def _write_archive(self, banks):
        with zipfile.ZipFile(self.archive_path, "w") as archive:
            archive.writestr("index.json", json.dumps({"title": "Test Banks"}))
            for name, entries in banks.items():
                archive.writestr(name, json.dumps(entries, ensure_ascii=False))

    def test_importer_parses_term_kanji_and_tag_banks(self):
        self._write_archive({
            "term_bank_1.json": [
                ["日本", "にほん", [], [], 0, ["Japan"]],
            ],
            "kanji_bank_1.json": [
                ["日", ["ニチ", "ジツ"], ["ひ", "-び"], ["grade:1"],
                 ["day", "sun"], {"frequency": 1}],
            ],
            "tag_bank_1.json": [
                ["grade:1", "index", 1, "常用漢字の教育学年", 0],
            ],
        })

        importer = DictionaryImporter()
        self.assertEqual(importer.get_dictionary_title(str(self.archive_path)), "Test Banks")

        terms = list(importer.iter_entries(str(self.archive_path)))
        kanji = list(importer.iter_kanji_entries(str(self.archive_path)))
        tags = list(importer.iter_tag_entries(str(self.archive_path)))

        self.assertEqual(len(terms), 1)
        self.assertEqual(terms[0]["term"], "日本")
        self.assertEqual(json.loads(terms[0]["definition_json"]), "Japan")

        self.assertEqual(len(kanji), 1)
        self.assertEqual(kanji[0]["character"], "日")
        self.assertEqual(json.loads(kanji[0]["onyomi_json"]), ["ニチ", "ジツ"])
        self.assertEqual(json.loads(kanji[0]["kunyomi_json"]), ["ひ", "-び"])
        self.assertEqual(json.loads(kanji[0]["tags_json"]), ["grade:1"])
        self.assertEqual(json.loads(kanji[0]["meanings_json"]), ["day", "sun"])
        self.assertEqual(json.loads(kanji[0]["stats_json"]), {"frequency": 1})

        self.assertEqual(tags, [{
            "name": "grade:1",
            "category": "index",
            "sort_order": 1,
            "notes": "常用漢字の教育学年",
            "score": 0.0,
        }])

    def test_pitch_meta_bank_parses_pitch_records_and_skips_other_metadata(self):
        self._write_archive({
            "term_meta_bank_1.json": [
                ["日本", "pitch", {
                    "reading": "にほん",
                    "pitches": [
                        {"position": 2, "tags": ["noun"], "nasal": [1]},
                        {"position": "LHHLL", "tags": ["common"]},
                    ],
                }],
                ["日本", "freq", {"value": 5}],
                ["invalid", "pitch", {"reading": "い", "pitches": [{"position": -1}]}],
            ],
        })
        entries = list(DictionaryImporter().iter_pitch_entries(str(self.archive_path)))
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["term"], "日本")
        self.assertEqual(entries[0]["reading"], "にほん")
        pitches = json.loads(entries[0]["pitches_json"])
        self.assertEqual(pitches[0]["position"], 2)
        self.assertEqual(pitches[0]["tags"], ["noun"])
        self.assertEqual(pitches[0]["nasal"], [1])
        self.assertEqual(pitches[1]["position"], "LHHLL")

    def test_kanji_only_archive_is_valid(self):
        self._write_archive({
            "kanji_bank_1.json": [
                ["語", ["ゴ"], ["かた.る"], [], ["word"], {}],
            ],
        })
        importer = DictionaryImporter()
        self.assertEqual(list(importer.iter_entries(str(self.archive_path))), [])
        self.assertEqual(len(list(importer.iter_kanji_entries(str(self.archive_path)))), 1)

    def test_tag_bank_skips_invalid_rows_and_normalizes_optional_numbers(self):
        self._write_archive({
            "tag_bank_1.json": [
                ["valid", "frequency", "not-a-number", None, "also-invalid"],
                ["", "frequency", 2, "", 1],
                ["missing-category"],
            ],
        })
        tags = list(DictionaryImporter().iter_tag_entries(str(self.archive_path)))
        self.assertEqual(tags, [{
            "name": "valid",
            "category": "frequency",
            "sort_order": None,
            "notes": "",
            "score": None,
        }])


class DictionaryBankDatabaseTest(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        initialize_database(self.db)
        self.repository = DictionaryRepository(self.db)
        self.service = DictionaryService(self.repository, DictionaryImporter())
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.addCleanup(self.db.close)

    def _archive(self, name, banks):
        path = Path(self.temp_dir.name) / name
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("index.json", '{"title":"Integrated Dictionary"}')
            for bank_name, entries in banks.items():
                archive.writestr(
                    bank_name,
                    json.dumps(entries, ensure_ascii=False),
                )
        return str(path)

    def test_import_persists_kanji_and_tag_records_and_resolves_metadata(self):
        path = self._archive("complete.zip", {
            "term_bank_1.json": [
                ["日本", "にほん", [], [], 0, ["Japan"]],
            ],
            "kanji_bank_1.json": [
                ["日", ["ニチ"], ["ひ"], ["grade:1", "freq:common"],
                 ["day", "sun"], {"frequency": 10}],
            ],
            "tag_bank_1.json": [
                ["grade:1", "index", 1, "常用漢字の学年", 0],
                ["freq:common", "frequency", 1, "Common character", -5],
            ],
        })

        result = self.service.import_zip(path)
        self.assertEqual(result["count"], 4)
        self.assertEqual(result["term_count"], 1)
        self.assertEqual(result["kanji_count"], 1)
        self.assertEqual(result["tag_count"], 2)
        self.assertFalse(result["already_installed"])

        kanji = self.service.lookup_kanji("日")
        self.assertEqual(len(kanji), 1)
        self.assertEqual(kanji[0]["character"], "日")
        self.assertEqual(kanji[0]["onyomi"], ["ニチ"])
        self.assertEqual(kanji[0]["kunyomi"], ["ひ"])
        self.assertEqual(kanji[0]["meanings"], ["day", "sun"])
        self.assertEqual(kanji[0]["stats"], {"frequency": 10})
        self.assertEqual(kanji[0]["source"], "Integrated Dictionary")
        self.assertEqual(
            {item["name"] for item in kanji[0]["tag_metadata"]},
            {"grade:1", "freq:common"},
        )
        self.assertEqual(len(self.service.lookup_tags(["grade:1"])), 1)
        self.assertEqual(self.repository.get_source_entry_count(result["source_id"]), 4)

        # Existing term lookup remains intact.
        self.assertEqual(self.service.lookup("日本")[0][0], "日本")

    def test_kanji_and_tag_only_archive_imports(self):
        path = self._archive("kanji-only.zip", {
            "kanji_bank_1.json": [
                ["語", ["ゴ"], ["かた.る"], ["grade:2"], ["word"], []],
            ],
            "tag_bank_1.json": [
                ["grade:2", "index", 2, "Second grade", 0],
            ],
        })
        result = self.service.import_zip(path)
        self.assertEqual(result["term_count"], 0)
        self.assertEqual(result["kanji_count"], 1)
        self.assertEqual(result["tag_count"], 1)
        self.assertEqual(self.service.lookup_kanji("語")[0]["meanings"], ["word"])

    def test_reimport_reports_total_bank_record_count(self):
        path = self._archive("reimport.zip", {
            "kanji_bank_1.json": [
                ["山", ["サン"], ["やま"], [], ["mountain"], []],
            ],
            "tag_bank_1.json": [
                ["common", "frequency", 1, "", 0],
            ],
        })
        first = self.service.import_zip(path)
        second = self.service.import_zip(path)
        self.assertFalse(first["already_installed"])
        self.assertTrue(second["already_installed"])
        self.assertEqual(second["count"], 2)

    def test_pitch_only_archive_imports_and_resolves_tag_bank_metadata(self):
        path = self._archive("pitch-only.zip", {
            "term_meta_bank_1.json": [
                ["日本", "pitch", {
                    "reading": "にほん",
                    "pitches": [
                        {"position": 2, "tags": ["noun"]},
                        {"position": 0, "tags": ["common"]},
                    ],
                }],
            ],
            "tag_bank_1.json": [
                ["noun", "partOfSpeech", 1, "名詞", 0],
                ["common", "popular", 2, "Common usage", 0],
            ],
        })
        imported = self.service.import_zip(path)
        self.assertEqual(imported["pitch_count"], 1)
        self.assertEqual(imported["tag_count"], 2)
        self.assertEqual(imported["count"], 3)

        accents = self.service.lookup_pitch_accents("日本")
        self.assertEqual(len(accents), 1)
        self.assertEqual(accents[0]["term"], "日本")
        self.assertEqual(accents[0]["reading"], "にほん")
        self.assertEqual([p["position"] for p in accents[0]["pitches"]], [2, 0])
        self.assertEqual(accents[0]["tag_metadata"]["noun"]["notes"], "名詞")
        self.assertEqual(
            self.repository.get_source_entry_count(imported["source_id"]), 3
        )

    def test_schema_upgrade_adds_new_tables_to_existing_database(self):
        legacy = sqlite3.connect(":memory:")
        legacy.execute("""
            CREATE TABLE source (
                id INTEGER PRIMARY KEY, title TEXT NOT NULL, type TEXT NOT NULL,
                path TEXT NOT NULL, enabled INTEGER NOT NULL DEFAULT 1,
                priority INTEGER NOT NULL DEFAULT 1000, added_at REAL NOT NULL
            )
        """)
        legacy.execute("""
            CREATE TABLE term (
                id INTEGER PRIMARY KEY, term TEXT NOT NULL, reading TEXT,
                definition_json TEXT NOT NULL, source_id INTEGER NOT NULL
            )
        """)
        initialize_database(legacy)
        tables = {
            row[0] for row in legacy.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        self.assertIn("kanji", tables)
        self.assertIn("tag", tables)
        self.assertIn("pitch_accent", tables)
        legacy.close()

    def test_archive_without_supported_banks_rolls_back_source(self):
        path = self._archive("empty.zip", {})
        with self.assertRaisesRegex(ValueError, "No term_bank"):
            self.service.import_zip(path)
        self.assertEqual(self.repository.get_all(), [])


    def test_remove_dictionary_deletes_all_bank_records(self):
        path = self._archive("removable.zip", {
            "term_bank_1.json": [
                ["日本", "にほん", [], [], 0, ["Japan"]],
            ],
            "kanji_bank_1.json": [
                ["日", ["ニチ"], ["ひ"], ["grade:1"], ["day"], {}],
            ],
            "term_meta_bank_1.json": [
                ["日本", "pitch", {"reading": "にほん", "pitches": [{"position": 2, "tags": ["noun"]}]}],
            ],
            "tag_bank_1.json": [
                ["grade:1", "index", 1, "First grade", 0],
            ],
        })
        imported = self.service.import_zip(path)
        source_id = imported["source_id"]

        self.assertEqual(len(self.service.lookup("日本")), 1)
        self.assertEqual(len(self.service.lookup_kanji("日")), 1)
        self.assertEqual(len(self.service.lookup_tags(["grade:1"])), 1)
        self.assertEqual(len(self.service.lookup_pitch_accents("日本")), 1)

        self.assertTrue(self.service.remove_dictionary(source_id))
        self.assertFalse(self.service.remove_dictionary(source_id))
        self.assertEqual(self.repository.get_all(), [])
        self.assertEqual(self.service.lookup("日本"), [])
        self.assertEqual(self.service.lookup_kanji("日"), [])
        self.assertEqual(self.service.lookup_tags(["grade:1"]), [])
        self.assertEqual(self.service.lookup_pitch_accents("日本"), [])

        for table in ("term", "kanji", "tag", "pitch_accent"):
            count = self.db.execute(
                "SELECT COUNT(*) FROM {} WHERE source_id = ?".format(table),
                (source_id,),
            ).fetchone()[0]
            self.assertEqual(count, 0, table)


if __name__ == "__main__":
    unittest.main()
