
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
