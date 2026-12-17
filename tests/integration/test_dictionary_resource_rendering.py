import tempfile
import zipfile
from pathlib import Path

from immersionkitconnect.dictionaries.rendering import (
    DictionaryResourceManager,
    render_definition,
)


def test_yomitan_path_image_renders_file_url_from_zip():
    with tempfile.TemporaryDirectory() as temp:
        temp = Path(temp)
        archive_path = temp / "dictionary.zip"
        with zipfile.ZipFile(archive_path, "w") as archive:
            archive.writestr("images/term.png", b"image-bytes")

        resolver = DictionaryResourceManager(archive_path, temp / "cache")
        result = render_definition({
            "type": "structured-content",
            "content": {
                "tag": "img",
                "path": "images/term.png",
                "alt": "term illustration",
            },
        }, resource_resolver=resolver)

        assert 'src="file://' in result
        assert 'alt="term illustration"' in result
