import json
import subprocess
import threading
import time
from pathlib import Path

import pytest

from dfsorter.catalogue import Catalogue, normalized
from dfsorter.config import Registry
from dfsorter.media import inspect_media
from dfsorter.nvidia_profiles import profile_index
from dfsorter.scanning import ScanCoordinator


@pytest.mark.parametrize("kind", ["nvidia", "manual"])
def test_scan_learns_unmatched_labels_only_from_nvidia(catalogue, registry, tmp_path, monkeypatch, kind):
    monkeypatch.setattr("dfsorter.scanning.tool", lambda name: None)
    monkeypatch.setattr("dfsorter.nvidia.tracker_index", lambda root: {})
    root = tmp_path / "captures"
    label = "ACE COMBAT 8  WINGS OF THEVE"
    for source in [root / label / "nested" / "x.mp4", root / "Valorant" / "y.mp4",
                   root / "root.mp4"]:
        source.parent.mkdir(parents=True, exist_ok=True)
        source.touch()
    catalogue.add_folder(root, kind=kind)
    _, _, metrics = ScanCoordinator(catalogue, registry).run(catalogue.folders())
    assigned = {Path(clip["source_path"]).name: clip["game"] for clip in catalogue.clips()}
    assert assigned["y.mp4"] == "VALORANT"
    assert assigned["root.mp4"] is None
    if kind == "manual":
        assert assigned["x.mp4"] is None
        assert catalogue.games() == []
        assert not metrics["learned_games"]
    else:
        name = "ACE COMBAT 8 WINGS OF THEVE"
        assert assigned["x.mp4"] == name
        game, = catalogue.games()
        assert (game["name"], game["code"], game["game_id"], game["aliases"]) == (
            name, "AC8", "ace_combat_8_wings_of_theve", [label],
        )
        assert metrics["learned_games"]
        runtime = Registry(registry.directory, learned=catalogue.games())
        assert not ScanCoordinator(catalogue, runtime).run(catalogue.folders())[2]["learned_games"]


def test_scan_learns_nvidia_display_name_and_keeps_folder_alias(catalogue, registry, tmp_path, monkeypatch):
    monkeypatch.setattr("dfsorter.scanning.tool", lambda name: None)
    monkeypatch.setattr("dfsorter.nvidia.tracker_index",
                        lambda root: {"recorder label": ("nvidia_slug", "42")})
    monkeypatch.setattr("dfsorter.nvidia.display_names", lambda: {"42": "Displayed Game"})
    root = tmp_path / "captures"
    directory = root / "Recorder label"
    directory.mkdir(parents=True)
    (directory / "x.mp4").touch()
    catalogue.add_folder(root, kind="nvidia")
    ScanCoordinator(catalogue, registry).run(catalogue.folders())
    game, = catalogue.games()
    assert (game["name"], game["game_id"], game["aliases"], game["nvidia_cms_id"]) == (
        "Displayed Game", "nvidia_slug", ["Recorder label"], "42",
    )
    assert catalogue.clips()[0]["game"] == "Displayed Game"


def test_manual_scan_learns_profiles_and_only_fills_missing_games(catalogue, registry, tmp_path, monkeypatch):
    pubg = "PLAYERUNKNOWN'S BATTLEGROUNDS"
    monkeypatch.setattr("dfsorter.scanning.tool", lambda name: None)
    monkeypatch.setattr("dfsorter.nvidia_profiles.driver_profile_index",
                        lambda: profile_index(["NieR:Automata", pubg, "Palworld"]))
    root = tmp_path / "MEDAL" / "Clips"
    paths = {
        "NieR Automata/new.mp4": "NieR:Automata",
        "NieR Automata/assigned.mp4": "VALORANT",
        "PLAYERUNKNOWNS BATTLEGROUNDS/clip.mp4": pubg,
        "Palworld/blocked.mp4": None,
        "temp/unknown.mp4": None,
    }
    for relative in paths:
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    folder_id = catalogue.add_folder(root)
    catalogue.ingest(folder_id, [{"path": root / "NieR Automata/assigned.mp4", "game": "VALORANT"}])
    catalogue.save_folder_mapping(folder_id, {"Palworld": None}, [], [])
    _, _, metrics = ScanCoordinator(catalogue, registry).run(catalogue.folders())
    assert metrics["learned_games"]
    assert {Path(clip["source_path"]).relative_to(root).as_posix(): clip["game"]
            for clip in catalogue.clips()} == paths
    assert {game["name"]: (game["game_id"], game["source"], game["aliases"])
            for game in catalogue.games()} == {
        "NieR:Automata": ("nier_automata", "nvidia", ["NieR Automata"]),
        pubg: ("playerunknown_s_battlegrounds", "nvidia", ["PLAYERUNKNOWNS BATTLEGROUNDS"]),
    }


def test_manual_scan_saves_profile_folder_alias_for_configured_game(catalogue, tmp_path, monkeypatch):
    configs = tmp_path / "games"
    configs.mkdir()
    (configs / "nier.yaml").write_text(
        'name: "NieR:Automata"\ncode: NA\nfields: {}\ndisplay_order: []\n', encoding="utf-8",
    )
    registry = Registry(configs)
    assert registry.game("NieR Automata") is None
    monkeypatch.setattr("dfsorter.scanning.tool", lambda name: None)
    monkeypatch.setattr("dfsorter.nvidia_profiles.driver_profile_index",
                        lambda: profile_index(["NieR:Automata"]))
    root = tmp_path / "captures"
    directory = root / "NieR Automata"
    directory.mkdir(parents=True)
    (directory / "clip.mp4").touch()
    catalogue.add_folder(root)
    ScanCoordinator(catalogue, registry).run(catalogue.folders())
    assert not catalogue.games()
    assert catalogue.clips()[0]["game"] == "NieR:Automata"
    refreshed = Registry(configs, overlays=catalogue.game_overlays())
    assert refreshed.resolve("NieR Automata") == "NieR:Automata"


def test_nvidia_display_name_beats_profile_before_folder_label_fallback(catalogue, registry, tmp_path, monkeypatch):
    monkeypatch.setattr("dfsorter.scanning.tool", lambda name: None)
    monkeypatch.setattr("dfsorter.nvidia_profiles.driver_profile_index",
                        lambda: profile_index(["NieR:Automata", "Palworld"]))
    monkeypatch.setattr("dfsorter.nvidia.tracker_index",
                        lambda root: {"nier automata": ("tracker_slug", "42")})
    monkeypatch.setattr("dfsorter.nvidia.display_names", lambda: {"42": "Displayed Game"})
    directory = tmp_path / "captures" / "Recorder label"
    for label in ("NieR Automata", "Palworld", "temp"):
        child = directory / label
        child.mkdir(parents=True)
        (child / f"{label}.mp4").touch()
    catalogue.add_folder(directory.parent, kind="nvidia")
    ScanCoordinator(catalogue, registry).run(catalogue.folders())
    games = {game["name"]: game for game in catalogue.games()}
    assert {Path(clip["source_path"]).stem: clip["game"] for clip in catalogue.clips()} == {
        "NieR Automata": "Displayed Game", "Palworld": "Palworld", "temp": "Recorder label",
    }
    assert (games["Displayed Game"]["game_id"], games["Displayed Game"]["nvidia_cms_id"]) == (
        "nier_automata", "42",
    )


def test_cancelled_ingest_rolls_back_learning(catalogue, tmp_path):
    folder_id = catalogue.add_folder(tmp_path)
    checks = iter([False, True])
    found = [{"path": str(tmp_path / "clip.mp4"), "game": "Example", "learned_label": "Example"}]
    with pytest.raises(InterruptedError):
        catalogue.ingest(
            folder_id, found, lambda: next(checks),
            game_candidates={"Example": {"game_id": "example", "name": "Example"}},
        )
    assert catalogue.games() == catalogue.clips() == []


@pytest.mark.parametrize("transfer,expected", [("smpte2084", 1), ("arib-std-b67", 1), ("bt709", 0), (None, 0)])
def test_probe_hdr_transfer(monkeypatch, transfer, expected):
    class Process:
        returncode = 0

        def __init__(self, *args, **kwargs):
            pass

        def communicate(self, timeout=None):
            stream = {"codec_type": "video"}
            if transfer:
                stream["color_transfer"] = transfer
            return json.dumps({"format": {"duration": "1"}, "streams": [stream]}), ""

        def poll(self):
            return 0

    monkeypatch.setattr("dfsorter.media.subprocess.Popen", Process)
    assert inspect_media(Path("clip.mp4"), "ffprobe")["hdr"] == expected


def test_legacy_cache_reprobes_once(catalogue, registry, clips, monkeypatch):
    monkeypatch.setattr("dfsorter.scanning.tool", lambda name: "ffprobe")
    monkeypatch.setattr(
        "dfsorter.scanning.inspect_media",
        lambda *args: dict(duration=1, created=None, error=None, hdr=1),
    )
    folder = catalogue.folders()[0]
    ScanCoordinator(catalogue, registry).run([folder])
    with catalogue.connection() as database:
        database.execute("UPDATE media_cache SET hdr=NULL")
    assert ScanCoordinator(catalogue, registry).run([folder])[2]["probes"] == 3
    assert ScanCoordinator(catalogue, registry).run([folder])[2]["hits"] == 3


def test_cache_lifecycle(catalogue, registry, clips, monkeypatch):
    calls = []

    def probe(path, *args):
        calls.append(path)
        return dict(duration=12, created="2026-09-17", error=None)

    monkeypatch.setattr("dfsorter.scanning.inspect_media", probe)
    monkeypatch.setattr("dfsorter.scanning.tool", lambda name: "ffprobe")
    folder = catalogue.folders()[0]
    catalogue.patch(clips[0]["clip_id"], {"mainline": "Keep this"})
    catalogue.create_session([clip["clip_id"] for clip in reversed(clips)])
    project = catalogue.save_project("Saved")
    catalogue.patch(clips[0]["clip_id"], {}, membership=(project, True))
    session = catalogue.state("session")
    ScanCoordinator(catalogue, registry).run([folder])
    assert len(calls) == 3
    restarted = Catalogue(catalogue.path)
    assert ScanCoordinator(restarted, registry).run([folder])[2]["hits"] == 3
    assert len(calls) == 3
    path = Path(clips[0]["source_path"])
    path.write_bytes(b"changed")
    ScanCoordinator(restarted, registry).run([folder])
    assert len(calls) == 4
    (path.parent / "added.mp4").write_bytes(b"new")
    ScanCoordinator(restarted, registry).run([folder])
    assert len(calls) == 5
    path.unlink()
    ScanCoordinator(restarted, registry).run([folder])
    assert len(calls) == 5
    ScanCoordinator(restarted, registry, force=True).run([folder])
    assert len(calls) == 8
    assert restarted.state("session") == session
    assert restarted.clip(clips[0]["clip_id"])["mainline"] == "Keep this"
    assert restarted.member_ids(project) == {clips[0]["clip_id"]}
    destination = path.parent.parent / "moved"
    destination.mkdir()
    restarted.migrate(folder["folder_id"], destination)
    assert not restarted.media_cache()


def test_scan_removes_only_empty_externally_missing_clips(catalogue, registry, clips, monkeypatch):
    monkeypatch.setattr("dfsorter.scanning.tool", lambda name: None)
    folder = catalogue.folders()[0]
    project = catalogue.save_project("Protected")
    catalogue.patch(clips[1]["clip_id"], {"tag": "saved"})
    catalogue.patch(clips[2]["clip_id"], {}, membership=(project, True))
    catalogue.create_session([clips[0]["clip_id"]])
    for clip in clips:
        Path(clip["source_path"]).unlink()

    _found, _errors, metrics = ScanCoordinator(catalogue, registry).run([folder])

    assert metrics["deleted"] == [(folder["folder_id"], "VALORANT")]
    assert {clip["clip_id"] for clip in catalogue.clips()} == {
        clips[1]["clip_id"], clips[2]["clip_id"]
    }
    assert catalogue.state("session") is None
    assert catalogue.member_ids(project) == {clips[2]["clip_id"]}
    assert not ScanCoordinator(catalogue, registry).run([folder])[2]["deleted"]


def test_scan_does_not_clean_unavailable_folder_or_explicit_deletion(
    catalogue, registry, clips, tmp_path, monkeypatch
):
    monkeypatch.setattr("dfsorter.scanning.tool", lambda name: None)
    folder = catalogue.folders()[0]
    with catalogue.connection() as database:
        database.execute("INSERT INTO deleted_sources VALUES (?)", (clips[0]["clip_id"],))
    Path(clips[0]["source_path"]).unlink()
    assert not ScanCoordinator(catalogue, registry).run([folder])[2]["deleted"]
    assert len(catalogue.clips()) == 3
    unavailable = dict(folder, path=str(tmp_path / "disconnected"))
    assert not ScanCoordinator(catalogue, registry).run([unavailable])[2]["deleted"]
    assert len(catalogue.clips()) == 3


def test_failure_expiry_change_and_purge(catalogue, registry, clips, monkeypatch):
    monkeypatch.setattr("dfsorter.scanning.tool", lambda name: "ffprobe")
    probed = []

    def probe(path, *args):
        probed.append(path)
        return dict(duration=None, created=None, error="broken", hdr=None)

    monkeypatch.setattr("dfsorter.scanning.inspect_media", probe)
    folders = catalogue.folders()
    result = ScanCoordinator(catalogue, registry).run(folders)[2]
    assert result["probes"] == 3
    assert all(entry["hdr"] is None for entry in catalogue.media_cache().values())
    cached = ScanCoordinator(catalogue, registry).run(folders)[2]
    assert cached["probes"] == 0
    assert len(probed) == 3
    assert cached["scanned_folder_ids"] == [folders[0]["folder_id"]]
    assert cached["file_problems"] == result["file_problems"]
    assert len(cached["file_problems"]) == 3
    path = Path(clips[0]["source_path"])
    assert cached["file_problems"][0] == {
        "path": str(path), "folder_id": folders[0]["folder_id"], "error": "broken",
        "size": path.stat().st_size, "mtime_ns": path.stat().st_mtime_ns,
    }
    with catalogue.connection() as database:
        database.execute("UPDATE media_cache SET inspected_at=0")
    assert ScanCoordinator(catalogue, registry).run(folders)[2]["probes"] == 3
    assert len(probed) == 6
    Path(clips[0]["source_path"]).write_bytes(b"retry")
    assert ScanCoordinator(catalogue, registry).run(folders)[2]["probes"] == 1
    catalogue.remove_folder(folders[0]["folder_id"], purge=True)
    assert not catalogue.media_cache()


def test_missing_tool_and_unstable_file(catalogue, registry, clips, monkeypatch):
    monkeypatch.setattr("dfsorter.scanning.tool", lambda name: None)
    result = ScanCoordinator(catalogue, registry).run(catalogue.folders())
    assert len(result[1]) == 1
    assert not catalogue.media_cache()
    monkeypatch.setattr("dfsorter.scanning.tool", lambda name: "ffprobe")

    def changed(path, *args):
        path.write_bytes(b"replacement")
        return dict(duration=1, created=None, error=None)

    monkeypatch.setattr("dfsorter.scanning.inspect_media", changed)
    result = ScanCoordinator(catalogue, registry).run(catalogue.folders())
    assert result[2]["warnings"] == 3
    assert not catalogue.media_cache()


def test_concurrency_order_and_folder_cancellation(
    catalogue, registry, clips, tmp_path, monkeypatch
):
    monkeypatch.setattr("dfsorter.scanning.tool", lambda name: "ffprobe")
    lock = threading.Lock()
    active = 0
    peak = 0

    def probe(path, *args):
        nonlocal active, peak
        with lock:
            active += 1
            peak = max(peak, active)
        time.sleep(0.03 if path.name == "clip-0.mp4" else 0.01)
        with lock:
            active -= 1
        return dict(duration=1, created=None, error=None)

    monkeypatch.setattr("dfsorter.scanning.inspect_media", probe)
    result = ScanCoordinator(catalogue, registry).run(catalogue.folders())
    assert peak == 2
    assert [item["path"] for item in result[0]] == [clip["source_path"] for clip in clips]
    other = tmp_path / "other"
    other.mkdir()
    (other / "new.mp4").write_bytes(b"new")
    other_id = catalogue.add_folder(other)
    cancelled = threading.Event()

    def cancel_probe(*args):
        cancelled.set()
        return dict(duration=1, created=None, error=None)

    monkeypatch.setattr("dfsorter.scanning.inspect_media", cancel_probe)
    folders = catalogue.folders()
    folders.sort(key=lambda folder: folder["folder_id"] == other_id)
    result = ScanCoordinator(catalogue, registry, cancelled.is_set).run(folders)
    assert len(result[0]) == 3
    assert len(catalogue.clips()) == 3
    assert "canceled" in result[1][0]
    result = ScanCoordinator(catalogue, registry).run(
        [dict(path=str(tmp_path / "missing"), folder_id="bad"), folders[0]]
    )
    assert len(result[0]) == 3
    assert result[1]


def test_probe_reaps_on_cancel_and_timeout(monkeypatch):
    processes = []
    cancelled = threading.Event()

    class Process:
        returncode = None

        def __init__(self, *args, **kwargs):
            self.reaped = False
            processes.append(self)

        def communicate(self, timeout=None):
            if timeout is None:
                self.reaped = True
                return "", ""
            cancelled.set()
            raise subprocess.TimeoutExpired("probe", timeout)

        def poll(self):
            return self.returncode

        def kill(self):
            self.returncode = -1

    monkeypatch.setattr("dfsorter.media.subprocess.Popen", Process)
    with pytest.raises(InterruptedError):
        inspect_media(Path("fake.mp4"), "ffprobe", cancelled.is_set)
    assert processes[-1].reaped
    assert "timed out" in inspect_media(Path("fake.mp4"), "ffprobe", timeout=0)["error"]
    assert processes[-1].reaped


def test_version_one_migration_preserves_data(catalogue, clips):
    catalogue.create_session([clip["clip_id"] for clip in reversed(clips)])
    project = catalogue.save_project("Project")
    catalogue.patch(
        clips[0]["clip_id"],
        {"mainline": "Saved", "metadata": {"kill": 4}},
        membership=(project, True),
    )
    before = catalogue.clips()
    session = catalogue.state("session")
    with catalogue.connection() as database:
        database.execute("DROP TABLE media_cache")
        database.execute("PRAGMA user_version=1")
    migrated = Catalogue(catalogue.path)
    assert migrated.clips() == before
    assert migrated.state("session") == session
    assert migrated.member_ids(project) == {clips[0]["clip_id"]}
    assert not migrated.media_cache()
    assert normalized(clips[0]["source_path"]) == clips[0]["source_path"]


def test_cancel_during_ingestion_rolls_back_folder(catalogue, tmp_path):
    folder = tmp_path / "captures"
    folder.mkdir()
    folder_id = catalogue.add_folder(folder)
    checks = 0

    def cancelled():
        nonlocal checks
        checks += 1
        return checks == 2

    with pytest.raises(InterruptedError):
        catalogue.ingest(folder_id, [dict(path=str(folder / "new.mp4"), game=None)], cancelled)
    assert not catalogue.clips()


def test_medal_scan_learns_subfolders_and_keeps_recordings_unclassified(
    catalogue, tmp_path, monkeypatch,
):
    monkeypatch.setattr("dfsorter.scanning.tool", lambda name: "ffprobe")
    monkeypatch.setattr("dfsorter.scanning.inspect_media", lambda *args: dict(duration=1, created=None, error=None, hdr=0))
    monkeypatch.setattr("dfsorter.nvidia_profiles.driver_profile_index",
                        lambda: profile_index(["NieR:Automata", "Screen Recording", "Clips"]))
    configs = tmp_path / "games"
    configs.mkdir()
    (configs / "valorant.yaml").write_text(
        "name: VALORANT\ncode: VAL\nfields: {}\ndisplay_order: []\n", encoding="utf-8",
    )
    registry = Registry(configs)
    root = tmp_path / "Clips"
    paths = {
        "Apex Legends/a.mp4": "Apex Legends",
        "sCrEeN ReCoRdInG/b.mp4": None,
        "sCrEeN ReCoRdInG/VALORANT/nested.mp4": None,
        "c.mp4": None,
        "NieR Automata/d.mp4": "NieR:Automata",
    }
    for name in paths:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    folder_id = catalogue.add_folder(root)
    catalogue.save_folder_mapping(folder_id, {"Apex Legends": "VALORANT"}, [], [])
    assert catalogue.convert_source_root("medal", root) == folder_id

    _, errors, _ = ScanCoordinator(catalogue, registry).run(catalogue.folders())

    assert not errors
    assert {Path(clip["source_path"]).relative_to(root).as_posix(): clip["game"]
            for clip in catalogue.clips()} == paths
    assert {game["name"]: game["source"] for game in catalogue.games()} == {
        "Apex Legends": "medal", "NieR:Automata": "nvidia",
    }
