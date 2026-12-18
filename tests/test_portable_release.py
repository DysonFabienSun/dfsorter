import hashlib
import io
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from dfsorter import app_paths, release_update
from dfsorter.config_merge import merge
from dfsorter.startup_error import LiveBuildError


@pytest.fixture
def live_build(tmp_path, monkeypatch):
    checkout = tmp_path / "checkout"
    checkout.mkdir()
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    metadata = {
        "root": str(checkout),
        "tag": "v0.2.2",
        "commit": "abcdef1",
        "built": "2026-12-11T12:00:00Z",
    }
    (bundle / "live-build.json").write_text(json.dumps(metadata), encoding="utf-8")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(bundle / "DFSorter.exe"))
    monkeypatch.setattr(app_paths, "ROOT", app_paths.root())
    monkeypatch.setattr(app_paths, "RESOURCE_ROOT", app_paths._resource_root())
    return checkout, bundle


@pytest.mark.parametrize(
    ("content", "reason"),
    [
        (b"{", "The file is not valid JSON."),
        (b"\xff", "The file is not valid JSON."),
        (b"[]", "The file does not contain a JSON object."),
        (b"{}", 'The "root" entry is missing or empty.'),
        (b'{"root": ""}', 'The "root" entry is missing or empty.'),
        (b'{"root": 1}', 'The "root" entry is missing or empty.'),
    ],
)
def test_live_build_rejects_invalid_marker(live_build, content, reason):
    checkout, bundle = live_build
    marker = bundle / "live-build.json"
    marker.write_bytes(content)

    with pytest.raises(LiveBuildError) as error:
        app_paths.live_build()

    assert str(error.value) == (
        f"The live build marker is invalid.\n\n{marker}\n{reason}\n\n"
        "Rebuild the live build with packaging/build-live.ps1."
    )
    assert not list(checkout.iterdir())
    assert list(bundle.iterdir()) == [marker]


def test_live_build_rejects_missing_checkout(live_build):
    checkout, bundle = live_build
    checkout.rmdir()

    with pytest.raises(LiveBuildError) as error:
        app_paths.live_build()

    assert str(error.value) == (
        "The DFSorter checkout for this live build was not found.\n\n"
        f"{checkout}\n\n"
        "The library, settings and game fields are stored there. "
        "Restore the folder or rebuild the live build with packaging/build-live.ps1."
    )
    assert not checkout.exists()
    assert list(bundle.iterdir()) == [bundle / "live-build.json"]


def test_live_build_returns_valid_marker(live_build):
    _, bundle = live_build
    assert app_paths.live_build() == json.loads(
        (bundle / "live-build.json").read_text(encoding="utf-8")
    )


def test_frozen_entry_reports_invalid_marker_and_exits(tmp_path):
    marker = tmp_path / "live-build.json"
    marker.write_bytes(b"{")
    entry = Path(__file__).resolve().parents[1] / "packaging/app_entry.py"

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            """
import runpy
import sys

from dfsorter import startup_error

startup_error.show_startup_error = print
sys.frozen = True
sys.executable = sys.argv[1]
runpy.run_path(sys.argv[2], run_name="__main__")
""",
            str(tmp_path / "DFSorter.exe"),
            str(entry),
        ],
        capture_output=True,
        text=True,
        timeout=15,
    )

    assert result.returncode == 1, result.stderr
    assert result.stdout == (
        f"The live build marker is invalid.\n\n{marker}\n"
        "The file is not valid JSON.\n\n"
        "Rebuild the live build with packaging/build-live.ps1.\n"
    )
    assert list(tmp_path.iterdir()) == [marker]


def test_live_build_uses_checkout_without_portable_setup(live_build, monkeypatch):
    checkout, bundle = live_build
    games = checkout / "configs" / "games"
    games.mkdir(parents=True)
    game = games / "local.yaml"
    game.write_bytes(b"name: Personal game\n")
    for folder in (checkout, bundle):
        (folder / "bin").mkdir()
        (folder / "bin" / "ffmpeg.exe").touch()
    monkeypatch.setattr(app_paths.shutil, "which", lambda name: "from-path")

    assert app_paths.root() == checkout
    assert not app_paths.portable_release()
    assert app_paths.prepare_game_configs() == []
    assert list(games.iterdir()) == [game]
    assert game.read_bytes() == b"name: Personal game\n"
    app_paths.prepare_tip_configs()
    app_paths.prepare_agent_guide()
    assert set((checkout / "configs").iterdir()) == {games}
    assert app_paths.agent_guide_path() == bundle / "resources/agent-skill" / app_paths.AGENT_GUIDE
    assert app_paths.tool("ffmpeg") == "from-path"
    assert release_update.installed_release(app_paths.root()) is None


def test_source_identity(monkeypatch):
    monkeypatch.delattr(sys, "frozen", raising=False)
    assert app_paths.app_identity() == (
        "DFSorter.Dev",
        app_paths.ROOT / "resources/mascot/dfsorter-dev.ico",
        "DFSorter dev source",
    )
    assert app_paths.resource_path("resources/icons") == app_paths.ROOT / "resources/icons"


def test_live_build_identity(live_build):
    _, bundle = live_build
    assert app_paths.app_identity() == (
        "DFSorter.Desktop",
        bundle / "resources/mascot/dfsorter.ico",
        "DFSorter",
    )


def test_live_build_resource_and_data_paths(live_build):
    checkout, bundle = live_build
    assert app_paths.ROOT == checkout
    assert app_paths.RESOURCE_ROOT == bundle
    assert app_paths.resource_path("resources/icons") == bundle / "resources/icons"
    assert app_paths.resource_path("runtime/mpv") == bundle / "runtime/mpv"


def test_portable_release_identity(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "DFSorter.exe"))
    monkeypatch.setattr(app_paths, "ROOT", app_paths.root())
    monkeypatch.setattr(app_paths, "RESOURCE_ROOT", app_paths._resource_root())
    assert app_paths.app_identity() == (
        "DFSorter.Desktop",
        tmp_path / "resources/mascot/dfsorter.ico",
        "DFSorter",
    )
    assert app_paths.resource_path("resources/icons") == tmp_path / "resources/icons"


def test_latest_release_selects_asset_matching_tag(monkeypatch):
    release = {
        "tag_name": "v0.2.2",
        "assets": [
            {"name": "DFSorter-Windows-x64.zip", "digest": "sha256:" + "0" * 64},
            {
                "name": "DFSorter-v0.2.2-Windows-x64.zip",
                "browser_download_url": "https://example.com/versioned.zip",
                "digest": "sha256:" + "a" * 64,
                "size": 12345,
            },
        ],
    }
    monkeypatch.setattr(
        release_update.urllib.request,
        "urlopen",
        lambda *args, **kwargs: io.BytesIO(json.dumps(release).encode()),
    )

    assert release_update.latest_release() == {
        "version": "0.2.2",
        "url": "https://example.com/versioned.zip",
        "sha256": "a" * 64,
        "size": 12345,
    }


def test_latest_release_rejects_unrecognized_version(monkeypatch):
    release = {"tag_name": "v0.2.2-beta.1", "assets": []}
    monkeypatch.setattr(
        release_update.urllib.request,
        "urlopen",
        lambda *args, **kwargs: io.BytesIO(json.dumps(release).encode()),
    )

    with pytest.raises(ValueError, match="Invalid release version"):
        release_update.latest_release()


@pytest.mark.parametrize("known_size", [True, False])
def test_download_reports_bytes_and_verifies_before_publication(tmp_path, monkeypatch, known_size):
    content = b"release" * 200_000
    response = io.BytesIO(content)
    response.headers = {"Content-Length": str(len(content))} if known_size else {}
    monkeypatch.setattr(release_update.urllib.request, "urlopen", lambda *args, **kwargs: response)
    destination = tmp_path / "release.zip"
    updates = []
    release = {"url": "https://example.com/update.zip", "sha256": hashlib.sha256(content).hexdigest()}
    release_update.download_release(release, destination, progress=lambda *args: updates.append(args))
    assert destination.read_bytes() == content
    assert updates[-1] == (len(content), len(content) if known_size else 0)
    assert any(0 < received < len(content) for received, total in updates)
    assert not destination.with_suffix(".partial").exists()


def test_download_cancellation_cleans_partial_file(tmp_path, monkeypatch):
    monkeypatch.setattr(
        release_update.urllib.request, "urlopen", lambda *args, **kwargs: io.BytesIO(b"release")
    )
    destination = tmp_path / "release.zip"
    with pytest.raises(InterruptedError):
        release_update.download_release(
            {"url": "https://example.com/update.zip"}, destination, cancelled=lambda: True
        )
    assert not destination.exists()
    assert not destination.with_suffix(".partial").exists()


def test_download_hash_mismatch_preserves_existing_archive(tmp_path, monkeypatch):
    monkeypatch.setattr(
        release_update.urllib.request, "urlopen", lambda *args, **kwargs: io.BytesIO(b"invalid")
    )
    destination = tmp_path / "release.zip"
    destination.write_bytes(b"existing")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        release_update.download_release(
            {"url": "https://example.com/update.zip", "sha256": "0" * 64}, destination
        )
    assert destination.read_bytes() == b"existing"
    assert not destination.with_suffix(".partial").exists()


@pytest.mark.parametrize("source, prefix", [("gh-proxy", "https://gh-proxy.org/"), ("github", "")])
def test_update_download_uses_selected_source(tmp_path, monkeypatch, source, prefix):
    content = b"release"
    requests = []
    def open_request(request, **kwargs):
        requests.append(request.full_url)
        return io.BytesIO(content)
    monkeypatch.setattr(release_update.urllib.request, "urlopen", open_request)
    release = {
        "url": "https://github.com/owner/repo/releases/download/v1.0.0/file.zip",
        "sha256": hashlib.sha256(content).hexdigest(),
    }
    release_update.download_release(release, tmp_path / "release.zip", source=source)
    assert requests == [prefix + release["url"]]
    assert release_update.download_source(None) == "gh-proxy"


def test_local_release_verification_keeps_zip_and_rejects_bad_digest(tmp_path):
    archive = tmp_path / "release.zip"
    content = b"release"
    archive.write_bytes(content)
    release = {"sha256": hashlib.sha256(content).hexdigest()}
    updates = []
    release_update.verify_release(release, archive, progress=lambda *args: updates.append(args))
    assert updates[-1] == (len(content), len(content))
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        release_update.verify_release({"sha256": "0" * 64}, archive)
    with pytest.raises(InterruptedError):
        release_update.verify_release(release, archive, cancelled=lambda: True)
    assert archive.read_bytes() == content


def test_packaged_game_defaults_preserve_local_edits(tmp_path, monkeypatch):
    monkeypatch.setattr(app_paths, "ROOT", tmp_path)
    monkeypatch.setattr(app_paths.sys, "frozen", True, raising=False)
    defaults = tmp_path / "defaults/games"
    defaults.mkdir(parents=True)
    (defaults / "Game.yaml").write_text("version: 1", encoding="utf-8")
    assert app_paths.prepare_game_configs() == []
    active = tmp_path / "configs/games/Game.yaml"
    assert active.read_text(encoding="utf-8") == "version: 1"
    active.write_text("local edit", encoding="utf-8")
    (defaults / "Game.yaml").write_text("version: 2", encoding="utf-8")
    notices = app_paths.prepare_game_configs()
    assert notices == ["Game.yaml: merge failed: configuration is not a mapping"]
    assert active.read_text(encoding="utf-8") == "local edit"
    assert (tmp_path / "configs/default-updates/Game.yaml").read_text(
        encoding="utf-8"
    ) == "version: 2"


def test_legacy_game_default_preserves_local_edits_without_baseline(tmp_path, monkeypatch):
    monkeypatch.setattr(app_paths, "ROOT", tmp_path)
    monkeypatch.setattr(app_paths.sys, "frozen", True, raising=False)
    defaults = tmp_path / "defaults/games"
    defaults.mkdir(parents=True)
    old = (
        "name: Example\ncode: EXM\nfields: {kill: {}}\n"
        "display_order: [kill, mainline]\n"
    )
    (defaults / "Example.yaml").write_text(old, encoding="utf-8")
    app_paths.prepare_game_configs()
    active = tmp_path / "configs/games/Example.yaml"
    active.write_text(old + "# local\n", encoding="utf-8")
    (tmp_path / "data/default-games/Example.yaml").unlink()
    (defaults / "Example.yaml").write_text(old.replace("EXM", "NEW"), encoding="utf-8")
    assert app_paths.prepare_game_configs() == [
        "Example.yaml: previous default unavailable; edited configuration preserved"
    ]
    assert active.read_text(encoding="utf-8") == old + "# local\n"


def test_packaged_game_defaults_merge_distinct_changes(tmp_path, monkeypatch):
    monkeypatch.setattr(app_paths, "ROOT", tmp_path)
    monkeypatch.setattr(app_paths.sys, "frozen", True, raising=False)
    defaults = tmp_path / "defaults/games"
    defaults.mkdir(parents=True)
    original = (
        "name: Example\ncode: EXM\nfields:\n  kill: {}\n  weapon:\n"
        "    type: enum\n    values: [Pistol]\n    aliases: {sidearm: Pistol}\n"
        "display_order: [kill, weapon, mainline]\n"
    )
    (defaults / "Example.yaml").write_text(original, encoding="utf-8")
    assert app_paths.prepare_game_configs() == []
    active = tmp_path / "configs/games/Example.yaml"
    active.write_text(original.replace("[Pistol]", "[Pistol, Rifle]"), encoding="utf-8")
    (defaults / "Example.yaml").write_text(
        original.replace("[Pistol]", "[Pistol, SMG]")
        .replace("{sidearm: Pistol}", "{sidearm: Pistol, automatic: SMG}"),
        encoding="utf-8",
    )
    assert app_paths.prepare_game_configs() == []
    merged = app_paths.yaml.safe_load(active.read_text(encoding="utf-8"))
    assert merged["fields"]["weapon"]["values"] == ["Pistol", "Rifle", "SMG"]
    assert merged["fields"]["weapon"]["aliases"]["automatic"] == "SMG"


def test_packaged_game_defaults_skip_conflicting_setting(tmp_path, monkeypatch):
    monkeypatch.setattr(app_paths, "ROOT", tmp_path)
    monkeypatch.setattr(app_paths.sys, "frozen", True, raising=False)
    defaults = tmp_path / "defaults/games"
    defaults.mkdir(parents=True)
    original = (
        "name: Example\ncode: EXM\ncommand_example: original\nfields:\n  kill: {}\n"
        "  weapon:\n    type: enum\n    values: [Pistol]\n"
        "display_order: [kill, weapon, mainline]\n"
    )
    (defaults / "Example.yaml").write_text(original, encoding="utf-8")
    app_paths.prepare_game_configs()
    active = tmp_path / "configs/games/Example.yaml"
    active.write_text(original.replace("original", "local"), encoding="utf-8")
    (defaults / "Example.yaml").write_text(
        original.replace("original", "incoming").replace("[Pistol]", "[Pistol, Rifle]"),
        encoding="utf-8",
    )
    assert app_paths.prepare_game_configs() == ["Example.yaml: command_example"]
    merged = app_paths.yaml.safe_load(active.read_text(encoding="utf-8"))
    assert merged["command_example"] == "local"
    assert merged["fields"]["weapon"]["values"] == ["Pistol", "Rifle"]
    assert "Example.yaml: command_example" in (
        tmp_path / "configs/default-updates/merge-conflicts.txt"
    ).read_text(encoding="utf-8")


def test_packaged_game_defaults_keep_local_alias_and_yaml_comment(tmp_path, monkeypatch):
    monkeypatch.setattr(app_paths, "ROOT", tmp_path)
    monkeypatch.setattr(app_paths.sys, "frozen", True, raising=False)
    defaults = tmp_path / "defaults/games"
    defaults.mkdir(parents=True)
    original = (
        "name: Example\ncode: EXM\nfields:\n  kill: {}\n"
        "  weapon:\n    type: enum\n    values: [Pistol, Rifle, SMG]\n"
        "    aliases: {short: Pistol}\n"
        "display_order: [kill, weapon, mainline]\n"
    )
    (defaults / "Example.yaml").write_text(original, encoding="utf-8")
    app_paths.prepare_game_configs()
    active = tmp_path / "configs/games/Example.yaml"
    active.write_text("# Personal note\n" + original.replace("short: Pistol", "short: Rifle"), encoding="utf-8")
    (defaults / "Example.yaml").write_text(
        original.replace("short: Pistol", "short: SMG")
        .replace("[Pistol, Rifle, SMG]", "[Pistol, Rifle, SMG, Sniper]"),
        encoding="utf-8",
    )
    assert app_paths.prepare_game_configs() == ["Example.yaml: fields.weapon.aliases.short"]
    text = active.read_text(encoding="utf-8")
    assert text.startswith("# Personal note\n")
    assert "short: Rifle" in text
    assert "Sniper" in text
    assert app_paths.prepare_game_configs() == []


def test_game_default_merge_keeps_local_on_competing_list_reorders():
    conflicts = []
    assert merge(
        {"display_order": ["kill", "map", "weapon", "mainline"]},
        {"display_order": ["weapon", "kill", "map", "mainline"]},
        {"display_order": ["map", "kill", "weapon", "mainline"]},
        conflicts=conflicts,
    ) == {"display_order": ["weapon", "kill", "map", "mainline"]}
    assert conflicts == ["display_order"]


def test_packaged_game_defaults_skip_invalid_item_but_apply_other_changes(tmp_path, monkeypatch):
    monkeypatch.setattr(app_paths, "ROOT", tmp_path)
    monkeypatch.setattr(app_paths.sys, "frozen", True, raising=False)
    defaults = tmp_path / "defaults/games"
    defaults.mkdir(parents=True)
    original = (
        "name: Example\ncode: EXM\ncommand_example: original\nfields:\n  kill: {}\n"
        "  weapon:\n    type: enum\n    values: [Pistol]\n"
        "display_order: [kill, weapon, mainline]\n"
    )
    (defaults / "Example.yaml").write_text(original, encoding="utf-8")
    app_paths.prepare_game_configs()
    active = tmp_path / "configs/games/Example.yaml"
    active.write_text(
        original.replace("values: [Pistol]", "values: [Pistol, Rifle]"), encoding="utf-8"
    )
    (defaults / "Example.yaml").write_text(
        original.replace("command_example: original", "command_example: new")
        .replace("values: [Pistol]", "values: [Pistol, SMG]\n    aliases: {rifle: SMG}"),
        encoding="utf-8",
    )
    notices = app_paths.prepare_game_configs()
    merged = app_paths.yaml.safe_load(active.read_text(encoding="utf-8"))
    assert merged["command_example"] == "new"
    assert merged["fields"]["weapon"]["values"] == ["Pistol", "Rifle", "SMG"]
    assert "aliases" not in merged["fields"]["weapon"]
    assert notices == ["Example.yaml: fields.weapon.aliases"]


def test_packaged_tip_defaults_preserve_local_edits(tmp_path, monkeypatch):
    monkeypatch.setattr(app_paths, "ROOT", tmp_path)
    monkeypatch.setattr(app_paths.sys, "frozen", True, raising=False)
    defaults = tmp_path / "defaults/tips"
    defaults.mkdir(parents=True)
    (defaults / "default.yaml").write_text("tips: [First]", encoding="utf-8")
    (defaults / "zh_CN").mkdir()
    (defaults / "zh_CN/default.yaml").write_text("tips: [中文提示]", encoding="utf-8")
    app_paths.prepare_tip_configs()
    active = tmp_path / "configs/tips/default.yaml"
    localized = tmp_path / "configs/tips/zh_CN/default.yaml"
    assert active.read_text(encoding="utf-8") == "tips: [First]"
    assert localized.read_text(encoding="utf-8") == "tips: [中文提示]"
    active.write_text("tips: [Local]", encoding="utf-8")
    (defaults / "default.yaml").write_text("tips: [Second]", encoding="utf-8")
    (defaults / "zh_CN/default.yaml").write_text("tips: [新提示]", encoding="utf-8")
    app_paths.prepare_tip_configs()
    assert active.read_text(encoding="utf-8") == "tips: [Local]"
    assert (tmp_path / "configs/default-updates/tips/default.yaml").read_text(
        encoding="utf-8"
    ) == "tips: [Second]"
    assert localized.read_text(encoding="utf-8") == "tips: [新提示]"


def release_archive(tmp_path, version):
    package = tmp_path / "package/DFSorter"
    package.mkdir(parents=True)
    files = {}
    for name in release_update.MANAGED - {"release.json"}:
        target = package / name
        if "." not in name and name != "LICENSE":
            target = target / "content.txt"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(f"{version}: {name}", encoding="utf-8")
        files[target.relative_to(package).as_posix()] = hashlib.sha256(
            target.read_bytes()
        ).hexdigest()
    (package / "release.json").write_text(
        json.dumps(
            {
                "version": version,
                "repo": release_update.REPO,
                "managed": sorted(release_update.MANAGED),
                "files": files,
            }
        ),
        encoding="utf-8",
    )
    archive = tmp_path / "release.zip"
    with zipfile.ZipFile(archive, "w") as output:
        for path in package.rglob("*"):
            if path.is_file():
                output.write(path, path.relative_to(package.parent).as_posix())
    return archive, package


def installed_copy(tmp_path, package):
    root = tmp_path / "installed"
    root.mkdir()
    for name in release_update.MANAGED:
        source = package / name
        target = root / name
        if source.is_dir():
            import shutil

            shutil.copytree(source, target)
        else:
            target.write_bytes(source.read_bytes())
    (root / "release.json").write_text(
        json.dumps({"version": "1.0.0", "managed": sorted(release_update.MANAGED)}),
        encoding="utf-8",
    )
    (root / "data").mkdir()
    (root / "data/dfsorter.db").write_text("catalogue", encoding="utf-8")
    (root / "configs/games").mkdir(parents=True)
    (root / "configs/games/Game.yaml").write_text("local edit", encoding="utf-8")
    return root


def test_update_preserves_state_and_keeps_backup(tmp_path, monkeypatch):
    archive, package = release_archive(tmp_path, "2.0.0")
    root = installed_copy(tmp_path, package)
    launched = []
    monkeypatch.setattr(
        release_update.subprocess, "Popen", lambda *args, **kwargs: launched.append(args)
    )
    backup = release_update.apply_update(root, archive, "2.0.0")
    assert release_update.installed_release(root)["version"] == "2.0.0"
    assert (root / "data/dfsorter.db").read_text(encoding="utf-8") == "catalogue"
    assert (root / "configs/games/Game.yaml").read_text(encoding="utf-8") == "local edit"
    assert (backup / "data/dfsorter.db").is_file()
    assert (backup / "application/DFSorter.exe").is_file()
    assert launched


@pytest.fixture
def uninstall_registry(monkeypatch):
    registry = MagicMock()
    registry.HKEY_CURRENT_USER = 1
    registry.KEY_READ = 0x20019
    registry.KEY_SET_VALUE = 0x0002
    registry.REG_SZ = 1
    registry.QueryValueEx.return_value = ("", registry.REG_SZ)
    monkeypatch.setattr(release_update, "winreg", registry)
    return registry


@pytest.mark.skipif(os.name != "nt", reason="Windows path comparison")
@pytest.mark.parametrize("location", ["matching", "different", "missing"])
def test_installed_version_updates_only_matching_uninstall_key(
    tmp_path, uninstall_registry, location,
):
    registry = uninstall_registry
    root = tmp_path.resolve()
    if location == "missing":
        registry.OpenKey.side_effect = FileNotFoundError
    else:
        installed = str(root).upper() + "\\" if location == "matching" else str(root / "other")
        registry.QueryValueEx.return_value = (installed, registry.REG_SZ)
    release_update._refresh_installed_version(root, "2.0.0")
    registry.OpenKey.assert_called_once_with(
        registry.HKEY_CURRENT_USER,
        r"Software\Microsoft\Windows\CurrentVersion\Uninstall\{2C5D1F79-FFAA-44F3-99DE-69F8405CAC58}_is1",
        0, registry.KEY_READ | registry.KEY_SET_VALUE,
    )
    if location == "matching":
        registry.SetValueEx.assert_called_once_with(
            registry.OpenKey.return_value, "DisplayVersion", 0, registry.REG_SZ, "2.0.0",
        )
    else:
        registry.SetValueEx.assert_not_called()


def test_installed_version_registry_error_keeps_update_successful(
    tmp_path, monkeypatch, caplog, uninstall_registry,
):
    archive, package = release_archive(tmp_path, "2.0.0")
    root = installed_copy(tmp_path, package).resolve()
    registry = uninstall_registry
    registry.QueryValueEx.return_value = (str(root), registry.REG_SZ)
    registry.SetValueEx.side_effect = PermissionError("registry access denied")

    def relaunch(command, *, cwd):
        registry.SetValueEx.assert_called_once()
        assert release_update.installed_release(root)["version"] == "2.0.0"
        assert command == [str(root / "DFSorter.exe")]
        assert cwd == root

    monkeypatch.setattr(release_update.subprocess, "Popen", relaunch)
    backup = release_update.apply_update(root, archive, "2.0.0")
    assert backup.is_dir()
    assert "registry access denied" in caplog.text


def test_failed_replacement_restores_old_application(tmp_path, monkeypatch):
    archive, package = release_archive(tmp_path, "2.0.0")
    root = installed_copy(tmp_path, package)
    replace = os.replace

    def fail_new_executable(source, destination):
        if "staged-2.0.0" in str(source) and str(source).endswith("DFSorter.exe"):
            raise OSError("file locked")
        return replace(source, destination)

    monkeypatch.setattr(release_update.os, "replace", fail_new_executable)
    with pytest.raises(OSError, match="file locked"):
        release_update.apply_update(root, archive, "2.0.0")
    assert release_update.installed_release(root)["version"] == "1.0.0"
    assert (root / "DFSorter.exe").is_file()


def test_tampered_archive_is_rejected_before_replacing_files(tmp_path):
    archive, package = release_archive(tmp_path, "2.0.0")
    root = installed_copy(tmp_path, package)
    with pytest.raises(ValueError, match="changed after verification"):
        release_update.apply_update(root, archive, "2.0.0", expected_sha256="0" * 64)
    assert release_update.installed_release(root)["version"] == "1.0.0"


@pytest.mark.skipif(os.name != "nt", reason="Windows process handle check")
def test_update_helper_waits_for_app_process():
    process = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(0.2)"])
    try:
        release_update._wait_for_exit(process.pid)
        assert process.wait(timeout=2) == 0
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
