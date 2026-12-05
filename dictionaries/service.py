class DictionaryService:

    def __init__(self, repository, importer):
        self.repository = repository
        self.importer = importer

    def import_zip(self, path):
        title = self.importer.get_dictionary_title(path)

        source_id = self.repository.create_source(
            title,
            path,
        )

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
            }

        except Exception:
            self.repository.db.rollback()
            self.repository.delete_source(source_id)
            raise

    def _save_batch(self, source_id, batch):
        self.repository.insert_entries(
            source_id,
            batch,
        )

    def lookup(self, word):
        return self.repository.lookup(word)

    def get_installed(self):
        return self.repository.get_all()