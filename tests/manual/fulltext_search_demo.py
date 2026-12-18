"""Build and query the prototype index from bundled JSONL fixtures.

Run from the repository root:
    python tests/manual/fulltext_search_demo.py --language ko --query 고양이를
    python tests/manual/fulltext_search_demo.py --language ja --query 猫

Japanese execution requires the managed MeCab UniDic plugin to be installed
and enabled. Tests use a deterministic fake tokenizer and do not need MeCab.
"""
import argparse
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT.parent))

from immersionkitconnect.fulltext_search.database import FullTextDatabase
from immersionkitconnect.fulltext_search.service import FullTextSearchService


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--language", choices=("ja", "ko"), default="ko")
    parser.add_argument("--query", required=True)
    parser.add_argument("--database", help="Persistent database path; defaults to a temporary file")
    args = parser.parse_args()

    temporary = None
    if args.database:
        database_path = Path(args.database)
    else:
        temporary = tempfile.TemporaryDirectory(prefix="ik-fulltext-")
        database_path = Path(temporary.name) / "fulltext.sqlite3"

    database = FullTextDatabase(database_path)
    service = FullTextSearchService(database)
    fixture = ROOT / "tests" / "fixtures" / "fulltext" / ("japanese.jsonl" if args.language == "ja" else "korean.jsonl")
    try:
        with fixture.open(encoding="utf-8") as source:
            for line in source:
                record = json.loads(line)
                service.index_sentence(**record)
        results = service.search(args.language, args.query)
        print(json.dumps({"database": str(database_path), "count": len(results), "results": results}, ensure_ascii=False, indent=2))
    finally:
        service.close()
        if temporary is not None:
            temporary.cleanup()


if __name__ == "__main__":
    main()
