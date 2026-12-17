import os

from ..language.deinflect import DEFAULT_LANGUAGE, SUPPORTED_LANGUAGES, LanguageDeinflector


class DictionaryService:
    def __init__(self, repository, importer, deinflector=None):
        self.repository = repository
        self.importer = importer
        self.deinflector = deinflector or LanguageDeinflector()

    def import_zip(self, path):
        path = os.path.abspath(os.path.expanduser(path))
        existing = self.repository.get_source_by_path(path)
        if existing:
            source_id, title, existing_path, enabled = existing
            return {
                "source_id": source_id, "title": title,
                "count": self.repository.get_source_entry_count(source_id),
                "already_installed": True,
            }

        title = self.importer.get_dictionary_title(path)
        source_id = self.repository.create_source(title, path)
        counts = {
            "term_count": 0, "kanji_count": 0,
            "tag_count": 0, "pitch_count": 0,
        }
        try:
            banks = (
                ("term_count", self.importer.iter_entries(path), self.repository.insert_entries),
                ("kanji_count", self.importer.iter_kanji_entries(path), self.repository.insert_kanji_entries),
                ("tag_count", self.importer.iter_tag_entries(path), self.repository.insert_tag_entries),
                ("pitch_count", self.importer.iter_pitch_entries(path), self.repository.insert_pitch_entries),
            )
            for count_key, entries, insert_method in banks:
                counts[count_key] = self._import_batches(source_id, entries, insert_method)

            count = sum(counts.values())
            if count == 0:
                raise ValueError(
                    "No term_bank, kanji_bank, tag_bank, or term_meta_bank pitch entries found in dictionary ZIP"
                )
            self.repository.commit()
            return {
                "source_id": source_id, "title": title, "count": count,
                "already_installed": False, **counts,
            }
        except Exception:
            self.repository.db.rollback()
            self.repository.delete_source(source_id)
            raise

    @staticmethod
    def _import_batches(source_id, entries, insert_method, batch_size=1000):
        count, batch = 0, []
        for entry in entries:
            batch.append(entry)
            if len(batch) >= batch_size:
                insert_method(source_id, batch)
                count += len(batch)
                batch.clear()
        if batch:
            insert_method(source_id, batch)
            count += len(batch)
        return count

    def _lookup_japanese_substrings(self, word, lookup):
        """Look up longest Japanese prefixes anchored at the first character.

        This follows the greedy scanning strategy used by Yomitan: shorten the
        candidate from the right, but never move the starting position forward
        while resolving the current token.
        """
        from ..language.deinflect import ja

        text = str(word or "").lstrip()
        if not text or not ja.keep_char(text[0]):
            return []

        end = 0
        while end < len(text) and ja.keep_char(text[end]):
            end += 1

        # Bound the scan to avoid an unexpectedly expensive lookup on pasted
        # paragraphs. The original whole-input lookup is attempted beforehand.
        max_length = min(end, 32)
        collected = []
        for length in range(max_length, 0, -1):
            surface = text[:length]
            candidates = self.deinflector.candidate_forms("ja", surface)
            results = lookup(candidates)
            if results:
                # Keep matches from every prefix, longest first, while
                # suppressing duplicate dictionary rows.
                collected.extend(results)
        return list(dict.fromkeys(collected))

    def lookup(self, word, language=DEFAULT_LANGUAGE):
        code = self.deinflector.normalize_language(language or DEFAULT_LANGUAGE)
        candidates = self.deinflector.candidate_forms(code, word)
        results = self.repository.lookup_many(candidates)
        if code != "ja":
            return results
        prefix_results = self._lookup_japanese_substrings(
            word, self.repository.lookup_many
        )
        return list(dict.fromkeys(results + prefix_results))

    def lookup_all(self, word):
        """Search candidate forms from every supported language."""
        value = str(word or "").strip()
        if not value:
            return []
        candidates = []
        for code, _label in SUPPORTED_LANGUAGES:
            candidates.extend(self.deinflector.candidate_forms(code, value))
        results = self.repository.lookup_many(candidates)
        prefixes = self._lookup_japanese_substrings(value, self.repository.lookup_many)
        return list(dict.fromkeys(results + prefixes))

    def lookup_pitch_accents_all(self, word):
        value = str(word or "").strip()
        if not value:
            return []
        candidates = self.deinflector.candidate_forms("ja", value)
        rows = self.repository.lookup_pitch_accents(candidates)
        rows.extend(self._lookup_japanese_substrings(value, self.repository.lookup_pitch_accents))
        return self._format_pitch_accent_rows(list(dict.fromkeys(rows)))

    def lookup_pitch_accents(self, word, language=DEFAULT_LANGUAGE):
        code = self.deinflector.normalize_language(language or DEFAULT_LANGUAGE)
        candidates = self.deinflector.candidate_forms(code, word)
        rows = self.repository.lookup_pitch_accents(candidates)
        if code == "ja":
            prefix_rows = self._lookup_japanese_substrings(
                word, self.repository.lookup_pitch_accents
            )
            rows = list(dict.fromkeys(rows + prefix_rows))
        return self._format_pitch_accent_rows(rows)

    def _format_pitch_accent_rows(self, rows):
        results = []
        for term, reading, pitches_json, source, source_id in rows:
            pitches = json_load(pitches_json)
            names = []
            for pitch in pitches:
                names.extend(pitch.get("tags", []))
            metadata = self.repository.lookup_tag_metadata(names, source_id)
            tag_metadata = {
                item[0]: {
                    "name": item[0], "category": item[1],
                    "order": item[2], "notes": item[3], "score": item[4],
                }
                for item in metadata
            }
            results.append({
                "term": term, "reading": reading, "pitches": pitches,
                "source": source, "tag_metadata": tag_metadata,
            })
        return results

    def lookup_kanji(self, character):
        results = []
        for row in self.repository.lookup_kanji(character):
            character, onyomi, kunyomi, tags_json, meanings, stats, title, source_id = row
            tags = json_load(tags_json)
            metadata = self.repository.lookup_tag_metadata(tags, source_id)
            results.append({
                "character": character,
                "onyomi": json_load(onyomi), "kunyomi": json_load(kunyomi),
                "tags": tags,
                "tag_metadata": [{
                    "name": item[0], "category": item[1],
                    "order": item[2], "notes": item[3], "score": item[4],
                } for item in metadata],
                "meanings": json_load(meanings), "stats": json_load(stats),
                "source": title,
                "source_id": source_id,
            })
        return results

    def lookup_tags(self, names):
        return self.repository.lookup_tag_metadata(names)

    def get_installed(self):
        return self.repository.get_all()

    def remove_dictionary(self, source_id):
        return self.repository.delete_source(source_id)


def json_load(value):
    import json
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return []
