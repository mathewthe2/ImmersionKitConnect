"""Local search-engine package installation, separate from add-on plugins."""
import json
import os
import shutil
import tempfile
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from aqt import mw
from aqt.qt import QApplication


DOWNLOAD_CHUNK_SIZE = 1024 * 1024


def search_engine_dir(engine_id):
    if not engine_id or not engine_id.replace("-", "").replace("_", "").isalnum():
        raise ValueError("Invalid search engine id.")
    base = Path(mw.pm.profileFolder()) / "immersionkitconnect"
    target = base / "search_engines" / engine_id
    # Migrate earlier Kanji Map installations from the old plugin-owned path.
    legacy = base / "plugins" / engine_id
    if engine_id == "kanji-map" and not target.exists() and legacy.is_dir():
        target.parent.mkdir(parents=True, exist_ok=True)
        legacy.rename(target)
    return target


def search_engine_state(engine_id):
    path = search_engine_dir(engine_id) / "install.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def search_engine_installed(engine_id):
    root = search_engine_dir(engine_id)
    state = search_engine_state(engine_id)
    return bool(state and state.get("version") and (root / "index.html").is_file())


def remove_search_engine(engine_id):
    root = search_engine_dir(engine_id)
    if root.exists():
        shutil.rmtree(root)


def check_search_engine_update(package):
    """Return the latest GitHub release when it is newer than the installed build."""
    import re
    request = urllib.request.Request(
        "https://api.github.com/repos/mathewthe2/the-kanji-map/releases/latest",
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "ImmersionKitConnect-SearchEngineManager",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        release = json.loads(response.read().decode("utf-8"))
    tag = str(release.get("tag_name", ""))
    version = tag.removeprefix("ik-v").removeprefix("v")
    if not re.fullmatch(r"\d+(?:\.\d+)*", version):
        raise ValueError("The latest Kanji Map release has an invalid version tag: {}".format(tag))
    installed = str((search_engine_state(package["id"]) or {}).get("version", "0"))
    def parts(value):
        try:
            return tuple(int(part) for part in value.split("."))
        except ValueError:
            return ()
    latest_parts = parts(version)
    installed_parts = parts(installed)
    width = max(len(latest_parts), len(installed_parts))
    if (latest_parts + (0,) * (width - len(latest_parts))) <= (
        installed_parts + (0,) * (width - len(installed_parts))
    ):
        return None
    asset = next(
        (item for item in release.get("assets", []) if item.get("name") == "kanji-map.zip"),
        None,
    )
    if asset is None or not asset.get("browser_download_url"):
        raise ValueError("The latest Kanji Map release does not contain kanji-map.zip.")
    return {"version": version, "source_url": asset["browser_download_url"]}


def install_search_engine(package, progress):
    engine_id = package["id"]
    target = search_engine_dir(engine_id)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, archive_path = tempfile.mkstemp(
        prefix="ik-search-engine-", suffix=".zip", dir=str(target.parent)
    )
    os.close(fd)
    staging = target.parent / ("." + engine_id + "-staging")
    backup = target.parent / ("." + engine_id + "-backup")
    stage = "downloading package"
    request = urllib.request.Request(
        package["source_url"],
        headers={"User-Agent": "ImmersionKitConnect-SearchEngineManager"},
    )
    try:
        with urllib.request.urlopen(request, timeout=180) as response, open(archive_path, "wb") as output:
            total = int(response.headers.get("Content-Length", "0") or 0)
            received = 0
            while True:
                chunk = response.read(DOWNLOAD_CHUNK_SIZE)
                if not chunk:
                    break
                output.write(chunk)
                received += len(chunk)
                progress.setRange(0, 100 if total else 0)
                if total:
                    progress.setValue(min(70, int(received * 70 / total)))
                progress.setLabelText(
                    "Downloading {} ({:.1f} MB)".format(package["name"], received / 1048576)
                )
                QApplication.processEvents()
                if progress.wasCanceled():
                    raise InterruptedError("Installation cancelled.")

        stage = "validating and extracting package"
        progress.setRange(0, 100)
        progress.setValue(70)
        progress.setLabelText("Validating {} package…".format(package["name"]))
        QApplication.processEvents()
        with zipfile.ZipFile(archive_path) as archive:
            members = archive.infolist()
            total_size = sum(member.file_size for member in members)
            if total_size > 1024 * 1024 * 1024:
                raise ValueError("Package expands beyond the 1 GiB installation limit.")
            if any(
                Path(member.filename).is_absolute()
                or ".." in Path(member.filename).parts
                for member in members
            ):
                raise ValueError("Package contains an unsafe archive path.")
            if "index.html" not in {
                Path(member.filename).as_posix() for member in members
            }:
                raise ValueError("Package is missing index.html at the archive root.")
            if staging.exists():
                shutil.rmtree(staging)
            staging.mkdir(parents=True)
            extracted = 0
            for member in members:
                if member.is_dir():
                    continue
                destination = staging / Path(member.filename)
                destination.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(member) as source, open(destination, "wb") as output:
                    while True:
                        chunk = source.read(DOWNLOAD_CHUNK_SIZE)
                        if not chunk:
                            break
                        output.write(chunk)
                        extracted += len(chunk)
                        progress.setValue(72 + int(26 * extracted / max(total_size, 1)))
                        progress.setLabelText(
                            "Extracting {} ({:.1f}/{:.1f} MB)".format(
                                package["name"], extracted / 1048576, total_size / 1048576
                            )
                        )
                        QApplication.processEvents()
                        if progress.wasCanceled():
                            raise InterruptedError("Installation cancelled.")

        stage = "writing search engine metadata"
        previous = search_engine_state(engine_id) or {}
        state = {
            "id": engine_id,
            "version": package["version"],
            "enabled": bool(previous.get("enabled", package.get("enabled_by_default", True))),
            "installed_at": datetime.now(timezone.utc).isoformat(),
        }
        (staging / "install.json").write_text(
            json.dumps(state, indent=2) + "\n", encoding="utf-8"
        )

        stage = "replacing installed search engine"
        if backup.exists():
            shutil.rmtree(backup)
        if target.exists():
            target.rename(backup)
        staging.rename(target)
        if backup.exists():
            shutil.rmtree(backup)
        progress.setValue(100)
    except Exception:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
        if backup.exists() and not target.exists():
            backup.rename(target)
        raise
    finally:
        try:
            os.remove(archive_path)
        except OSError:
            pass
