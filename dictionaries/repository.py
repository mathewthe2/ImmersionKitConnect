import time


class DictionaryRepository:
    def __init__(self, db):
        self.db = db

    def create_source(self, title, path):
        cursor = self.db.execute(
            """
            INSERT INTO source (title, type, path, enabled, priority, added_at)
            VALUES (?, ?, ?, 1, 1000, ?)
            """,
            (title, "zip", path, time.time()),
        )
        self.db.commit()
        return cursor.lastrowid

    def insert_entries(self, source_id, entries):
        self.db.executemany(
            "INSERT INTO term (term, reading, definition_json, source_id) VALUES (?, ?, ?, ?)",
            [(e["term"], e["reading"], e["definition_json"], source_id) for e in entries],
        )

    def insert_kanji_entries(self, source_id, entries):
        self.db.executemany(
            """INSERT INTO kanji
            (character, onyomi_json, kunyomi_json, tags_json, meanings_json, stats_json, source_id)
            VALUES (?, ?, ?, ?, ?, ?, ?)""",
            [(
                e["character"], e["onyomi_json"], e["kunyomi_json"],
                e["tags_json"], e["meanings_json"], e["stats_json"], source_id,
            ) for e in entries],
        )

    def insert_tag_entries(self, source_id, entries):
        self.db.executemany(
            """INSERT OR REPLACE INTO tag
            (name, category, sort_order, notes, score, source_id)
            VALUES (?, ?, ?, ?, ?, ?)""",
            [(
                e["name"], e["category"], e["sort_order"],
                e["notes"], e["score"], source_id,
            ) for e in entries],
        )

    def insert_pitch_entries(self, source_id, entries):
        self.db.executemany(
            """INSERT INTO pitch_accent (term, reading, pitches_json, source_id)
            VALUES (?, ?, ?, ?)""",
            [(e["term"], e["reading"], e["pitches_json"], source_id) for e in entries],
        )

    def commit(self):
        self.db.commit()

    def delete_source(self, source_id):
        """Delete a dictionary and all of its bank records."""
        source_id = int(source_id)
        self.db.execute("BEGIN")
        try:
            for table in ("term", "kanji", "tag", "pitch_accent"):
                self.db.execute(
                    "DELETE FROM {} WHERE source_id = ?".format(table),
                    (source_id,),
                )
            cursor = self.db.execute("DELETE FROM source WHERE id = ?", (source_id,))
            self.db.commit()
            return cursor.rowcount > 0
        except Exception:
            self.db.rollback()
            raise

    def get_all(self):
        return self.db.execute(
            "SELECT id, title, path, enabled FROM source ORDER BY priority, id"
        ).fetchall()

    def get_source_by_path(self, path):
        return self.db.execute(
            "SELECT id, title, path, enabled FROM source WHERE path = ? LIMIT 1",
            (path,),
        ).fetchone()

    def get_source_entry_count(self, source_id):
        return self.db.execute(
            """SELECT
                (SELECT COUNT(*) FROM term WHERE source_id = ?)
                + (SELECT COUNT(*) FROM kanji WHERE source_id = ?)
                + (SELECT COUNT(*) FROM tag WHERE source_id = ?)
                + (SELECT COUNT(*) FROM pitch_accent WHERE source_id = ?)""",
            (source_id, source_id, source_id, source_id),
        ).fetchone()[0]

    def get_statistics(self):
        return self.db.execute(
            """SELECT s.title,
                (SELECT COUNT(*) FROM term t WHERE t.source_id = s.id)
                + (SELECT COUNT(*) FROM kanji k WHERE k.source_id = s.id)
                + (SELECT COUNT(*) FROM tag g WHERE g.source_id = s.id)
                + (SELECT COUNT(*) FROM pitch_accent p WHERE p.source_id = s.id)
            FROM source s"""
        ).fetchall()

    def lookup(self, word):
        return self.lookup_many([word])

    def lookup_many(self, words, limit=50):
        candidates = []
        seen = set()
        for word in words or ():
            value = str(word or "").strip()
            if value and value not in seen:
                seen.add(value)
                candidates.append(value)
        if not candidates:
            return []
        values_sql = ", ".join("(?, %d)" % i for i in range(len(candidates)))
        query = """
            WITH candidates(word, position) AS (VALUES {values_sql})
            SELECT term, reading, definition_json, title, t.source_id
            FROM (
                SELECT t.id AS entry_id, t.term AS term, t.reading AS reading,
                    t.definition_json AS definition_json, s.title AS title,
                    t.source_id AS source_id,
                    s.priority AS source_priority,
                    MIN(candidates.position) AS match_position
                FROM term t
                JOIN source s ON s.id = t.source_id
                JOIN candidates ON (t.term = candidates.word OR t.reading = candidates.word)
                WHERE s.enabled = 1
                GROUP BY t.id, t.term, t.reading, t.definition_json, s.title, s.priority, t.source_id
                ORDER BY source_priority, match_position, entry_id
                LIMIT ?
            )
            ORDER BY source_priority, match_position, entry_id
        """.format(values_sql=values_sql)
        return self.db.execute(query, candidates + [int(limit)]).fetchall()

    def lookup_kanji(self, character, limit=20):
        return self.db.execute(
            """SELECT k.character, k.onyomi_json, k.kunyomi_json, k.tags_json,
                k.meanings_json, k.stats_json, s.title, s.id
            FROM kanji k JOIN source s ON s.id = k.source_id
            WHERE k.character = ? AND s.enabled = 1
            ORDER BY s.priority, k.id LIMIT ?""",
            (str(character or "").strip(), int(limit)),
        ).fetchall()

    def lookup_tag_metadata(self, names, source_id=None):
        values = list(dict.fromkeys(
            str(name or "").strip() for name in (names or ())
            if str(name or "").strip()
        ))
        if not values:
            return []
        placeholders = ", ".join("?" for _ in values)
        query = """SELECT t.name, t.category, t.sort_order, t.notes, t.score, t.source_id
            FROM tag t JOIN source s ON s.id = t.source_id
            WHERE t.name IN ({}) AND s.enabled = 1""".format(placeholders)
        params = list(values)
        if source_id is not None:
            query += " AND t.source_id = ?"
            params.append(source_id)
        query += " ORDER BY t.category, t.sort_order, t.name"
        return self.db.execute(query, params).fetchall()

    def lookup_pitch_accents(self, words, limit=100):
        candidates = list(dict.fromkeys(
            str(word or "").strip() for word in (words or ())
            if str(word or "").strip()
        ))
        if not candidates:
            return []
        placeholders = ", ".join("?" for _ in candidates)
        return self.db.execute(
            """SELECT p.term, p.reading, p.pitches_json, s.title, s.id
            FROM pitch_accent p JOIN source s ON s.id = p.source_id
            WHERE (p.term IN ({0}) OR p.reading IN ({0})) AND s.enabled = 1
            ORDER BY s.priority, p.term, p.reading, p.id LIMIT ?""".format(placeholders),
            candidates + candidates + [int(limit)],
        ).fetchall()
