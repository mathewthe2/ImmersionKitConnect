# ImmersionKit Connect

An Anki add-on for Japanese immersion workflows and dictionary lookup.

## Development

Reload the add-on from Anki's debug console:

```python
import immersionkitconnect.dev as dev
dev.reload_addon()
```

Then press Cmd+Return to refresh.

## Dictionary lookup

Use **Immersion Kit → Look up word** to search dictionaries installed through
**IK Connect Settings → Dictionaries**.

During review, select text in the card and release the mouse button to open
the dictionary popup beside the selected text. The popup uses the same
installed dictionaries and renderer as the full lookup dialog.

Dictionary data is stored per Anki profile:

```text
<Anki profile>/immersionkitconnect/
    dictionaries.sqlite3
    media/
```

Dictionary ZIP imports run in an Anki background operation. The importer reads
`term_bank_*.json`, `kanji_bank_*.json`, `tag_bank_*.json`, and
`term_meta_bank_*.json` files. Pitch metadata is imported from
`term_meta_bank` rows of type `pitch`; pitch tags are resolved through the
same dictionary's `tag_bank`. Pitch contours and downstep positions are
displayed in the reviewer popup and manual lookup dialog. Kanji results are
also shown in both lookup surfaces.

Re-importing the same archive path reuses the existing installed source instead
of inserting a second copy. If the archive contents change, remove the existing
source before importing it again.


## Custom lookup engines

ImmersionKit Connect supports custom lookup engines in the reviewer popup. The
built-in **Immersion Kit**, **YouGlish**, and **Massif** engines are available
from the popup header; the existing **Dictionary** engine remains the default.

Massif searches Japanese example sentences using its JSON search endpoint
(`/ja/search?q=...&fmt=json&toks=1`). Results are rendered directly in the
popup, so the Massif website itself does not need to load in the embedded
WebView. Matching keywords are highlighted, source titles link to the original
source when available, and **Show more** fetches additional results. The
number of results loaded per batch can be configured in
**IK Connect Settings → Search Engines → Massif → Settings**.

Open **IK Connect Settings → Search Engines** to enable or disable engines and
configure their engine-specific settings. Engine settings are stored inside
the active ImmersionKit Connect settings profile. The Immersion Kit API key is
optional; leave it blank to make requests without the `X-API-Key` header.
Configure the result limit, category, and locale in the same tab.

### Adding another engine

A search engine is a trusted Python module. Place a `.py` file in either:

- The add-on's `search_engines/` directory (bundled engines).
- `<Anki profile>/immersionkitconnect/search_engines/` (user-installed engines).

Each module exports an `ENGINE` dictionary and a `render(query, settings)`
function. The metadata defines a unique engine ID, display name, description,
and optional list of settings. Supported setting types are `text`, `password`,
`number`, `checkbox`, and `select`. The renderer receives the search text and the
settings dictionary and returns an HTML fragment for the popup WebView.

Only install engine modules from sources you trust: Python engines run with the
same permissions as the add-on.
