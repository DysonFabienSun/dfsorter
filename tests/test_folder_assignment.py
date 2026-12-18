import sqlite3

import pytest

from dfsorter.catalogue import Catalogue, folder_overlaps
from dfsorter.media import discover_paths
from dfsorter.scanning import ScanCoordinator


@pytest.mark.parametrize("mode", ["automatic", "single_game", "unclassified"])
def test_nvidia_exact_root_conversion_keeps_paused_folder_and_games(catalogue, tmp_path, mode):
    root = tmp_path / "captures"
    root.mkdir()
    game = "VALORANT" if mode == "single_game" else None
    folder_id = catalogue.add_folder(root, game, assignment_mode=mode)
    catalogue.enable_folder(folder_id, False)
    source = root / "clip.mp4"
    source.touch()
    catalogue.ingest(folder_id, [{"path": str(source), "game": "VALORANT"}])
    clips = catalogue.clips()
    assert catalogue.convert_source_root("nvidia", root / ".") == folder_id
    folder, = catalogue.folders()
    assert folder["folder_id"] == folder_id
    assert folder["enabled"] == 0
    assert (folder["kind"], folder["assignment_mode"], folder["forced_game"]) == (
        "nvidia", "automatic", None,
    )
    assert catalogue.clips() == clips
    assert catalogue.convert_source_root("nvidia", root) is None


@pytest.mark.parametrize("registered", ["parent", "child"])
def test_nvidia_overlapping_manual_folder_is_untouched(catalogue, tmp_path, registered):
    root = tmp_path / "NVIDIA"
    child = root / "game"
    child.mkdir(parents=True)
    catalogue.add_folder(tmp_path if registered == "parent" else child)
    assert catalogue.convert_source_root("nvidia", root) is None
    assert catalogue.folders()[0]["kind"] == "manual"
    assert folder_overlaps(root, catalogue.folders())


def test_nvidia_kind_fixes_assignment(catalogue, registry, tmp_path):
    folder = catalogue.add_folder(tmp_path, kind="nvidia")
    assert catalogue.folders()[0]["assignment_mode"] == "automatic"
    with pytest.raises(ValueError, match="NVIDIA folders"):
        catalogue.set_folder_assignment(folder, "single_game", "VALORANT", games=registry.games)


def test_nvidia_whitespace_folder_fills_unclassified_game(catalogue, registry, tmp_path):
    root = tmp_path / "NVIDIA"
    folder = root / "Call of Duty  Modern Warfare 4" / "nested"
    folder.mkdir(parents=True)
    video = folder / "Call of Duty  Modern Warfare 4.DVR.mp4"
    video.touch()
    folder_id = catalogue.add_folder(root)
    catalogue.ingest(folder_id, [{"path": str(video), "game": None}])
    original = catalogue.clips()[0]

    found = discover_paths(root, registry)
    assert found == [{"path": str(video), "game": "Call of Duty Modern Warfare 4"}]
    catalogue.ingest(folder_id, found)
    clip = catalogue.clips()[0]
    assert clip["clip_id"] == original["clip_id"]
    assert clip["source_path"] == original["source_path"]
    assert clip["game"] == "Call of Duty Modern Warfare 4"
    assert video.exists()


def test_modes_and_existing_assignments(catalogue, registry, tmp_path):
    root = tmp_path / "VAL"
    nested = root / "wonderfulVideos123" / "uuid"
    nested.mkdir(parents=True)
    (nested / "clip.mp4").touch()
    folder_id = catalogue.add_folder(root, assignment_mode="unclassified")
    found = discover_paths(root, registry, assignment_mode="unclassified")
    assert found[0]["game"] is None
    catalogue.ingest(folder_id, found)
    assert discover_paths(root, registry)[0]["game"] == "VALORANT"
    catalogue.set_folder_assignment(folder_id, "single_game", "Battlefield 6", games=registry.games)
    catalogue.ingest(folder_id, discover_paths(root, registry, "Battlefield 6"))
    assert catalogue.clips()[0]["game"] == "Battlefield 6"
    catalogue.set_folder_assignment(folder_id, "automatic", games=registry.games)
    catalogue.ingest(folder_id, discover_paths(root, registry))
    assert catalogue.clips()[0]["game"] == "Battlefield 6"
    catalogue.set_folder_assignment(folder_id, "unclassified", games=registry.games)
    catalogue.ingest(folder_id, found)
    assert catalogue.clips()[0]["game"] == "Battlefield 6"
    assert Catalogue(catalogue.path).folders()[0]["assignment_mode"] == "unclassified"
    for mode, game in [("bad", None), ("single_game", None), ("single_game", "Missing")]:
        with pytest.raises(ValueError):
            catalogue.set_folder_assignment(folder_id, mode, game, games=registry.games)
    assert catalogue.folders()[0]["assignment_mode"] == "unclassified"


def test_version_nine_folder_migration(tmp_path):
    path = tmp_path / "legacy.db"
    with sqlite3.connect(path) as database:
        database.execute("CREATE TABLE folders (folder_id TEXT PRIMARY KEY, path TEXT UNIQUE NOT NULL, enabled INTEGER NOT NULL DEFAULT 1, forced_game TEXT)")
        database.executemany("INSERT INTO folders VALUES (?,?,?,?)", [
            ("auto", str(tmp_path / "auto"), 1, None),
            ("single", str(tmp_path / "single"), 0, "VALORANT"),
        ])
        database.execute("PRAGMA user_version=9")
    catalogue = Catalogue(path)
    folders = {folder["folder_id"]: folder for folder in catalogue.folders()}
    assert folders["auto"]["assignment_mode"] == "automatic"
    assert folders["single"]["assignment_mode"] == "single_game"
    assert folders["single"]["enabled"] == 0
    assert Catalogue(path).folders() == catalogue.folders()


def test_relink_retains_assignment(catalogue, registry, tmp_path):
    root = tmp_path / "original"
    root.mkdir()
    folder_id = catalogue.add_folder(root, "VALORANT")
    destination = tmp_path / "moved"
    root.rename(destination)
    catalogue.migrate(folder_id, destination)
    folder = catalogue.folders()[0]
    assert folder["assignment_mode"] == "single_game"
    assert folder["forced_game"] == "VALORANT"
    assert folder["path"] == str(destination.resolve())


def test_missing_game_skips_cleanup_and_rule_changes_reuse_cache(catalogue, registry, tmp_path, monkeypatch):
    root = tmp_path / "captures"
    root.mkdir()
    video = root / "clip.mp4"
    video.touch()
    folder_id = catalogue.add_folder(root)
    monkeypatch.setattr("dfsorter.scanning.tool", lambda name: "ffprobe")
    monkeypatch.setattr("dfsorter.scanning.inspect_media", lambda *args: dict(duration=1, created=None, error=None, hdr=0))
    ScanCoordinator(catalogue, registry).run(catalogue.folders())
    catalogue.set_folder_assignment(folder_id, "single_game", "VALORANT", games=registry.games)
    result = ScanCoordinator(catalogue, registry).run(catalogue.folders())
    assert result[2]["probes"] == 0
    assert catalogue.clips()[0]["game"] == "VALORANT"
    video.unlink()
    registry.games.pop("VALORANT")
    result = ScanCoordinator(catalogue, registry).run(catalogue.folders())
    assert any("configuration unavailable" in error for error in result[1])
    assert len(catalogue.clips()) == 1


@pytest.mark.parametrize("fail", [False, True])
def test_combined_folder_update_transaction(catalogue, clips, registry, tmp_path, fail):
    from pathlib import Path

    folder = catalogue.folders()[0]
    folder_id = folder["folder_id"]
    catalogue.patch(clips[0]["clip_id"], {"mainline": "Preserved"})
    catalogue.create_session([clip["clip_id"] for clip in clips])
    catalogue.enable_folder(folder_id, False)
    project = catalogue.save_project("Preserved")
    catalogue.batch_membership(project, [clips[0]["clip_id"]], True)
    destination = tmp_path / "relinked"
    destination.mkdir()
    original = Path(clips[0]["source_path"])
    target = destination / original.name
    target.write_bytes(original.read_bytes())
    catalogue.cache_media([dict(path=str(original), size=original.stat().st_size,
                               mtime_ns=original.stat().st_mtime_ns, duration=1, hdr=1,
                               created=None, error=None, inspected_at="2026-11-06")])
    before = catalogue.clips(), catalogue.folders(), catalogue.media_cache(), catalogue.state("session")
    if fail:
        with catalogue.connection() as database:
            database.execute("CREATE TRIGGER fail_assignment BEFORE UPDATE OF assignment_mode ON folders "
                             "BEGIN SELECT RAISE(ABORT, 'simulated write failure'); END")
        with pytest.raises(sqlite3.IntegrityError, match="simulated"):
            catalogue.update_folder(folder_id, mode="unclassified", games=registry.games,
                                    destination=destination)
        assert (catalogue.clips(), catalogue.folders(), catalogue.media_cache(), catalogue.state("session")) == before
    else:
        catalogue.update_folder(folder_id, mode="unclassified", games=registry.games,
                                destination=destination)
        saved = catalogue.folders()[0]
        assert saved["path"] == str(destination.resolve())
        assert saved["assignment_mode"] == "unclassified" and not saved["enabled"]
        assert catalogue.clip(clips[0]["clip_id"])["mainline"] == "Preserved"
        assert {clip["clip_id"] for clip in catalogue.clips()} == {clip["clip_id"] for clip in clips}
        assert {clip["game"] for clip in catalogue.clips()} == {"VALORANT"}
        assert catalogue.state("session") == before[3]
        assert catalogue.member_ids(project) == {clips[0]["clip_id"]}
        assert not catalogue.media_cache()
    assert original.exists() and target.exists()


@pytest.mark.parametrize("reason", ["overlap", "collision", "missing"])
def test_combined_folder_validation_preserves_assignment(catalogue, clips, registry, tmp_path, reason):
    folder = catalogue.folders()[0]
    destination = tmp_path / "destination"
    if reason != "missing":
        destination.mkdir()
        other = catalogue.add_folder(destination)
        if reason == "collision":
            catalogue.ingest(other, [{"path": str(destination / "clip-0.mp4"), "game": None}])
            catalogue.remove_folder(other, purge=False)
    before = catalogue.clips(), catalogue.folders()
    with pytest.raises(ValueError):
        catalogue.update_folder(folder["folder_id"], destination=destination,
                                mode="unclassified", games=registry.games)
    assert (catalogue.clips(), catalogue.folders()) == before

def test_version_twelve_recorder_migration(tmp_path):
    path = tmp_path / "catalog.db"
    with sqlite3.connect(path) as database:
        database.executescript("""
            CREATE TABLE folders (
                folder_id TEXT PRIMARY KEY, path TEXT UNIQUE NOT NULL,
                enabled INTEGER NOT NULL DEFAULT 1, forced_game TEXT,
                assignment_mode TEXT NOT NULL DEFAULT 'automatic',
                kind TEXT NOT NULL DEFAULT 'manual' CHECK(kind IN ('manual','nvidia'))
            );
            CREATE TABLE games (
                game_id TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE, code TEXT NOT NULL UNIQUE,
                aliases TEXT NOT NULL DEFAULT '[]', nvidia_cms_id TEXT,
                source TEXT NOT NULL CHECK(source IN ('nvidia','folder')), created_at TEXT NOT NULL
            );
        """)
    old = Catalogue(path)
    root = tmp_path / "nvidia"
    root.mkdir()
    folder_id = old.add_folder(root, kind="nvidia")
    old.learn_game("apex", "Apex Legends", source="nvidia")
    old.ingest(folder_id, [{"path": str(root / "a.mp4"), "game": "Apex Legends"}])
    with old.connection() as database:
        database.execute("INSERT INTO folder_rules VALUES (?, 'Apex Legends', 'Apex Legends')", (folder_id,))
        database.execute("PRAGMA user_version = 12")

    tables = ("folders", "games", "clips", "sources", "folder_rules")
    expected = {table: old.rows(f"SELECT * FROM {table}") for table in tables}
    migrated = Catalogue(path)
    assert migrated.rows("PRAGMA user_version") == [{"user_version": 13}]
    backup, = (tmp_path / "backups").glob("catalogue-*.db")
    with sqlite3.connect(backup) as database:
        assert database.execute("PRAGMA user_version").fetchone() == (12,)
    assert {table: migrated.rows(f"SELECT * FROM {table}") for table in tables} == expected
    assert migrated.rows("PRAGMA foreign_key_check") == []

    medal = tmp_path / "medal"
    medal.mkdir()
    migrated.add_folder(medal, kind="medal")
    migrated.learn_game("portal", "Portal", source="medal")
    assert migrated.games()[1]["source"] == "medal"
    with pytest.raises(ValueError, match="Invalid capture folder kind"):
        migrated.add_folder(medal, kind="bogus")
    with pytest.raises(ValueError, match="Invalid learned game source"):
        migrated.learn_game("invalid", "Invalid", source="bogus")
