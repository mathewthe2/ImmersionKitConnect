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
        return self.lookup_many([word])

    def lookup_many(self, words, limit=50):
        """Query all candidate forms in one statement, surface form first."""
        candidates = []
        seen = set()
        for word in words or ():
            value = str(word or "").strip()
            if value and value not in seen:
                seen.add(value)
                candidates.append(value)
        if not candidates:
            return []

        values_sql = ", ".join(
            "(?, %d)" % index for index in range(len(candidates))
        )
        query = """
            WITH candidates(word, position) AS (
                VALUES {values_sql}
            )
            SELECT term, reading, definition_json, title
            FROM (
                SELECT
                    t.id AS entry_id,
                    t.term AS term,
                    t.reading AS reading,
                    t.definition_json AS definition_json,
                    s.title AS title,
                    s.priority AS source_priority,
                    MIN(candidates.position) AS match_position
                FROM term t
                JOIN source s ON s.id = t.source_id
                JOIN candidates
                  ON (t.term = candidates.word OR t.reading = candidates.word)
                WHERE s.enabled = 1
                GROUP BY t.id, t.term, t.reading, t.definition_json,
                         s.title, s.priority
                ORDER BY match_position, source_priority, entry_id
                LIMIT ?
            )
            ORDER BY match_position, source_priority, entry_id
        """.format(values_sql=values_sql)
        return self.db.execute(query, candidates + [int(limit)]).fetchall()
