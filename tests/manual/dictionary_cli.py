
import argparse
import json
import os
import tempfile

from immersionkitconnect.database.connection import connect
from immersionkitconnect.database.schema import initialize_database

from immersionkitconnect.dictionaries.importer import DictionaryImporter
from immersionkitconnect.dictionaries.repository import DictionaryRepository
from immersionkitconnect.dictionaries.service import DictionaryService


def main():
    parser = argparse.ArgumentParser(
        description="Test Yomitan dictionary importing and lookup"
    )

    parser.add_argument(
        "dictionary",
        help="Path to a Yomitan dictionary ZIP file",
    )

    args = parser.parse_args()

    dictionary_path = os.path.abspath(args.dictionary)

    if not os.path.isfile(dictionary_path):
        parser.error(f"Dictionary file not found: {dictionary_path}")

    if not dictionary_path.lower().endswith(".zip"):
        parser.error("Currently only ZIP dictionaries are supported")

    with tempfile.TemporaryDirectory() as temp_dir:
        database_path = os.path.join(
            temp_dir,
            "test_dictionaries.sqlite3",
        )

        print("=" * 60)
        print("ImmersionKit Connect - Dictionary Test")
        print("=" * 60)

        print(f"\nDictionary: {dictionary_path}")
        print(f"Database:   {database_path}")

        # Initialize database
        db = connect(database_path)
        initialize_database(db)

        # Initialize dictionary service
        repository = DictionaryRepository(db)
        importer = DictionaryImporter()

        service = DictionaryService(
            repository,
            importer,
        )

        try:
            # Import dictionary
            print("\nImporting dictionary...")

            result = service.import_zip(dictionary_path)

            print("\nImport completed!")
            print(f"Title:   {result['title']}")
            print(f"Source:  {result['source_id']}")
            print(f"Entries: {result['count']:,}")

            print("\nDatabase statistics:")

            for title, count in repository.get_statistics():
                print(f"  {title}: {count:,} definitions")

            # Interactive lookup
            print("\n" + "=" * 60)
            print("Dictionary lookup")
            print("Enter a Japanese word, or type 'exit' to quit.")
            print("=" * 60)

            while True:
                word = input("\nWord: ").strip()

                if word.lower() in ("exit", "quit"):
                    break

                if not word:
                    continue

                results = service.lookup(word)

                if not results:
                    print("No results found.")
                    continue

                print(f"\nFound {len(results)} result(s):\n")

                for term, reading, definition, source in results:
                    print(f"Term:       {term}")
                    print(f"Reading:    {reading}")
                    print(f"Dictionary: {source}")

                    try:
                        parsed_definition = json.loads(definition)
                        print(
                            "Definition:",
                            json.dumps(
                                parsed_definition,
                                ensure_ascii=False,
                                indent=2,
                            ),
                        )
                    except json.JSONDecodeError:
                        print("Definition:", definition)

                    print("-" * 50)

        finally:
            db.close()

        print("\nTemporary database cleaned up.")


if __name__ == "__main__":
    main()
