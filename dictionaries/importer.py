import json
import os
import zipfile


class DictionaryImporter:

    def get_dictionary_title(self, path):
        title = os.path.splitext(os.path.basename(path))[0]

        with zipfile.ZipFile(path) as archive:
            try:
                index = json.loads(
                    archive.read("index.json").decode("utf-8")
                )
                title = (
                    index.get("title")
                    or index.get("dictionary", {}).get("title")
                    or title
                )
            except (KeyError, ValueError, AttributeError):
                pass

        return title

    @staticmethod
    def _load_bank(text):
        """Read a regular Yomitan JSON bank or its line-delimited variant."""
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            data = []
            for line in text.splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    data.append(json.loads(line))
                except json.JSONDecodeError:
                    continue

        if isinstance(data, dict):
            data = data.get("entries", [])
        return data if isinstance(data, list) else []

    def _iter_bank(self, path, bank_prefix):
        with zipfile.ZipFile(path) as archive:
            names = sorted(
                name for name in archive.namelist()
                if (
                    name.lower().endswith(".json")
                    and os.path.basename(name).lower().startswith(bank_prefix)
                )
            )
            for name in names:
                text = archive.read(name).decode("utf-8", errors="replace")
                yield from self._load_bank(text)

    def iter_entries(self, path):
        """Yield term definitions; retained as the existing importer API."""
        for entry in self._iter_bank(path, "term_bank"):
            if not isinstance(entry, list) or len(entry) < 6:
                continue
            term = str(entry[0] or "")
            reading = str(entry[1] or "")
            definitions = entry[5]
            if not term or not isinstance(definitions, list):
                continue
            for definition in definitions:
                yield {
                    "term": term,
                    "reading": reading,
                    "definition_json": json.dumps(
                        definition, ensure_ascii=False
                    ),
                }

    def iter_kanji_entries(self, path):
        """Yield normalized records from Yomitan kanji_bank files."""
        for entry in self._iter_bank(path, "kanji_bank"):
            if not isinstance(entry, list) or len(entry) < 5:
                continue
            character = str(entry[0] or "")
            if not character:
                continue
            onyomi = entry[1] if isinstance(entry[1], list) else []
            kunyomi = entry[2] if isinstance(entry[2], list) else []
            tags = entry[3] if isinstance(entry[3], list) else []
            meanings = entry[4] if isinstance(entry[4], list) else []
            stats = entry[5] if len(entry) > 5 else []
            yield {
                "character": character,
                "onyomi_json": json.dumps(onyomi, ensure_ascii=False),
                "kunyomi_json": json.dumps(kunyomi, ensure_ascii=False),
                "tags_json": json.dumps(tags, ensure_ascii=False),
                "meanings_json": json.dumps(meanings, ensure_ascii=False),
                "stats_json": json.dumps(stats, ensure_ascii=False),
            }

    def iter_tag_entries(self, path):
        """Yield normalized records from Yomitan tag_bank files."""
        for entry in self._iter_bank(path, "tag_bank"):
            if not isinstance(entry, list) or len(entry) < 5:
                continue
            name = str(entry[0] or "")
            category = str(entry[1] or "")
            if not name or not category:
                continue
            try:
                sort_order = int(entry[2]) if entry[2] is not None else None
            except (TypeError, ValueError):
                sort_order = None
            try:
                score = float(entry[4]) if entry[4] is not None else None
            except (TypeError, ValueError):
                score = None
            yield {
                "name": name,
                "category": category,
                "sort_order": sort_order,
                "notes": str(entry[3] or ""),
                "score": score,
            }
