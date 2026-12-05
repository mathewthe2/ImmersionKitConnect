import json
import os
import zipfile


class DictionaryImporter:

    def get_dictionary_title(self, path):
        title = os.path.splitext(
            os.path.basename(path)
        )[0]

        with zipfile.ZipFile(path) as archive:
            try:
                index = json.loads(
                    archive.read("index.json").decode("utf-8")
                )

                title = (
                    index.get("title")
                    or index.get("dictionary", {}).get("title")
                    or title
                )

            except (KeyError, ValueError, AttributeError):
                pass

        return title

    def _parse_bank(self, text):
        try:
            data = json.loads(text)

            if isinstance(data, dict):
                data = data.get("entries", [])

        except json.JSONDecodeError:
            # NDJSON fallback
            data = []

            for line in text.splitlines():
                line = line.strip()

                if not line:
                    continue

                try:
                    data.append(json.loads(line))
                except json.JSONDecodeError:
                    continue

        if not isinstance(data, list):
            return

        for entry in data:
            if not isinstance(entry, list) or len(entry) < 6:
                continue

            term = str(entry[0] or "")
            reading = str(entry[1] or "")

            if not term:
                continue

            definitions = entry[5]

            if not isinstance(definitions, list):
                continue

            for definition in definitions:
                yield {
                    "term": term,
                    "reading": reading,
                    "definition_json": json.dumps(
                        definition,
                        ensure_ascii=False,
                    ),
                }

    def iter_entries(self, path):
        with zipfile.ZipFile(path) as archive:

            bank_names = sorted(
                name
                for name in archive.namelist()
                if (
                    name.lower().endswith(".json")
                    and "term_bank" in os.path.basename(name).lower()
                    and "term_meta_bank" not in name.lower()
                )
            )

            if not bank_names:
                raise ValueError(
                    "No term_bank JSON files found in dictionary ZIP"
                )

            for name in bank_names:
                text = archive.read(name).decode(
                    "utf-8",
                    errors="replace",
                )

                yield from self._parse_bank(text)