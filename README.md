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

Dictionary ZIP imports run in an Anki background operation. Re-importing the
same archive path reuses the existing installed source instead of inserting a
second copy. If the archive contents change, remove the existing source before
importing it again.

## Tests

Run tests from the add-ons directory:

```bash
python -m immersionkitconnect.tests.test_database_paths
python -m immersionkitconnect.tests.test_reviewer_javascript
python -m immersionkitconnect.tests.test_dictionary_preview /path/to/dictionary.zip 彼女
python -m immersionkitconnect.tests.test_entry_rendering
python -m immersionkitconnect.tests.test_dictionary_resources
```
