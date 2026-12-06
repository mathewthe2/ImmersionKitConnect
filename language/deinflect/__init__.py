# -*- coding: utf-8 -*-
"""Language-specific deinflection providers and search seed selection.

Each provider accepts a surface form and returns an ordered iterable of
possible dictionary forms. Search seed selection trims pasted or selected
phrases to the longest token in the selected language before deinflection.
"""

import re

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

_WORD_RE = {
    "ja": re.compile(
        r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff"
        r"\uf900-\ufaff\U00020000-\U0002ebef]+"
    ),
    "ko": re.compile(
        r"[\u1100-\u11ff\u3130-\u318f\ua960-\ua97f"
        r"\uac00-\ud7a3\ud7b0-\ud7ff]+"
    ),
}


def _pick_script_word(language, text):
    pattern = _WORD_RE.get(language)
    if pattern is None:
        return ""
    words = [match.group(0) for match in pattern.finditer(text or "")]
    if not words:
        return ""
    return max(words, key=len)


def pick_seed(language, text):
    """Choose the longest searchable token from text for a language."""
    value = str(text or "").strip()
    if not value:
        return ""

    code = LanguageDeinflector.normalize_language(language or DEFAULT_LANGUAGE)
    if code == "en":
        return en.pick_word(value) or value
    if code in _WORD_RE:
        return _pick_script_word(code, value)
    return value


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
        value = pick_seed(code, value)
        if not value:
            return []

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
