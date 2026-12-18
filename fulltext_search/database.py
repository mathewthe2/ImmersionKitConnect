"""SQLite FTS5 persistence for full-text sentence search."""
import sqlite3
from pathlib import Path


class FullTextDatabase:
    """Independent SQLite database containing sentence metadata and FTS index."""

    def __init__(self, database_path):
        self.path = Path(database_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(str(self.path))
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA journal_mode = WAL")
        self.connection.execute("PRAGMA synchronous = NORMAL")
        self.connection.execute("PRAGMA foreign_keys = ON")
        self.initialize()

    def initialize(self):
        self.connection.executescript("""
            CREATE TABLE IF NOT EXISTS sentence (
                id INTEGER PRIMARY KEY,
                external_id TEXT,
                language TEXT NOT NULL,
                category TEXT,
                deck_name TEXT,
                sentence TEXT NOT NULL,
                tokens TEXT NOT NULL DEFAULT '',
                translation TEXT,
                source TEXT,
                metadata_json TEXT NOT NULL DEFAULT '{}',
                UNIQUE(language, external_id)
            );
            CREATE INDEX IF NOT EXISTS idx_sentence_language ON sentence(language);
            CREATE INDEX IF NOT EXISTS idx_sentence_deck ON sentence(language, deck_name);
            CREATE VIRTUAL TABLE IF NOT EXISTS sentence_fts USING fts5(
                tokens,
                sentence,
                translation,
                content='sentence',
                content_rowid='id',
                tokenize='unicode61'
            );
            CREATE TRIGGER IF NOT EXISTS sentence_ai AFTER INSERT ON sentence BEGIN
                INSERT INTO sentence_fts(rowid, tokens, sentence, translation)
                VALUES (new.id, new.tokens, new.sentence, coalesce(new.translation, ''));
            END;
            CREATE TRIGGER IF NOT EXISTS sentence_ad AFTER DELETE ON sentence BEGIN
                INSERT INTO sentence_fts(sentence_fts, rowid, tokens, sentence, translation)
                VALUES ('delete', old.id, old.tokens, old.sentence, coalesce(old.translation, ''));
            END;
            CREATE TRIGGER IF NOT EXISTS sentence_au AFTER UPDATE ON sentence BEGIN
                INSERT INTO sentence_fts(sentence_fts, rowid, tokens, sentence, translation)
                VALUES ('delete', old.id, old.tokens, old.sentence, coalesce(old.translation, ''));
                INSERT INTO sentence_fts(rowid, tokens, sentence, translation)
                VALUES (new.id, new.tokens, new.sentence, coalesce(new.translation, ''));
            END;
        """)
        self.connection.commit()

    def upsert_sentence(self, *, language, sentence, tokens, external_id=None,
                        category=None, deck_name=None, translation=None,
                        source=None, metadata_json='{}'):
        language = str(language or '').strip().lower()
        sentence = str(sentence or '').strip()
        if not language or not sentence:
            raise ValueError("language and sentence are required")
        cursor = self.connection.execute("""
            INSERT INTO sentence(external_id, language, category, deck_name,
                                 sentence, translation, source, metadata_json, tokens)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(language, external_id) DO UPDATE SET
                category=excluded.category, deck_name=excluded.deck_name,
                sentence=excluded.sentence, translation=excluded.translation,
                source=excluded.source, metadata_json=excluded.metadata_json,
                tokens=excluded.tokens
            RETURNING id
        """, (external_id, language, category, deck_name, sentence,
              translation, source, metadata_json, " ".join(tokens)))
        row_id = cursor.fetchone()[0]
        self.connection.commit()
        return row_id

    def search(self, *, language, query, limit=50, offset=0):
        if not str(query or '').strip():
            return []
        # Tokens are quoted to avoid interpreting user input as FTS operators.
        terms = [term.replace('"', '""') for term in str(query).split() if term]
        if not terms:
            return []
        match = " AND ".join('"{}"'.format(term) for term in terms)
        rows = self.connection.execute("""
            SELECT s.id, s.external_id, s.language, s.category, s.deck_name,
                   s.sentence, s.translation, s.source, s.metadata_json,
                   bm25(sentence_fts) AS rank
            FROM sentence_fts
            JOIN sentence s ON s.id = sentence_fts.rowid
            WHERE sentence_fts MATCH ? AND s.language = ?
            ORDER BY rank, s.id LIMIT ? OFFSET ?
        """, (match, str(language or '').lower(), max(1, int(limit)), max(0, int(offset)))).fetchall()
        return [dict(row) for row in rows]

    def delete_by_source(self, source):
        cursor = self.connection.execute("DELETE FROM sentence WHERE source = ?", (source,))
        self.connection.commit()
        return cursor.rowcount

    def close(self):
        self.connection.close()
