"""Tokenize, index, and query sentence records."""
import json

from .tokenizers import TokenizerRegistry


class FullTextSearchService:
    def __init__(self, database, tokenizers=None):
        self.database = database
        self.tokenizers = tokenizers or TokenizerRegistry()

    def index_sentence(self, *, language, sentence, external_id=None, category=None,
                       deck_name=None, translation=None, source=None, metadata=None):
        tokens = self.tokenizers.tokenize(language, sentence)
        if translation:
            tokens.extend(self.tokenizers.tokenize("en", translation))
        return self.database.upsert_sentence(
            language=language, sentence=sentence, tokens=tokens,
            external_id=external_id, category=category, deck_name=deck_name,
            translation=translation, source=source,
            metadata_json=json.dumps(metadata or {}, ensure_ascii=False),
        )

    def search(self, language, query, limit=50, offset=0):
        tokens = self.tokenizers.tokenize(language, query)
        if not tokens:
            return []
        # Query the token column, while retaining original text for result display.
        return self.database.search(
            language=language, query=" ".join(tokens), limit=limit, offset=offset
        )

    def close(self):
        self.tokenizers.close()
        self.database.close()
