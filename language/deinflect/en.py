# -*- coding: utf-8 -*-
"""
English deinflection using lightweight morphology and bundled irregular forms.

The mapping data is JSON stored in en_rules.py. The legacy filename is retained
for compatibility with existing installations that may add en_rules.json.
"""

import json
import os
import re

WORD_RE_PHRASE = re.compile(r"[A-Za-z][A-Za-z\\-']*(?:\\s+[A-Za-z][A-Za-z\\-']*)*")


def pick_word(text):
    normalized = re.sub(r"\\s+", " ", (text or "").strip())
    match = WORD_RE_PHRASE.search(normalized)
    if not match:
        return ""
    return match.group(0).strip(".,;:!?()[]{}\\\"“”‘’")


IRREGULAR = {
    "am": "be", "is": "be", "are": "be", "was": "be", "were": "be",
    "been": "be", "being": "be", "has": "have", "had": "have",
    "having": "have", "does": "do", "did": "do", "done": "do",
    "doing": "do", "went": "go", "gone": "go", "goes": "go",
    "going": "go", "came": "come", "comes": "come", "coming": "come",
    "got": "get", "gets": "get", "getting": "get", "took": "take",
    "taken": "take", "takes": "take", "taking": "take", "made": "make",
    "makes": "make", "making": "make", "said": "say", "says": "say",
    "saying": "say", "saw": "see", "seen": "see", "sees": "see",
    "seeing": "see", "ran": "run", "run": "run", "runs": "run",
    "running": "run", "won": "win", "wins": "win", "winning": "win",
    "wrote": "write", "written": "write", "writes": "write",
    "writing": "write", "drove": "drive", "driven": "drive",
    "drives": "drive", "driving": "drive", "bought": "buy",
    "buys": "buy", "buying": "buy", "brought": "bring",
    "brings": "bring", "bringing": "bring", "thought": "think",
    "thinks": "think", "thinking": "think", "taught": "teach",
    "teaches": "teach", "teaching": "teach", "told": "tell",
    "tells": "tell", "telling": "tell", "left": "leave",
    "leaves": "leave", "leaving": "leave", "kept": "keep",
    "keeps": "keep", "keeping": "keep", "held": "hold",
    "holds": "hold", "holding": "hold", "found": "find",
    "finds": "find", "finding": "find", "sent": "send",
    "sends": "send", "sending": "send", "paid": "pay",
    "pays": "pay", "paying": "pay", "put": "put", "puts": "put",
    "putting": "put", "set": "set", "sets": "set",
    "setting": "set", "built": "build", "builds": "build",
    "building": "build", "felt": "feel", "feels": "feel",
    "feeling": "feel", "heard": "hear", "hears": "hear",
    "hearing": "hear", "slept": "sleep", "sleeps": "sleep",
    "sleeping": "sleep", "sat": "sit", "sitting": "sit",
    "stood": "stand", "standing": "stand", "better": "good",
    "best": "good", "worse": "bad", "worst": "bad",
}

VES_SPECIAL = {
    "knives": "knife", "leaves": "leaf", "wolves": "wolf",
    "wives": "wife", "shelves": "shelf", "calves": "calf",
    "halves": "half", "lives": "life",
}

_RULES_PATH = os.path.join(os.path.dirname(__file__), "en_rules.json")
_BUNDLED_RULES_PATH = os.path.join(os.path.dirname(__file__), "en_rules.py")
_CACHE = {"mtime": None, "pairs": None}

_LANG_IRREGULAR_PATH = os.path.join(
    os.path.dirname(__file__), "..", "language", "languages", "en",
    "irregular-verbs.json",
)
_LANG_IRREGULAR = {}


def _load_lang_irregular():
    if _LANG_IRREGULAR or not os.path.isfile(_LANG_IRREGULAR_PATH):
        return
    try:
        with open(_LANG_IRREGULAR_PATH, "r", encoding="utf-8") as stream:
            data = json.load(stream)
        mappings = {}
        for base, forms in data.items():
            for pair in forms:
                for form in pair:
                    if isinstance(form, str) and form != base:
                        mappings.setdefault(form.lower(), base.lower())
        _LANG_IRREGULAR.update(mappings)
    except (OSError, ValueError, TypeError):
        return


def _load_pairs_from_path(path):
    try:
        with open(path, "r", encoding="utf-8") as stream:
            data = json.load(stream)
    except (OSError, ValueError):
        return []

    pairs = []
    if isinstance(data, dict):
        mapping = data.get("map", {})
        if isinstance(mapping, dict):
            pairs.extend(
                (form.lower(), lemma.lower())
                for form, lemma in mapping.items()
                if isinstance(form, str) and isinstance(lemma, str)
            )
        rules = data.get("rules", [])
        if isinstance(rules, list):
            for rule in rules:
                if isinstance(rule, dict):
                    form, lemma = rule.get("from"), rule.get("to")
                elif isinstance(rule, (list, tuple)) and len(rule) >= 2:
                    form, lemma = rule[:2]
                else:
                    continue
                if isinstance(form, str) and isinstance(lemma, str):
                    pairs.append((form.lower(), lemma.lower()))
    elif isinstance(data, list):
        for rule in data:
            if isinstance(rule, (list, tuple)) and len(rule) >= 2:
                form, lemma = rule[:2]
                if isinstance(form, str) and isinstance(lemma, str):
                    pairs.append((form.lower(), lemma.lower()))
    return pairs


def _get_json_pairs():
    path = _RULES_PATH if os.path.isfile(_RULES_PATH) else _BUNDLED_RULES_PATH
    try:
        modified = os.path.getmtime(path)
    except OSError:
        modified = None
    if _CACHE["pairs"] is not None and _CACHE["mtime"] == modified:
        return _CACHE["pairs"]

    pairs = _load_pairs_from_path(path) if modified is not None else []
    _CACHE["pairs"] = pairs
    _CACHE["mtime"] = modified
    return pairs


def reload_rules():
    _CACHE["mtime"] = None
    _CACHE["pairs"] = None


def _plural_noun_variants(word):
    output = []
    if word in VES_SPECIAL:
        output.append(VES_SPECIAL[word])
    if word.endswith("ies") and len(word) > 3:
        output.append(word[:-3] + "y")
    if word.endswith("ves") and len(word) > 3:
        output.extend((word[:-3] + "f", word[:-3] + "fe"))
    if word.endswith("es") and len(word) > 2:
        output.append(word[:-2])
    if word.endswith("s") and len(word) > 3:
        output.append(word[:-1])
    return output


def _past_variants(word):
    output = []
    if word.endswith("ied") and len(word) > 3:
        output.append(word[:-3] + "y")
    if word.endswith("ed") and len(word) > 2:
        stem = word[:-2]
        output.append(stem)
        if len(stem) > 1 and stem[-1] == stem[-2] and stem[-1] not in "aeiou":
            output.append(stem[:-1])
        if not stem.endswith("e"):
            output.append(stem + "e")
    return output


def _gerund_variants(word):
    if not word.endswith("ing") or len(word) <= 3:
        return []
    stem = word[:-3]
    output = [stem, stem + "e"]
    if len(stem) > 1 and stem[-1] == stem[-2]:
        output.append(stem[:-1])
    return output


def _comparative_variants(word):
    output = []
    for suffix in ("est", "er"):
        if word.endswith(suffix) and len(word) > len(suffix) + 1:
            stem = word[:-len(suffix)]
            output.append(stem)
            if stem.endswith("i"):
                output.append(stem[:-1] + "y")
    return output


def candidates(token):
    original = (token or "").strip()
    if not original:
        return []

    word = original.strip(".,;:!?()[]{}\\\"“”‘’").replace("’", "'").lower()
    if word.endswith("'s") and len(word) > 2:
        word = word[:-2]
    elif word.endswith("s'") and len(word) > 2:
        word = word[:-2]

    output = []
    seen = set()

    def add(value):
        if value and value not in seen:
            seen.add(value)
            output.append(value)

    add(original)
    add(word)
    add(IRREGULAR.get(word))
    add(_LANG_IRREGULAR.get(word))

    for form, lemma in _get_json_pairs():
        if form == word:
            add(lemma)

    variants = (
        _plural_noun_variants(word)
        + _past_variants(word)
        + _gerund_variants(word)
        + _comparative_variants(word)
    )
    for variant in variants:
        add(variant)
        add(IRREGULAR.get(variant))
        add(_LANG_IRREGULAR.get(variant))
        for form, lemma in _get_json_pairs():
            if form == variant:
                add(lemma)

    return output


_load_lang_irregular()
