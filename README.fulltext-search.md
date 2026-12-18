# Local full-text search prototype

This prototype creates an independent SQLite FTS5 database named
`fulltext.sqlite3` under the Anki profile's `immersionkitconnect/` directory.
It does not reuse or migrate `dictionaries.sqlite3`.

## First test

Run the isolated tests from the repository root:

```bash
python -m pytest tests/unit/test_fulltext_search.py -q
```

Build and query the bundled Korean fixture:

```bash
python tests/manual/fulltext_search_demo.py --language ko --query 고양이를
```

For Japanese, install and enable **MeCab UniDic** in ImmersionKitConnect's
Plugins settings, then run:

```bash
python tests/manual/fulltext_search_demo.py --language ja --query 猫
```

The Japanese adapter communicates with the managed MeCab executable exposed by
`plugins.mecab_runtime.MecabController`. It fails with a clear error if the
plugin is missing or disabled; it does not silently fall back to Sudachi.

## Prototype scope

- Sentence records with language, category, deck, source, translation, and
  extensible JSON metadata.
- Separate FTS5 virtual table and indexed token text.
- Per-language search, ranked results, pagination, and upsert by external ID.
- MeCab for Japanese; whitespace tokenization for initial Korean testing.
- A tokenizer registry so future languages can provide their own adapter.

The Korean adapter is intentionally basic: it currently tokenizes whitespace
separated terms and is not a Korean morphological analyzer. This first PR is a
standalone testable foundation; it does not yet import the complete remote deck
corpus or add user-facing search UI.
