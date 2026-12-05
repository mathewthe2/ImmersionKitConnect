# -*- coding: utf-8 -*-
"""Language-specific deinflection providers.

Each provider accepts a surface form and returns an ordered iterable of
possible dictionary forms. Adding a language does not require changing lookup.
"""

from . import en, ja, ko

DEFAULT_LANGUAGE = "ja"
SUPPORTED_LANGUAGES = (
    ("ja", "Japanese"),
    ("en", "English"),
    ("ko", "Korean"),
)

_DEFAULT_PROVIDERS = {
    "ja": ja.candidates,
    "en": en.candidates,
    "ko": ko.candidates,
}


class LanguageDeinflector:
    """Dispatch candidate generation to independently testable providers."""

    def __init__(self, providers=None, candidate_limit=120):
        self._providers = dict(_DEFAULT_PROVIDERS)
        if providers:
            self._providers.update(providers)
        self.candidate_limit = max(1, int(candidate_limit))

    @staticmethod
    def normalize_language(language):
        return str(language or "").strip().lower().replace("_", "-").split("-", 1)[0]

    def register(self, language, provider):
        code = self.normalize_language(language)
        if not code:
            raise ValueError("A language code is required.")
        if not callable(provider):
            raise TypeError("A deinflection provider must be callable.")
        self._providers[code] = provider

    def candidate_forms(self, language, surface):
        value = str(surface or "").strip()
        if not value:
            return []

        code = self.normalize_language(language or DEFAULT_LANGUAGE)
        provider = self._providers.get(code)
        if provider is None:
            return [value]

        forms = [value]
        seen = {value}
        for form in provider(value):
            form = str(form or "").strip()
            if not form or form in seen:
                continue
            seen.add(form)
            forms.append(form)
            if len(forms) >= self.candidate_limit:
                break
        return forms


_default_deinflector = LanguageDeinflector()


def candidate_forms(language, surface):
    return _default_deinflector.candidate_forms(language, surface)


def register_provider(language, provider):
    _default_deinflector.register(language, provider)
