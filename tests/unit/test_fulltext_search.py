import json
import tempfile
import unittest
from pathlib import Path

from immersionkitconnect.fulltext_search.database import FullTextDatabase
from immersionkitconnect.fulltext_search.service import FullTextSearchService
from immersionkitconnect.fulltext_search.tokenizers import TokenizerRegistry, WhitespaceTokenizer


class _FakeJapaneseTokenizer:
    def tokenize(self, text):
        # Deterministic morphology stand-in for tests; live Japanese uses MeCab.
        mapping = {
            "私は猫が好きです": ["私", "は", "猫", "が", "好き", "です"],
            "猫が好き": ["猫", "が", "好き"],
            "猫": ["猫"],
        }
        return mapping.get(text, [text])


class FullTextSearchTest(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db = FullTextDatabase(Path(self.temp_dir.name) / "fulltext.sqlite3")
        registry = TokenizerRegistry({"ja": _FakeJapaneseTokenizer(), "ko": WhitespaceTokenizer()})
        self.service = FullTextSearchService(self.db, registry)

    def tearDown(self):
        self.service.close()
        self.temp_dir.cleanup()

    def test_japanese_token_search_returns_matching_sentences(self):
        self.service.index_sentence(language="ja", external_id="ja-1", sentence="私は猫が好きです", translation="I like cats", deck_name="Demo")
        results = self.service.search("ja", "猫")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["sentence"], "私は猫が好きです")

    def test_korean_search_is_language_scoped(self):
        self.service.index_sentence(language="ko", external_id="ko-1", sentence="저는 고양이를 좋아합니다", translation="I like cats")
        self.service.index_sentence(language="ja", external_id="ja-2", sentence="猫が好き", translation="I like cats")
        self.assertEqual(len(self.service.search("ko", "고양이를")), 1)
        self.assertEqual(self.service.search("ja", "고양이를"), [])

    def test_upsert_updates_existing_external_id(self):
        self.service.index_sentence(language="ko", external_id="same", sentence="저는 고양이를 좋아합니다")
        self.service.index_sentence(language="ko", external_id="same", sentence="저는 강아지를 좋아합니다")
        self.assertEqual(self.service.search("ko", "고양이를"), [])
        self.assertEqual(len(self.service.search("ko", "강아지를")), 1)

    def test_search_supports_pagination(self):
        for index in range(3):
            self.service.index_sentence(language="ko", external_id=str(index), sentence="오늘은 날씨가 좋습니다")
        self.assertEqual(len(self.service.search("ko", "날씨가", limit=2)), 2)
        self.assertEqual(len(self.service.search("ko", "날씨가", limit=2, offset=2)), 1)

    def test_database_uses_separate_file_and_fts5(self):
        self.assertEqual(self.db.path.name, "fulltext.sqlite3")
        tables = {row[0] for row in self.db.connection.execute("SELECT name FROM sqlite_master")}
        self.assertIn("sentence_fts", tables)
        self.assertIn("sentence", tables)


if __name__ == "__main__":
    unittest.main()
