import sqlite3
import unittest

from immersionkitconnect.database.schema import initialize_database
from immersionkitconnect.dictionaries.repository import DictionaryRepository
from immersionkitconnect.dictionaries.service import DictionaryService
from immersionkitconnect.language.deinflect import (
    LanguageDeinflector,
    candidate_forms,
    pick_seed,
)


class LanguageDeinflectionTest(unittest.TestCase):
    def test_japanese_candidates_include_dictionary_form(self):
        forms = candidate_forms("ja", "食べました")
        self.assertEqual(forms[0], "食べました")
        self.assertIn("食べる", forms)

    def test_english_irregular_form_includes_lemma(self):
        self.assertEqual(candidate_forms("en", "went")[0], "went")
        self.assertIn("go", candidate_forms("en", "went"))

    def test_english_irregular_noun_uses_bundled_map(self):
        self.assertIn("child", candidate_forms("en", "children"))

    def test_english_regular_form_includes_lemma(self):
        self.assertIn("study", candidate_forms("en", "studied"))

    def test_korean_candidates_include_dictionary_form(self):
        forms = candidate_forms("ko", "먹어요")
        self.assertEqual(forms[0], "먹어요")
        self.assertIn("먹다", forms)

    def test_language_region_is_normalized(self):
        self.assertIn("go", candidate_forms("en-US", "went"))

    def test_unknown_language_only_returns_surface(self):
        self.assertEqual(candidate_forms("xx", "surface"), ["surface"])

    def test_provider_can_be_registered(self):
        deinflector = LanguageDeinflector(
            providers={"test": lambda value: [value + "-lemma"]}
        )
        self.assertEqual(
            deinflector.candidate_forms("test", "form"),
            ["form", "form-lemma"],
        )

    def test_surface_is_first_and_candidates_are_deduplicated(self):
        deinflector = LanguageDeinflector(
            providers={"test": lambda value: [value, "base", "base", "other"]}
        )
        self.assertEqual(
            deinflector.candidate_forms("test", "surface"),
            ["surface", "base", "other"],
        )

    def test_pick_seed_chooses_longest_japanese_token(self):
        self.assertEqual(pick_seed("ja", "短い 食べました 長"), "食べました")

    def test_pick_seed_chooses_longest_korean_token(self):
        self.assertEqual(pick_seed("ko", "짧은 긴단어"), "긴단어")

    def test_candidate_forms_deinflect_longest_korean_token(self):
        self.assertEqual(candidate_forms("ko", "짧은 먹어요")[0], "먹어요")
        self.assertIn("먹다", candidate_forms("ko", "짧은 먹어요"))


class DictionaryLookupDeinflectionIntegrationTest(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        initialize_database(self.db)
        self.repository = DictionaryRepository(self.db)
        self.source_id = self.repository.create_source("test", "/test.zip")
        self.repository.insert_entries(
            self.source_id,
            [
                {"term": "食べる", "reading": "たべる", "definition_json": "[]"},
                {"term": "図書館", "reading": "としょかん", "definition_json": "[]"},
                {"term": "図", "reading": "ず", "definition_json": "[]"},
                {"term": "go", "reading": "", "definition_json": "[]"},
                {"term": "child", "reading": "", "definition_json": "[]"},
                {"term": "먹다", "reading": "", "definition_json": "[]"},
            ],
        )
        self.repository.commit()
        self.service = DictionaryService(self.repository, object())

    def tearDown(self):
        self.db.close()

    def test_japanese_lookup(self):
        results = self.service.lookup("食べました", language="ja")
        self.assertTrue(results)
        self.assertEqual(results[0][0], "食べる")

    def test_english_irregular_lookup(self):
        results = self.service.lookup("went", language="en")
        self.assertTrue(results)
        self.assertEqual(results[0][0], "go")

    def test_english_plural_lookup(self):
        results = self.service.lookup("children", language="en")
        self.assertTrue(results)
        self.assertEqual(results[0][0], "child")

    def test_korean_lookup(self):
        results = self.service.lookup("먹어요", language="ko")
        self.assertTrue(results)
        self.assertEqual(results[0][0], "먹다")

    def test_lookup_uses_longest_korean_token_from_phrase(self):
        results = self.service.lookup("짧은 먹어요", language="ko")
        self.assertTrue(results)
        self.assertEqual(results[0][0], "먹다")

    def test_japanese_lookup_uses_longest_prefix_from_first_character(self):
        results = self.service.lookup("図書館へ行った", language="ja")
        self.assertEqual([result[0] for result in results], ["図書館", "図"])

    def test_japanese_lookup_does_not_skip_ahead_to_a_later_dictionary_term(self):
        # 図書館 exists in the fixture, but it must not be returned when the
        # selected text starts with unrelated characters.
        results = self.service.lookup("昨日図書館へ行った", language="ja")
        self.assertEqual(results, [])

    def test_existing_lookup_defaults_to_japanese(self):
        results = self.service.lookup("食べました")
        self.assertTrue(results)
        self.assertEqual(results[0][0], "食べる")

    def test_lookup_all_includes_korean_dictionary_without_language_selection(self):
        results = self.service.lookup_all("먹어요")
        self.assertTrue(results)
        self.assertEqual(results[0][0], "먹다")

    def test_lookup_all_includes_japanese_dictionary_without_language_selection(self):
        results = self.service.lookup_all("食べました")
        self.assertTrue(results)
        self.assertEqual(results[0][0], "食べる")

    def test_lookup_all_aggregates_matches_from_multiple_installed_dictionaries(self):
        second_source = self.repository.create_source("second", "/second.zip")
        self.repository.insert_entries(
            second_source,
            [{"term": "食べる", "reading": "たべる", "definition_json": "[\"second\"]"}],
        )
        self.repository.commit()

        results = self.service.lookup_all("食べました")
        self.assertEqual([row[3] for row in results], ["test", "second"])

    def test_dictionary_priority_precedes_candidate_match_position(self):
        second_source = self.repository.create_source("second", "/second.zip")
        self.repository.insert_entries(
            second_source,
            [{"term": "食べました", "reading": "", "definition_json": "[]"}],
        )
        self.repository.db.execute(
            "UPDATE source SET priority = 0 WHERE id = ?", (self.source_id,)
        )
        self.repository.db.execute(
            "UPDATE source SET priority = 1 WHERE id = ?", (second_source,)
        )
        self.repository.commit()

        results = self.service.lookup_all("食べました")
        self.assertEqual([row[3] for row in results[:2]], ["test", "second"])


if __name__ == "__main__":
    unittest.main()
