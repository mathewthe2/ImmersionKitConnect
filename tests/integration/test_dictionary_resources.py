import tempfile
import zipfile

from pathlib import Path

from immersionkitconnect.dictionaries.rendering import (
    DictionaryResourceManager,
    render_definition,
)


def create_test_dictionary(path):
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("index.json", '{"title": "Test Dictionary"}')
        archive.writestr("images/example.png", b"fake-png-content")
        archive.writestr("images/with space.png", b"space-image")
        archive.writestr("audio/example.mp3", b"fake-mp3-content")


def test_resource_manager_extracts_image_and_audio():
    with tempfile.TemporaryDirectory() as temp:
        temp = Path(temp)
        zip_path = temp / "dictionary.zip"
        create_test_dictionary(zip_path)
        resolver = DictionaryResourceManager(zip_path, temp / "cache")

        image = resolver.resolve("images/example.png")
        audio = resolver.resolve("audio/example.mp3")
        assert image is not None and image.read_bytes() == b"fake-png-content"
        assert audio is not None and audio.read_bytes() == b"fake-mp3-content"


def test_missing_and_unsafe_resources_are_rejected():
    with tempfile.TemporaryDirectory() as temp:
        temp = Path(temp)
        zip_path = temp / "dictionary.zip"
        create_test_dictionary(zip_path)
        resolver = DictionaryResourceManager(zip_path, temp / "cache")

        for resource in (
            "images/missing.png",
            "../../etc/passwd",
            "%2e%2e/etc/passwd",
            "/etc/passwd",
            "C:/Windows/win.ini",
        ):
            assert resolver.resolve(resource) is None


def test_structured_content_image_uses_yomitan_path():
    with tempfile.TemporaryDirectory() as temp:
        temp = Path(temp)
        zip_path = temp / "dictionary.zip"
        create_test_dictionary(zip_path)
        resolver = DictionaryResourceManager(zip_path, temp / "cache")

        definition = {
            "type": "structured-content",
            "content": {
                "tag": "img",
                "path": "images/example.png",
                "alt": "Example image",
                "width": 120,
                "height": 80,
                "sizeUnits": "px",
            },
        }
        rendered = render_definition(definition, resource_resolver=resolver)

        assert "<img" in rendered
        assert "file://" in rendered
        assert "Example image" in rendered
        assert 'width:120px' in rendered
        assert 'height:80px' in rendered


def test_structured_content_image_supports_existing_src_format():
    with tempfile.TemporaryDirectory() as temp:
        temp = Path(temp)
        zip_path = temp / "dictionary.zip"
        create_test_dictionary(zip_path)
        resolver = DictionaryResourceManager(zip_path, temp / "cache")

        rendered = render_definition({
            "tag": "img",
            "src": "images/example.png",
        }, resource_resolver=resolver)
        assert "file://" in rendered


def test_image_path_wins_over_src_for_yomitan_nodes():
    with tempfile.TemporaryDirectory() as temp:
        temp = Path(temp)
        zip_path = temp / "dictionary.zip"
        create_test_dictionary(zip_path)
        resolver = DictionaryResourceManager(zip_path, temp / "cache")

        rendered = render_definition({
            "tag": "img",
            "path": "images/with%20space.png",
            "src": "https://example.com/fallback.png",
        }, resource_resolver=resolver)
        assert "with%20space.png" not in rendered
        assert "file://" in rendered
        assert "https://example.com/fallback.png" not in rendered


def test_image_without_resolver_does_not_expose_local_path():
    rendered = render_definition({
        "tag": "img",
        "path": "images/example.png",
    })
    assert "<img" in rendered
    assert "src=" not in rendered


if __name__ == "__main__":
    for test in (
        test_resource_manager_extracts_image_and_audio,
        test_missing_and_unsafe_resources_are_rejected,
        test_structured_content_image_uses_yomitan_path,
        test_structured_content_image_supports_existing_src_format,
        test_image_path_wins_over_src_for_yomitan_nodes,
        test_image_without_resolver_does_not_expose_local_path,
    ):
        test()
    print("All dictionary resource tests passed!")
