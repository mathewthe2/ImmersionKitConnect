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
            FOREIGN KEY (source_id) REFERENCES source(id) ON DELETE CASCADE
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
            FOREIGN KEY (source_id) REFERENCES source(id) ON DELETE CASCADE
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
            FOREIGN KEY (source_id) REFERENCES source(id) ON DELETE CASCADE,
            UNIQUE(source_id, name, category)
        )
    """)

    db.execute("""
        CREATE TABLE IF NOT EXISTS pitch_accent (
            id INTEGER PRIMARY KEY,
            term TEXT NOT NULL,
            reading TEXT NOT NULL,
            pitches_json TEXT NOT NULL,
            source_id INTEGER NOT NULL,
            FOREIGN KEY (source_id) REFERENCES source(id) ON DELETE CASCADE
        )
    """)

    for index_name, table, column in (
        ("idx_term_term", "term", "term"),
        ("idx_term_reading", "term", "reading"),
        ("idx_term_source", "term", "source_id"),
        ("idx_kanji_character", "kanji", "character"),
        ("idx_kanji_source", "kanji", "source_id"),
        ("idx_tag_name", "tag", "name"),
        ("idx_tag_source", "tag", "source_id"),
        ("idx_pitch_term", "pitch_accent", "term"),
        ("idx_pitch_reading", "pitch_accent", "reading"),
        ("idx_pitch_source", "pitch_accent", "source_id"),
    ):
        db.execute(
            "CREATE INDEX IF NOT EXISTS {} ON {}({})".format(
                index_name, table, column
            )
        )

    db.commit()
