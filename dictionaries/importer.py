import json
import os
import zipfile


class DictionaryImporter:

    def get_dictionary_title(self, path):
        title = os.path.splitext(os.path.basename(path))[0]
        with zipfile.ZipFile(path) as archive:
            try:
                index = json.loads(archive.read("index.json").decode("utf-8"))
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
        """Yield normalized term definitions from term_bank files."""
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
                    "definition_json": json.dumps(definition, ensure_ascii=False),
                }

    def iter_kanji_entries(self, path):
        """Yield normalized records from Yomitan kanji_bank files."""
        for entry in self._iter_bank(path, "kanji_bank"):
            if not isinstance(entry, list) or len(entry) < 5:
                continue
            character = str(entry[0] or "")
            if not character:
                continue
            values = [
                entry[index] if isinstance(entry[index], list) else []
                for index in (1, 2, 3, 4)
            ]
            stats = entry[5] if len(entry) > 5 else []
            yield {
                "character": character,
                "onyomi_json": json.dumps(values[0], ensure_ascii=False),
                "kunyomi_json": json.dumps(values[1], ensure_ascii=False),
                "tags_json": json.dumps(values[2], ensure_ascii=False),
                "meanings_json": json.dumps(values[3], ensure_ascii=False),
                "stats_json": json.dumps(stats, ensure_ascii=False),
            }

    def iter_tag_entries(self, path):
        """Yield normalized records from Yomitan tag_bank files."""
        for entry in self._iter_bank(path, "tag_bank"):
            if not isinstance(entry, list) or len(entry) < 5:
                continue
            name, category = str(entry[0] or ""), str(entry[1] or "")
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
                "name": name, "category": category,
                "sort_order": sort_order, "notes": str(entry[3] or ""),
                "score": score,
            }

    def iter_pitch_entries(self, path):
        """Yield pitch metadata from Yomitan term_meta_bank files.

        Supported rows follow the v3 shape:
        [term, "pitch", {"reading": "...", "pitches": [...]}].
        """
        for entry in self._iter_bank(path, "term_meta_bank"):
            if not isinstance(entry, list) or len(entry) < 3:
                continue
            term, metadata_type, data = entry[0], entry[1], entry[2]
            if not isinstance(term, str) or not term.strip():
                continue
            if metadata_type != "pitch" or not isinstance(data, dict):
                continue
            reading = data.get("reading")
            pitches = data.get("pitches")
            if not isinstance(reading, str) or not reading.strip():
                continue
            if not isinstance(pitches, list):
                continue
            normalized = []
            for pitch in pitches:
                if not isinstance(pitch, dict):
                    continue
                position = pitch.get("position")
                if not (
                    isinstance(position, int) and not isinstance(position, bool)
                    and position >= 0
                ) and not (
                    isinstance(position, str)
                    and position
                    and all(char in "HL" for char in position)
                ):
                    continue
                tags = pitch.get("tags", [])
                if not isinstance(tags, list):
                    tags = []
                normalized.append({
                    "position": position,
                    "nasal": pitch.get("nasal"),
                    "devoice": pitch.get("devoice"),
                    "tags": [str(tag) for tag in tags if isinstance(tag, str)],
                })
            if not normalized:
                continue
            yield {
                "term": term.strip(),
                "reading": reading.strip(),
                "pitches_json": json.dumps(normalized, ensure_ascii=False),
            }
