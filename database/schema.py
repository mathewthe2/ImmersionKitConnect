def initialize_database(db):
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

    db.commit()