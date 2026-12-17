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
        archive.writestr("images/stroke.svg", b'<?xml version="1.0"?><svg xmlns="http://www.w3.org/2000/svg"><path d="M0 0L1 1"/></svg>')
        archive.writestr("audio/example.mp3", b"fake-mp3-content")


def test_resource_resolution_and_security():
    with tempfile.TemporaryDirectory() as temp:
        temp = Path(temp)
        zip_path = temp / "dictionary.zip"
        create_test_dictionary(zip_path)
        resolver = DictionaryResourceManager(zip_path, temp / "cache")

        image = resolver.resolve("images/example.png")
        audio = resolver.resolve("audio/example.mp3")
        assert image is not None and image.read_bytes() == b"fake-png-content"
        assert audio is not None and audio.read_bytes() == b"fake-mp3-content"

        for resource in (
            "images/missing.png",
            "../../etc/passwd",
            "%2e%2e/etc/passwd",
            "/etc/passwd",
            "C:/Windows/win.ini",
        ):
            assert resolver.resolve(resource) is None


def test_yomitan_image_path_is_resolved_from_dictionary_zip():
    with tempfile.TemporaryDirectory() as temp:
        temp = Path(temp)
        zip_path = temp / "dictionary.zip"
        create_test_dictionary(zip_path)
        resolver = DictionaryResourceManager(zip_path, temp / "cache")

        rendered = render_definition({
            "type": "structured-content",
            "content": {
                "tag": "img",
                "path": "images/example.png",
                "alt": "Example image",
                "width": 120,
                "height": 80,
                "sizeUnits": "px",
            },
        }, resource_resolver=resolver)

        assert "<img" in rendered
        assert 'src="__IK_RESOURCE__images/example.png__"' in rendered
        assert 'alt="Example image"' in rendered
        assert "width:120px" in rendered
        assert "height:80px" in rendered
        assert 'loading="lazy"' in rendered


def test_existing_src_format_remains_supported():
    with tempfile.TemporaryDirectory() as temp:
        temp = Path(temp)
        zip_path = temp / "dictionary.zip"
        create_test_dictionary(zip_path)
        resolver = DictionaryResourceManager(zip_path, temp / "cache")

        rendered = render_definition({
            "tag": "img",
            "src": "images/example.png",
        }, resource_resolver=resolver)
        assert 'src="__IK_RESOURCE__images/example.png__"' in rendered


def test_path_wins_over_src_for_yomitan_nodes():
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

        assert 'src="__IK_RESOURCE__images/with%20space.png__"' in rendered
        assert "https://example.com/fallback.png" not in rendered


def test_image_without_resolver_does_not_expose_archive_path():
    rendered = render_definition({
        "tag": "img",
        "path": "images/example.png",
    })
    assert "<img" in rendered
    assert 'src="__IK_RESOURCE__images/example.png__"' in rendered


if __name__ == "__main__":
    for test in (
        test_resource_resolution_and_security,
        test_yomitan_image_path_is_resolved_from_dictionary_zip,
        test_existing_src_format_remains_supported,
        test_path_wins_over_src_for_yomitan_nodes,
        test_image_without_resolver_does_not_expose_archive_path,
    ):
        test()
    print("All dictionary resource tests passed!")


def test_svg_resources_are_supported():
    with tempfile.TemporaryDirectory() as temp:
        temp = Path(temp)
        zip_path = temp / "dictionary.zip"
        create_test_dictionary(zip_path)
        resolver = DictionaryResourceManager(zip_path, temp / "cache")
        image = resolver.resolve("images/stroke.svg")
        assert image is not None
        assert b"<svg" in image.read_bytes() or b":svg" in image.read_bytes()


def test_http_resource_server_uses_real_loopback_port_and_serves_archive_asset():
    import urllib.request
    from immersionkitconnect.dictionaries.rendering.resources import DictionaryResourceServer

    with tempfile.TemporaryDirectory() as temp:
        temp = Path(temp)
        zip_path = temp / "dictionary.zip"
        create_test_dictionary(zip_path)
        server = DictionaryResourceServer()
        try:
            server.update_sources({3: zip_path}, temp / "cache")
            url = server.url_for(3, "images/example.png")
            assert ":0/" not in url
            assert server.port > 0
            with urllib.request.urlopen(url, timeout=3) as response:
                assert response.status == 200
                assert response.headers.get_content_type() == "image/png"
                assert response.read() == b"fake-png-content"
        finally:
            server.close()


def test_http_resource_server_rejects_unknown_source_and_traversal():
    import urllib.error
    import urllib.request
    from immersionkitconnect.dictionaries.rendering.resources import DictionaryResourceServer

    with tempfile.TemporaryDirectory() as temp:
        temp = Path(temp)
        zip_path = temp / "dictionary.zip"
        create_test_dictionary(zip_path)
        server = DictionaryResourceServer()
        try:
            server.update_sources({3: zip_path}, temp / "cache")
            for url in (
                server.url_for(99, "images/example.png"),
                server.url_for(3, "../../etc/passwd"),
            ):
                try:
                    urllib.request.urlopen(url, timeout=3)
                except urllib.error.HTTPError as error:
                    assert error.code == 404
                else:
                    raise AssertionError("Unsafe or unknown resource was served")
        finally:
            server.close()
