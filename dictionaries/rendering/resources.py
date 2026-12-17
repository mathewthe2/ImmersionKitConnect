
import hashlib
import os
import zipfile

from pathlib import Path
from urllib.parse import unquote


SUPPORTED_EXTENSIONS = {
    # Images
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".svg",

    # Audio
    ".mp3",
    ".ogg",
    ".wav",
    ".m4a",
    ".opus",
}

MAX_RESOURCE_SIZE = 50 * 1024 * 1024


class DictionaryResourceManager:

    def __init__(self, dictionary_path, cache_dir):
        self.dictionary_path = Path(dictionary_path).resolve()
        self.cache_dir = Path(cache_dir).resolve()

        if not self.dictionary_path.is_file():
            raise FileNotFoundError(self.dictionary_path)

        self.cache_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        stat = self.dictionary_path.stat()

        cache_identity = hashlib.sha256(
            (
                str(self.dictionary_path)
                + str(stat.st_mtime_ns)
                + str(stat.st_size)
            ).encode("utf-8")
        ).hexdigest()[:16]

        self.cache_dir = self.cache_dir / cache_identity
        self.cache_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

    def _normalize_path(self, resource_path):
        """
        Normalize a dictionary-relative resource path.

        Reject absolute paths and path traversal.
        """

        if not isinstance(resource_path, str):
            return None

        resource_path = unquote(resource_path).replace("\\", "/")

        if not resource_path or "\x00" in resource_path:
            return None

        if resource_path.startswith("/"):
            return None

        if ":" in resource_path:
            return None

        parts = resource_path.split("/")

        if any(part in ("", ".", "..") for part in parts):
            return None

        return "/".join(parts)

    def resolve(self, resource_path):
        """
        Extract a resource from the dictionary ZIP.

        Returns:
            Path to extracted resource, or None.
        """

        normalized = self._normalize_path(resource_path)

        if normalized is None:
            return None

        extension = Path(normalized).suffix.lower()

        if extension not in SUPPORTED_EXTENSIONS:
            return None

        try:
            with zipfile.ZipFile(self.dictionary_path) as archive:

                try:
                    info = archive.getinfo(normalized)
                except KeyError:
                    return None

                if info.is_dir():
                    return None

                # Reject symbolic links.
                unix_mode = info.external_attr >> 16

                if (unix_mode & 0o170000) == 0o120000:
                    return None

                if info.file_size > MAX_RESOURCE_SIZE:
                    return None

                destination = self.cache_dir.joinpath(
                    *normalized.split("/")
                ).resolve()

                # Ensure destination remains inside cache directory.
                if not destination.is_relative_to(self.cache_dir):
                    return None

                if destination.is_file():
                    if destination.stat().st_size == info.file_size:
                        return destination

                destination.parent.mkdir(
                    parents=True,
                    exist_ok=True,
                )

                data = archive.read(info)

                if len(data) != info.file_size:
                    return None

                if extension == ".svg":
                    data = self._sanitize_svg(data)
                    if data is None:
                        return None

                temporary = destination.with_name(
                    destination.name + ".tmp"
                )

                try:
                    temporary.write_bytes(data)
                    temporary.replace(destination)
                finally:
                    if temporary.exists():
                        temporary.unlink()

                return destination

        except (zipfile.BadZipFile, OSError, RuntimeError):
            return None

    @staticmethod
    def _sanitize_svg(data):
        """Strip active content and external references from SVG resources."""
        import xml.etree.ElementTree as ET

        try:
            root = ET.fromstring(data)
        except ET.ParseError:
            return None
        if root.tag.rsplit("}", 1)[-1].lower() != "svg":
            return None

        for parent in list(root.iter()):
            for child in list(parent):
                if child.tag.rsplit("}", 1)[-1].lower() in {"script", "foreignobject"}:
                    parent.remove(child)
            for name in list(parent.attrib):
                local_name = name.rsplit("}", 1)[-1].lower()
                value = parent.attrib[name].strip()
                if local_name.startswith("on"):
                    del parent.attrib[name]
                elif local_name in {"href", "src"} and value and not value.startswith("#"):
                    del parent.attrib[name]
                elif "url(" in value.lower() and not value.lower().startswith("url(#"):
                    del parent.attrib[name]
        return ET.tostring(root, encoding="utf-8", xml_declaration=True)

    def resolve_url(self, resource_path):
        """
        Return a file:// URL for a dictionary resource.
        """

        path = self.resolve(resource_path)

        if path is None:
            return None

        return path.as_uri()


# Local HTTP resource serving for Anki's Qt WebEngine. Dictionary media is
# extracted and validated by DictionaryResourceManager, then served from a
# real ephemeral loopback port (never the port-0 allocation sentinel).
import http.server
import mimetypes
import socketserver
import threading
from urllib.parse import parse_qs, urlparse


class _DictionaryResourceRequestHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_args):
        return

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path != "/api/resource":
            self.send_error(404)
            return

        params = parse_qs(parsed.query)
        try:
            source_id = int((params.get("sid") or [""])[0])
            resource_path = (params.get("path") or [""])[0]
            manager = self.server.resources.get(source_id)
            if manager is None:
                self.send_error(404)
                return

            resource = manager.resolve(resource_path)
            if resource is None or not resource.is_file():
                self.send_error(404)
                return

            data = resource.read_bytes()
            content_type = mimetypes.guess_type(resource.name)[0] or "application/octet-stream"
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "private, max-age=3600")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(data)
        except (OSError, ValueError, TypeError):
            self.send_error(404)


class _ThreadingDictionaryHTTPServer(
    socketserver.ThreadingMixIn,
    http.server.HTTPServer,
):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address, handler):
        super().__init__(address, handler)
        self.resources = {}


class DictionaryResourceServer:
    """Serve validated dictionary ZIP assets to Qt WebEngine over HTTP."""

    def __init__(self):
        self._server = _ThreadingDictionaryHTTPServer(
            ("127.0.0.1", 0), _DictionaryResourceRequestHandler
        )
        self._thread = threading.Thread(
            target=self._server.serve_forever,
            name="ImmersionKitDictionaryResources",
            daemon=True,
        )
        self._thread.start()

    @property
    def port(self):
        return int(self._server.server_address[1])

    def update_sources(self, sources, cache_dir):
        managers = {}
        for source_id, archive_path in sources.items():
            try:
                managers[int(source_id)] = DictionaryResourceManager(
                    archive_path,
                    Path(cache_dir) / str(int(source_id)),
                )
            except (OSError, TypeError, ValueError):
                continue
        # Replace the map atomically for concurrent HTTP handler threads.
        self._server.resources = managers

    def url_for(self, source_id, resource_path):
        from urllib.parse import quote
        return "http://127.0.0.1:{}/api/resource?sid={}&path={}".format(
            self.port,
            int(source_id),
            quote(str(resource_path), safe=""),
        )

    def close(self):
        self._server.shutdown()
        self._server.server_close()


_RESOURCE_SERVER = None
_RESOURCE_SERVER_LOCK = threading.Lock()


def get_dictionary_resource_server(sources, cache_dir):
    """Return the shared server and refresh its installed dictionary sources."""
    global _RESOURCE_SERVER
    with _RESOURCE_SERVER_LOCK:
        if _RESOURCE_SERVER is None:
            _RESOURCE_SERVER = DictionaryResourceServer()
        _RESOURCE_SERVER.update_sources(sources, cache_dir)
        return _RESOURCE_SERVER
