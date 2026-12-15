"""Paths shared by source checkouts, live builds and portable Windows releases."""

import hashlib
import json
import logging
import shutil
import sys
from pathlib import Path

import yaml

from .config_merge import apply_valid_changes, merge
from .config_store import GameFile, validate_candidate
from .startup_error import LiveBuildError


def live_build() -> dict[str, str] | None:
    if not getattr(sys, "frozen", False):
        return None
    marker = Path(sys.executable).resolve().with_name("live-build.json")
    try:
        build = json.loads(marker.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise _invalid_live_build(marker, "The file is not valid JSON.") from None
    if not isinstance(build, dict):
        raise _invalid_live_build(marker, "The file does not contain a JSON object.")
    checkout = build.get("root")
    if not isinstance(checkout, str) or not checkout.strip():
        raise _invalid_live_build(marker, 'The "root" entry is missing or empty.')
    if not Path(checkout).is_dir():
        raise LiveBuildError(
            "The DFSorter checkout for this live build was not found.\n\n"
            f"{checkout}\n\n"
            "The library, settings and game fields are stored there. "
            "Restore the folder or rebuild the live build with packaging/build-live.ps1."
        )
    return build


def _invalid_live_build(marker: Path, reason: str) -> LiveBuildError:
    return LiveBuildError(
        f"The live build marker is invalid.\n\n{marker}\n{reason}\n\n"
        "Rebuild the live build with packaging/build-live.ps1."
    )


def portable_release() -> bool:
    return getattr(sys, "frozen", False) and live_build() is None


def root() -> Path:
    build = live_build()
    if build is not None:
        return Path(build["root"])
    if portable_release():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


ROOT = root()


def _resource_root() -> Path:
    if live_build() is not None:
        return Path(sys.executable).resolve().parent
    return ROOT


RESOURCE_ROOT = _resource_root()
AGENT_GUIDE = Path("dfsorter-game-config/SKILL.md")


def resource_path(path: str) -> Path:
    return RESOURCE_ROOT / path


def app_identity(*, lite: bool = False) -> tuple[str, Path, str]:
    """Return the Windows app ID, icon path and window title."""
    mascot = resource_path("resources/mascot")
    title = "DFSorter Lite" if lite else "DFSorter"
    if getattr(sys, "frozen", False):
        return "DFSorter.Desktop", mascot / "dfsorter.ico", title
    return "DFSorter.Dev", mascot / "dfsorter-dev.ico", f"{title} dev source"


def tool(name: str) -> str | None:
    bundled = resource_path(f"bin/{name}.exe")
    if portable_release() and bundled.is_file():
        return str(bundled)
    return shutil.which(name)


def agent_guide_path() -> Path:
    if portable_release():
        return ROOT / "configs/agent-skill" / AGENT_GUIDE
    return resource_path("resources/agent-skill") / AGENT_GUIDE


def install_agent_guide(source: Path, target: Path) -> None:
    shutil.copytree(source, target, dirs_exist_ok=True)


def prepare_agent_guide() -> None:
    if not portable_release():
        return
    try:
        install_agent_guide(ROOT / "defaults/agent-skill", ROOT / "configs/agent-skill")
    except OSError as error:
        logging.warning("Could not install the game configuration agent guide: %s", error)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare_game_configs() -> list[str]:
    """Merge packaged defaults into active game definitions where possible."""
    if not portable_release():
        return []
    defaults = ROOT / "defaults" / "games"
    if not defaults.is_dir():
        raise FileNotFoundError(f"Packaged game definitions missing: {defaults}")
    active = ROOT / "configs" / "games"
    active.mkdir(parents=True, exist_ok=True)
    baseline = ROOT / "data" / "default-games"
    baseline.mkdir(parents=True, exist_ok=True)
    revisions = ROOT / "configs" / "default-updates"
    report = revisions / "merge-conflicts.txt"
    record = ROOT / "data" / "default-game-hashes.json"
    try:
        previous = json.loads(record.read_text(encoding="utf-8"))
        if not isinstance(previous, dict):
            previous = {}
    except (OSError, ValueError):
        previous = {}
    current = {}
    notices = []
    for source in sorted(defaults.glob("*.yaml")):
        target = active / source.name
        digest = _sha256(source)
        current[source.name] = digest
        old_default = baseline / source.name
        if (
            not target.exists()
            or _sha256(target) == digest
            or previous.get(source.name) == _sha256(target)
        ):
            shutil.copy2(source, target)
        elif previous.get(source.name) != digest:
            conflicts = []
            merged = None
            if old_default.is_file() and previous.get(source.name) == _sha256(old_default):
                try:
                    base = yaml.safe_load(old_default.read_text(encoding="utf-8"))
                    local = yaml.safe_load(target.read_text(encoding="utf-8"))
                    incoming = yaml.safe_load(source.read_text(encoding="utf-8"))
                    if all(isinstance(item, dict) for item in (base, local, incoming)):
                        merged = merge(base, local, incoming, conflicts=conflicts)
                        if merged.get("name") != local.get("name"):
                            raise ValueError("canonical name changed")
                        if merged != local:
                            merged = apply_valid_changes(
                                local, merged,
                                lambda candidate: validate_candidate(active, source.name, candidate),
                                conflicts,
                            )
                            if merged != local:
                                GameFile(target).save(merged, active)
                    else:
                        raise ValueError("configuration is not a mapping")
                except (OSError, ValueError, TypeError, yaml.YAMLError) as error:
                    merged = None
                    conflicts = [f"merge failed: {error}"]
            else:
                conflicts = ["previous default unavailable; edited configuration preserved"]
            if conflicts:
                revisions.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, revisions / source.name)
                notices.extend(f"{source.name}: {path}" for path in conflicts)
        shutil.copy2(source, old_default)
    if notices:
        revisions.mkdir(parents=True, exist_ok=True)
        report.write_text(
            "Skipped game configuration conflicts:\n" + "\n".join(notices) + "\n",
            encoding="utf-8",
        )
    record.parent.mkdir(parents=True, exist_ok=True)
    temporary = record.with_suffix(".tmp")
    temporary.write_text(json.dumps(current, indent=2) + "\n", encoding="utf-8")
    temporary.replace(record)
    return notices


def prepare_tip_configs() -> None:
    """Seed editable tips, updating files unchanged since the prior release."""
    if not portable_release():
        return
    defaults = ROOT / "defaults" / "tips"
    if not defaults.is_dir():
        raise FileNotFoundError(f"Packaged tips missing: {defaults}")
    active = ROOT / "configs" / "tips"
    active.mkdir(parents=True, exist_ok=True)
    record = ROOT / "data" / "default-tip-hashes.json"
    try:
        previous = json.loads(record.read_text(encoding="utf-8"))
        if not isinstance(previous, dict):
            previous = {}
    except (OSError, ValueError):
        previous = {}
    current = {}
    for source in sorted(defaults.rglob("*.yaml")):
        relative = source.relative_to(defaults)
        key = relative.as_posix()
        target = active / relative
        digest = _sha256(source)
        current[key] = digest
        if not target.exists() or previous.get(key) == _sha256(target):
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
        elif previous.get(key) != digest:
            revision = ROOT / "configs" / "default-updates" / "tips" / relative
            revision.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, revision)
    record.parent.mkdir(parents=True, exist_ok=True)
    temporary = record.with_suffix(".tmp")
    temporary.write_text(json.dumps(current, indent=2) + "\n", encoding="utf-8")
    temporary.replace(record)
