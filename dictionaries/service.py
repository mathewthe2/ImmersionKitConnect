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

        count = 0
        batch = []

        try:
            for entry in self.importer.iter_entries(path):
                batch.append(entry)

                if len(batch) >= 1000:
                    self._save_batch(source_id, batch)
                    count += len(batch)
                    batch.clear()

            if batch:
                self._save_batch(source_id, batch)
                count += len(batch)

            self.repository.commit()

            return {
                "source_id": source_id,
                "title": title,
                "count": count,
                "already_installed": False,
            }

        except Exception:
            self.repository.db.rollback()
            self.repository.delete_source(source_id)
            raise

    def _save_batch(self, source_id, batch):
        self.repository.insert_entries(source_id, batch)

    def lookup(self, word, language=DEFAULT_LANGUAGE):
        candidates = self.deinflector.candidate_forms(language, word)
        return self.repository.lookup_many(candidates)

    def get_installed(self):
        return self.repository.get_all()
