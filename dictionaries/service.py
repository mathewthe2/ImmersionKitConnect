import os

from ..language.deinflect import DEFAULT_LANGUAGE, LanguageDeinflector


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
                "source_id": source_id,
                "title": title,
                "count": self.repository.get_source_entry_count(source_id),
                "already_installed": True,
            }

        title = self.importer.get_dictionary_title(path)
        source_id = self.repository.create_source(title, path)
        counts = {"term_count": 0, "kanji_count": 0, "tag_count": 0}

        try:
            counts["term_count"] = self._import_batches(
                source_id, self.importer.iter_entries(path),
                self.repository.insert_entries,
            )
            counts["kanji_count"] = self._import_batches(
                source_id, self.importer.iter_kanji_entries(path),
                self.repository.insert_kanji_entries,
            )
            counts["tag_count"] = self._import_batches(
                source_id, self.importer.iter_tag_entries(path),
                self.repository.insert_tag_entries,
            )
            count = sum(counts.values())
            if count == 0:
                raise ValueError(
                    "No term_bank, kanji_bank, or tag_bank entries found "
                    "in dictionary ZIP"
                )
            self.repository.commit()
            return {
                "source_id": source_id,
                "title": title,
                "count": count,
                "already_installed": False,
                **counts,
            }
        except Exception:
            self.repository.db.rollback()
            self.repository.delete_source(source_id)
            raise

    @staticmethod
    def _import_batches(source_id, entries, insert_method, batch_size=1000):
        count = 0
        batch = []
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

    def lookup(self, word, language=DEFAULT_LANGUAGE):
        candidates = self.deinflector.candidate_forms(language, word)
        return self.repository.lookup_many(candidates)

    def lookup_kanji(self, character):
        """Look up a kanji and attach metadata from its source's tag_bank."""
        results = []
        for row in self.repository.lookup_kanji(character):
            character, onyomi, kunyomi, tags_json, meanings, stats, title, source_id = row
            tags = json_load(tags_json)
            metadata = self.repository.lookup_tag_metadata(tags, source_id)
            results.append({
                "character": character,
                "onyomi": json_load(onyomi),
                "kunyomi": json_load(kunyomi),
                "tags": tags,
                "tag_metadata": [
                    {
                        "name": item[0], "category": item[1],
                        "order": item[2], "notes": item[3], "score": item[4],
                    }
                    for item in metadata
                ],
                "meanings": json_load(meanings),
                "stats": json_load(stats),
                "source": title,
            })
        return results

    def lookup_tags(self, names):
        return self.repository.lookup_tag_metadata(names)

    def get_installed(self):
        return self.repository.get_all()

    def remove_dictionary(self, source_id):
        """Uninstall a dictionary and all its indexed data."""
        return self.repository.delete_source(source_id)


def json_load(value):
    import json
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return []
