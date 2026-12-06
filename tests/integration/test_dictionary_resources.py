
import tempfile
import zipfile

from pathlib import Path

from immersionkitconnect.dictionaries.rendering import (
    DictionaryResourceManager,
    render_definition,
)


def create_test_dictionary(path):
    with zipfile.ZipFile(path, "w") as archive:

        archive.writestr(
            "index.json",
            '{"title": "Test Dictionary"}',
        )

        archive.writestr(
            "images/example.png",
            b"fake-png-content",
        )

        archive.writestr(
            "audio/example.mp3",
            b"fake-mp3-content",
        )


def test_image_resolution():
    with tempfile.TemporaryDirectory() as temp:

        temp = Path(temp)

        zip_path = temp / "dictionary.zip"
        cache_path = temp / "cache"

        create_test_dictionary(zip_path)

        resolver = DictionaryResourceManager(
            zip_path,
            cache_path,
        )

        result = resolver.resolve(
            "images/example.png"
        )

        assert result is not None
        assert result.exists()
        assert result.read_bytes() == b"fake-png-content"

        print("Image resolution: PASSED")


def test_audio_resolution():
    with tempfile.TemporaryDirectory() as temp:

        temp = Path(temp)

        zip_path = temp / "dictionary.zip"
        cache_path = temp / "cache"

        create_test_dictionary(zip_path)

        resolver = DictionaryResourceManager(
            zip_path,
            cache_path,
        )

        result = resolver.resolve(
            "audio/example.mp3"
        )

        assert result is not None
        assert result.exists()

        print("Audio resolution: PASSED")


def test_missing_resource():
    with tempfile.TemporaryDirectory() as temp:

        temp = Path(temp)

        zip_path = temp / "dictionary.zip"

        create_test_dictionary(zip_path)

        resolver = DictionaryResourceManager(
            zip_path,
            temp / "cache",
        )

        assert resolver.resolve(
            "images/missing.png"
        ) is None

        print("Missing resource: PASSED")


def test_path_traversal():
    with tempfile.TemporaryDirectory() as temp:

        temp = Path(temp)

        zip_path = temp / "dictionary.zip"

        create_test_dictionary(zip_path)

        resolver = DictionaryResourceManager(
            zip_path,
            temp / "cache",
        )

        assert resolver.resolve(
            "../../etc/passwd"
        ) is None

        assert resolver.resolve(
            "/etc/passwd"
        ) is None

        print("Path traversal protection: PASSED")


def test_image_rendering():
    with tempfile.TemporaryDirectory() as temp:

        temp = Path(temp)

        zip_path = temp / "dictionary.zip"

        create_test_dictionary(zip_path)

        resolver = DictionaryResourceManager(
            zip_path,
            temp / "cache",
        )

        definition = {
            "type": "structured-content",
            "content": {
                "tag": "img",
                "src": "images/example.png",
                "alt": "Example image",
            },
        }

        result = render_definition(
            definition,
            resource_resolver=resolver,
        )

        assert "<img" in result
        assert "file://" in result
        assert "Example image" in result

        print("Image rendering: PASSED")


def test_audio_rendering():
    with tempfile.TemporaryDirectory() as temp:

        temp = Path(temp)

        zip_path = temp / "dictionary.zip"

        create_test_dictionary(zip_path)

        resolver = DictionaryResourceManager(
            zip_path,
            temp / "cache",
        )

        definition = {
            "tag": "audio",
            "src": "audio/example.mp3",
        }

        result = render_definition(
            definition,
            resource_resolver=resolver,
        )

        assert "<audio" in result
        assert "controls" in result
        assert "file://" in result

        print("Audio rendering: PASSED")


if __name__ == "__main__":
    tests = [
        test_image_resolution,
        test_audio_resolution,
        test_missing_resource,
        test_path_traversal,
        test_image_rendering,
        test_audio_rendering,
    ]

    for test in tests:
        test()

    print("\nAll resource tests passed!")
