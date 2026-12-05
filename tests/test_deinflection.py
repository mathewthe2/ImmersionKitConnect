import unittest

from immersionkitconnect.language.deinflect import (
    LanguageDeinflector,
    candidate_forms,
)
from immersionkitconnect.dictionaries.service import DictionaryService


class LanguageDeinflectionTest(unittest.TestCase):
    def test_japanese_candidates_include_dictionary_form(self):
        forms = candidate_forms("ja", "食べました")
        self.assertEqual(forms[0], "食べました")
        self.assertIn("食べる", forms)

    def test_english_irregular_form_includes_lemma(self):
        forms = candidate_forms("en", "went")
        self.assertEqual(forms[0], "went")
        self.assertIn("go", forms)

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


class DictionaryLookupDeinflectionIntegrationTest(unittest.TestCase):
    def test_service_passes_language_candidates_to_repository(self):
        class FakeRepository:
            def __init__(self):
                self.searched = None

            def lookup_many(self, candidates):
                self.searched = candidates
                return [("食べる", "たべる", "{}", "test")]

        repository = FakeRepository()
        service = DictionaryService(repository, object())
        results = service.lookup("食べました", language="ja")

        self.assertIn("食べる", repository.searched)
        self.assertEqual(results[0][0], "食べる")

    def test_existing_lookup_call_defaults_to_japanese(self):
        class FakeRepository:
            def __init__(self):
                self.searched = None

            def lookup_many(self, candidates):
                self.searched = candidates
                return []

        repository = FakeRepository()
        DictionaryService(repository, object()).lookup("食べました")
        self.assertIn("食べる", repository.searched)


if __name__ == "__main__":
    unittest.main()
