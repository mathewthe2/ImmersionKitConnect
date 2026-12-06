
import argparse
import html
import tempfile
from pathlib import Path

from immersionkitconnect.database.connection import connect
from immersionkitconnect.database.schema import initialize_database
from immersionkitconnect.dictionaries.importer import DictionaryImporter
from immersionkitconnect.dictionaries.repository import DictionaryRepository
from immersionkitconnect.dictionaries.service import DictionaryService
from immersionkitconnect.dictionaries.rendering import (
    DictionaryResourceManager,
    render_lookup_results,
)


def create_html_document(word, results_html):
    return f"""<!DOCTYPE html>
<html lang="ja">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Dictionary preview: {html.escape(word)}</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI",
                         "Noto Sans JP", sans-serif;
            margin: 32px auto;
            padding: 0 20px;
            max-width: 900px;
            line-height: 1.6;
            color: #222;
            background: #fff;
        }}
        .ik-no-results {{
            padding: 24px;
            color: #666;
            background: #f5f5f5;
            border-radius: 8px;
        }}
    </style>
</head>
<body>
    <main>
        {results_html or '<p class="ik-no-results">No matching entries found.</p>'}
    </main>
</body>
</html>
"""


def main():
    parser = argparse.ArgumentParser(
        description="Import a Yomitan dictionary and generate an HTML preview."
    )
    parser.add_argument("dictionary_zip")
    parser.add_argument("word")
    parser.add_argument(
        "--output",
        default="dictionary-preview.html",
    )
    args = parser.parse_args()

    dictionary_path = Path(args.dictionary_zip).expanduser().resolve()
    output_path = Path(args.output).expanduser().resolve()

    if not dictionary_path.is_file():
        parser.error(f"Dictionary ZIP not found: {dictionary_path}")

    output_path.parent.mkdir(parents=True, exist_ok=True)

    cache_dir = output_path.parent / ".immersionkit-cache"

    with tempfile.TemporaryDirectory(
        prefix="immersionkit-preview-"
    ) as temp_dir:
        database_path = Path(temp_dir) / "dictionary.sqlite3"
        db = connect(str(database_path))

        try:
            initialize_database(db)

            repository = DictionaryRepository(db)
            dictionary_importer = DictionaryImporter()

            service = DictionaryService(
                repository,
                dictionary_importer,
            )

            import_result = service.import_zip(str(dictionary_path))

            print(f"Imported: {import_result['title']}")
            print(f"Entries imported: {import_result['count']}")

            results = service.lookup(args.word)
            kanji_results = service.lookup_kanji(args.word)

            resource_manager = DictionaryResourceManager(
                dictionary_path=str(dictionary_path),
                cache_dir=str(cache_dir),
            )

            results_html = render_lookup_results(
                results,
                resource_resolver=resource_manager,
                kanji_results=kanji_results,
            )

            document = create_html_document(
                args.word,
                results_html,
            )

            output_path.write_text(
                document,
                encoding="utf-8",
            )

            print(f"Lookup word: {args.word}")
            print(f"Matching rows: {len(results)}")
            print(f"Preview saved to: {output_path}")

        finally:
            db.close()


if __name__ == "__main__":
    main()
