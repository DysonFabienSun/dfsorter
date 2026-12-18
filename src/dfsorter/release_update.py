"""Public release lookup, download, and safe replacement of a portable copy."""

import hashlib
import json
import logging
import os
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

from PySide6.QtCore import QT_TRANSLATE_NOOP, QCoreApplication

from .app_paths import ROOT
from .i18n import install_translators, read_settings

if sys.platform == "win32":
    import winreg
else:
    winreg = None

translate = QCoreApplication.translate

REPO = "DysonFabienSun/dfsorter"
ASSET_SUFFIX = "-Windows-x64.zip"
_UNINSTALL_KEY = (
    r"Software\Microsoft\Windows\CurrentVersion\Uninstall\{2C5D1F79-FFAA-44F3-99DE-69F8405CAC58}_is1"
)
DOWNLOAD_SOURCES = (
    ("gh-proxy.org", "gh-proxy"),
    (QT_TRANSLATE_NOOP("release_update", "GitHub (direct)"), "github"),
)
DEFAULT_DOWNLOAD_SOURCE = "gh-proxy"


def download_source(value):
    return value if value in dict(DOWNLOAD_SOURCES).values() else DEFAULT_DOWNLOAD_SOURCE


def release_download_url(release, source=DEFAULT_DOWNLOAD_SOURCE):
    if download_source(source) == "gh-proxy":
        return "https://gh-proxy.org/" + release["url"]
    return release["url"]


def release_filename(release):
    return f"DFSorter-v{release['version']}{ASSET_SUFFIX}"


MANAGED = {
    "DFSorter.exe",
    "DFSorterUpdater.exe",
    "_internal",
    "bin",
    "runtime",
    "resources",
    "defaults",
    "licenses",
    "LICENSE",
    "THIRD-PARTY-NOTICES.txt",
    "release.json",
}


def installed_release(root=ROOT):
    manifest = root / "release.json"
    return json.loads(manifest.read_text(encoding="utf-8")) if manifest.is_file() else None


def version_tuple(version):
    value = version.removeprefix("v").split(".")
    if len(value) != 3 or not all(part.isdigit() for part in value):
        raise ValueError(
            translate("release_update", "Invalid release version: {version}").format(
                version=version
            )
        )
    return tuple(map(int, value))


def latest_release():
    request = urllib.request.Request(
        f"https://api.github.com/repos/{REPO}/releases/latest",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "DFSorter-Updater"},
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        release = json.load(response)
    tag = release["tag_name"]
    version_tuple(tag)
    asset_name = f"DFSorter-{tag}{ASSET_SUFFIX}"
    asset = next((item for item in release["assets"] if item["name"] == asset_name), None)
    if not asset or not asset.get("digest", "").startswith("sha256:"):
        raise ValueError(translate("release_update", "Release ZIP or SHA-256 digest missing"))
    return {
        "version": release["tag_name"].removeprefix("v"),
        "url": asset["browser_download_url"],
        "sha256": asset["digest"][7:],
        "size": asset.get("size", 0),
    }


def verify_release(release, archive, cancelled=lambda: False, progress=lambda *_: None):
    digest = hashlib.sha256()
    total = archive.stat().st_size
    processed = 0
    progress(processed, total)
    with archive.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            if cancelled():
                raise InterruptedError(translate("release_update", "Update verification canceled"))
            digest.update(chunk)
            processed += len(chunk)
            progress(processed, total)
    if cancelled():
        raise InterruptedError(translate("release_update", "Update verification canceled"))
    if digest.hexdigest().lower() != release["sha256"].lower():
        raise ValueError(translate("release_update", "Release ZIP SHA-256 mismatch"))


def download_release(
    release, destination, cancelled=lambda: False, progress=lambda *_: None,
    source=DEFAULT_DOWNLOAD_SOURCE,
):
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(".partial")
    digest = hashlib.sha256()
    total = release.get("size", 0)
    downloaded = 0
    progress(downloaded, total)
    try:
        request = urllib.request.Request(
            release_download_url(release, source), headers={"User-Agent": "DFSorter-Updater"}
        )
        with (
            urllib.request.urlopen(request, timeout=30) as response,
            temporary.open("wb") as output,
        ):
            if not total:
                try:
                    total = int(response.headers.get("Content-Length", 0))
                except (AttributeError, TypeError, ValueError):
                    total = 0
            progress(downloaded, total)
            while chunk := response.read(1024 * 1024):
                if cancelled():
                    raise InterruptedError(translate("release_update", "Update download canceled"))
                output.write(chunk)
                digest.update(chunk)
                downloaded += len(chunk)
                progress(downloaded, total)
        if cancelled():
            raise InterruptedError(translate("release_update", "Update download canceled"))
        if digest.hexdigest().lower() != release["sha256"].lower():
            raise ValueError(translate("release_update", "Release ZIP SHA-256 mismatch"))
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)


def _verify_archive(archive, destination, version):
    with zipfile.ZipFile(archive) as package:
        entries = package.infolist()
        seen = set()
        for entry in entries:
            path = PurePosixPath(entry.filename)
            if (
                "\\" in entry.filename
                or ":" in entry.filename
                or not path.parts
                or path.parts[0] != "DFSorter"
                or ".." in path.parts
                or path.is_absolute()
                or (len(path.parts) > 1 and path.parts[1] not in MANAGED)
                or (entry.external_attr >> 16) & 0o170000 == 0o120000
            ):
                raise ValueError(
                    translate("release_update", "Invalid release ZIP entry: {filename}").format(
                        filename=entry.filename
                    )
                )
            if not entry.is_dir():
                if entry.filename in seen:
                    raise ValueError(
                        translate(
                            "release_update", "Duplicate release ZIP entry: {filename}"
                        ).format(filename=entry.filename)
                    )
                seen.add(entry.filename)
        package.extractall(destination)
    staged = destination / "DFSorter"
    manifest = json.loads((staged / "release.json").read_text(encoding="utf-8"))
    if manifest.get("version") != version or manifest.get("repo") != REPO:
        raise ValueError(
            translate("release_update", "Release manifest does not match the selected version")
        )
    if set(manifest.get("managed", [])) != MANAGED:
        raise ValueError(
            translate("release_update", "Release manifest has an unexpected file layout")
        )
    files = manifest.get("files")
    if not isinstance(files, dict) or not files:
        raise ValueError(translate("release_update", "Release file hashes missing"))
    actual = {path.relative_to(staged).as_posix() for path in staged.rglob("*") if path.is_file()}
    if actual != set(files) | {"release.json"}:
        raise ValueError(
            translate("release_update", "Release ZIP contains unexpected or missing files")
        )
    for name, expected in files.items():
        path = PurePosixPath(name)
        if (
            not path.parts
            or path.is_absolute()
            or ".." in path.parts
            or path.parts[0] not in MANAGED
        ):
            raise ValueError(
                translate("release_update", "Invalid release file path: {name}").format(name=name)
            )
        target = staged.joinpath(*path.parts)
        digest = hashlib.sha256()
        if not target.is_file():
            raise ValueError(
                translate("release_update", "Release file missing: {name}").format(name=name)
            )
        with target.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        if digest.hexdigest() != expected:
            raise ValueError(
                translate("release_update", "Release file verification failed: {name}").format(
                    name=name
                )
            )
    return staged


def _wait_for_exit(pid):
    if os.name != "nt":
        return
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel.WaitForSingleObject.restype = wintypes.DWORD
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.OpenProcess(0x00100000, False, pid)
    if not handle:
        if ctypes.get_last_error() == 87:  # Process already exited.
            return
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        if kernel.WaitForSingleObject(handle, 120_000) != 0:
            raise TimeoutError(
                translate("release_update", "DFSorter did not close before the update")
            )
    finally:
        kernel.CloseHandle(handle)


def _refresh_installed_version(root: Path, version: str) -> None:
    if winreg is None:
        return
    try:
        try:
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, _UNINSTALL_KEY, 0, winreg.KEY_READ | winreg.KEY_SET_VALUE,
            )
        except FileNotFoundError:
            return
        with key:
            location, _ = winreg.QueryValueEx(key, "InstallLocation")
            if isinstance(location, str) and location and (
                os.path.normcase(str(Path(location).resolve())) == os.path.normcase(str(root))
            ):
                winreg.SetValueEx(key, "DisplayVersion", 0, winreg.REG_SZ, version)
    except OSError as error:
        logging.warning("Could not update the installed DFSorter version: %s", error)


def apply_update(root, archive, version, parent_pid=0, expected_sha256=None):
    root = Path(root).resolve()
    old = installed_release(root)
    if not old or version_tuple(version) <= version_tuple(old["version"]):
        raise ValueError(
            translate("release_update", "Update must be newer than the installed portable release")
        )
    if set(old.get("managed", [])) != MANAGED:
        raise ValueError(translate("release_update", "Installed release layout is not recognized"))
    if expected_sha256:
        digest = hashlib.sha256()
        with Path(archive).open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        if digest.hexdigest() != expected_sha256.lower():
            raise ValueError(
                translate("release_update", "Downloaded release ZIP changed after verification")
            )
    work = root / "cache" / "update"
    staged_directory = work / f"staged-{version}"
    if staged_directory.exists():
        shutil.rmtree(staged_directory)
    staged = _verify_archive(archive, staged_directory, version)
    if parent_pid:
        _wait_for_exit(parent_pid)
    backup = root / "backups" / "updates" / f"before-{version}-{int(time.time())}"
    backup.mkdir(parents=True)
    for name in ("data", "configs"):
        source = root / name
        if source.exists():
            shutil.copytree(source, backup / name)
    previous = backup / "application"
    previous.mkdir()
    moved_old = []
    moved_new = []
    try:
        for name in sorted(MANAGED):
            source = root / name
            if source.exists():
                os.replace(source, previous / name)
                moved_old.append(name)
        for name in sorted(MANAGED):
            os.replace(staged / name, root / name)
            moved_new.append(name)
    except Exception:
        for name in reversed(moved_new):
            target = root / name
            if target.is_dir():
                shutil.rmtree(target)
            else:
                target.unlink(missing_ok=True)
        for name in reversed(moved_old):
            os.replace(previous / name, root / name)
        raise
    finally:
        shutil.rmtree(staged_directory, ignore_errors=True)
    _refresh_installed_version(root, version)
    subprocess.Popen([str(root / "DFSorter.exe")], cwd=root)
    return backup


def updater_main():
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--parent-pid", type=int, required=True)
    parser.add_argument("--sha256", required=True)
    args = parser.parse_args()
    application = QCoreApplication.instance() or QCoreApplication([sys.argv[0]])
    settings, _error = read_settings(args.root / "data/settings.yaml")
    install_translators(application, args.root, settings.get("language"), bundle_root=args.root)
    try:
        apply_update(args.root, args.archive, args.version, args.parent_pid, args.sha256)
    except Exception as error:
        log = args.root / "cache" / "update" / "update-error.txt"
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text(str(error), encoding="utf-8")
        if os.name == "nt":
            import ctypes

            ctypes.windll.user32.MessageBoxW(
                0, str(error), translate("release_update", "DFSorter update failed"), 0x10
            )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(updater_main())
