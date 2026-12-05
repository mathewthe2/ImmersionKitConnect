import time


class DictionaryRepository:
    def __init__(self, db):
        self.db = db

    def create_source(self, title, path):
        cursor = self.db.execute(
            """
            INSERT INTO source (
                title, type, path, enabled, priority, added_at
            )
            VALUES (?, ?, ?, 1, 1000, ?)
            """,
            (title, "zip", path, time.time()),
        )
        self.db.commit()
        return cursor.lastrowid

    def insert_entries(self, source_id, entries):
        self.db.executemany(
            """
            INSERT INTO term (term, reading, definition_json, source_id)
            VALUES (?, ?, ?, ?)
            """,
            [
                (
                    entry["term"],
                    entry["reading"],
                    entry["definition_json"],
                    source_id,
                )
                for entry in entries
            ],
        )

    def commit(self):
        self.db.commit()

    def delete_source(self, source_id):
        self.db.execute("DELETE FROM source WHERE id = ?", (source_id,))
        self.db.commit()

    def get_all(self):
        return self.db.execute(
            """
            SELECT id, title, path, enabled
            FROM source
            ORDER BY priority, id
            """
        ).fetchall()

    def get_source_by_path(self, path):
        return self.db.execute(
            """
            SELECT id, title, path, enabled
            FROM source
            WHERE path = ?
            LIMIT 1
            """,
            (path,),
        ).fetchone()

    def get_source_entry_count(self, source_id):
        row = self.db.execute(
            "SELECT COUNT(*) FROM term WHERE source_id = ?",
            (source_id,),
        ).fetchone()
        return row[0] if row else 0

    def get_statistics(self):
        return self.db.execute(
            """
            SELECT s.title, COUNT(t.id)
            FROM source s
            LEFT JOIN term t ON t.source_id = s.id
            GROUP BY s.id
            """
        ).fetchall()

    def lookup(self, word):
        return self.db.execute(
            """
            SELECT t.term, t.reading, t.definition_json, s.title
            FROM term t
            JOIN source s ON s.id = t.source_id
            WHERE (t.term = ? OR t.reading = ?)
              AND s.enabled = 1
            ORDER BY s.priority, t.id
            LIMIT 50
            """,
            (word, word),
        ).fetchall()
