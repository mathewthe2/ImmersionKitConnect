def initialize_database(db):
    """Create the dictionary schema and apply additive profile DB migrations."""
    db.execute("""
        CREATE TABLE IF NOT EXISTS source (
            id INTEGER PRIMARY KEY,
            title TEXT NOT NULL,
            type TEXT NOT NULL,
            path TEXT NOT NULL,
            enabled INTEGER NOT NULL DEFAULT 1,
            priority INTEGER NOT NULL DEFAULT 1000,
            added_at REAL NOT NULL
        )
    """)

    db.execute("""
        CREATE TABLE IF NOT EXISTS term (
            id INTEGER PRIMARY KEY,
            term TEXT NOT NULL,
            reading TEXT,
            definition_json TEXT NOT NULL,
            source_id INTEGER NOT NULL,
            FOREIGN KEY (source_id)
                REFERENCES source(id)
                ON DELETE CASCADE
        )
    """)

    db.execute("""
        CREATE TABLE IF NOT EXISTS kanji (
            id INTEGER PRIMARY KEY,
            character TEXT NOT NULL,
            onyomi_json TEXT NOT NULL,
            kunyomi_json TEXT NOT NULL,
            tags_json TEXT NOT NULL,
            meanings_json TEXT NOT NULL,
            stats_json TEXT NOT NULL,
            source_id INTEGER NOT NULL,
            FOREIGN KEY (source_id)
                REFERENCES source(id)
                ON DELETE CASCADE
        )
    """)

    db.execute("""
        CREATE TABLE IF NOT EXISTS tag (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            sort_order INTEGER,
            notes TEXT,
            score REAL,
            source_id INTEGER NOT NULL,
            FOREIGN KEY (source_id)
                REFERENCES source(id)
                ON DELETE CASCADE,
            UNIQUE(source_id, name, category)
        )
    """)

    db.execute("""
        CREATE INDEX IF NOT EXISTS idx_term_term
        ON term(term)
    """)

    db.execute("""
        CREATE INDEX IF NOT EXISTS idx_term_reading
        ON term(reading)
    """)

    db.execute("""
        CREATE INDEX IF NOT EXISTS idx_term_source
        ON term(source_id)
    """)

    db.execute("""
        CREATE INDEX IF NOT EXISTS idx_kanji_character
        ON kanji(character)
    """)

    db.execute("""
        CREATE INDEX IF NOT EXISTS idx_kanji_source
        ON kanji(source_id)
    """)

    db.execute("""
        CREATE INDEX IF NOT EXISTS idx_tag_name
        ON tag(name)
    """)

    db.execute("""
        CREATE INDEX IF NOT EXISTS idx_tag_source
        ON tag(source_id)
    """)

    db.commit()
