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

Use **ImmersionKit → Look up word** to search dictionaries installed through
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

## Search engines

ImmersionKit Connect supports search engines in the reviewer popup. The built-in
**Immersion Kit** engine searches example sentences from the Immersion Kit API,
and **YouGlish** searches pronunciation examples. Select an engine from the
popup header; the **Dictionary** engine remains the default.

Open **IK Connect Settings → Search Engines** to enable or disable engines and
configure engine-specific settings. These settings are stored in the active
ImmersionKit Connect settings profile.

### Add a webpage search engine

Open **IK Connect Settings → Search Engines → Add Webpage Search Engine**.
Enter a name and a URL template containing `{q}` where the search term belongs.
The add-on URL-encodes the selected word or phrase before inserting it (UTF-8 for user-added templates). The bundled CUHK Lexi-CAN example uses Big5 encoding because that endpoint expects Big5 query bytes.

For example, the bundled **CUHK Lexi-CAN** engine uses:

```text
https://humanum.arts.cuhk.edu.hk/Lexis/lexi-can/search.php?q={q}
```

Only `{q}` is supported currently. Webpage engines you add, their enabled
state, and their configuration are saved per settings profile. Their results
are displayed in an embedded frame when the target website permits framing;
the generated search URL also has an **Open search results in browser** link.

### Adding a Python engine

A search engine can also be supplied as a trusted Python module. Place a `.py`
file in either the add-on's `search_engines/` directory or
`<Anki profile>/immersionkitconnect/search_engines/`. Each module exports an
`ENGINE` dictionary and a `render(query, settings)` function. Supported setting
types are `text`, `password`, `number`, `checkbox`, and `select`.

Only install Python engine modules from sources you trust: they run with the
same permissions as the add-on.
