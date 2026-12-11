import os
from pathlib import Path

import pytest

from dfsorter.folder_mapping import effective_game, game_folder_rows
from dfsorter.media import discover_paths
from dfsorter.nvidia_profiles import profile_index
from dfsorter.scanning import ScanCoordinator


def make_capture(root, *relative_paths):
    for relative in relative_paths:
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    return root


def test_medal_groups_by_matching_ancestor_or_immediate_parent(tmp_path, registry):
    root = make_capture(
        tmp_path / "MEDAL", "Clips/Counter-Strike 2/session/one.mp4",
        "Clips/Palworld/two.mp4", "Clips/temp/three.mp4", "Clips/VALORANT/four.mp4",
    )
    rows = game_folder_rows(discover_paths(root, registry), root, registry, {})
    assert [(row.relative_path, row.game, len(row.items)) for row in rows] == [
        ("Clips\\Palworld", None, 1), ("Clips\\temp", None, 1),
        ("Clips\\Counter-Strike 2", "Counter-strike 2", 1),
        ("Clips\\VALORANT", "VALORANT", 1),
    ]


def test_val_groups_uuid_subfolders_at_root(tmp_path, registry):
    root = make_capture(tmp_path / "VAL", "7247/one.mp4", "8928/two.mp4")
    row, = game_folder_rows(discover_paths(root, registry), root, registry, {})
    assert (row.folder, row.relative_path, row.game, len(row.items)) == (root, ".", "VALORANT", 2)


def test_nearest_decision_wins_and_no_game_stops_ancestor_walk(tmp_path, registry):
    root = make_capture(
        tmp_path / "VAL", "Counter-Strike 2/one.mp4",
        "Counter-Strike 2/temp/sub/two.mp4", "manual/three.mp4",
    )
    rules = {".": "Overwatch 2", os.path.normcase("Counter-Strike 2\\temp"): None}
    found = discover_paths(root, registry, rules=rules)
    assert {Path(item["path"]).name: item["game"] for item in found} == {
        "one.mp4": "Counter-strike 2", "two.mp4": None, "three.mp4": "Overwatch 2",
    }
    row = game_folder_rows(found, root, registry, rules)[0]
    assert row.relative_path == "Counter-Strike 2\\temp"


@pytest.mark.skipif(os.name != "nt", reason="Windows rule keys are case insensitive")
def test_rule_keys_match_case_insensitively_with_filesystem_display_spelling(tmp_path, registry):
    root = make_capture(tmp_path / "VAL", "Clips/Temp/clip.mp4")
    rules = {"clips\\temp": "Counter-Strike 2"}
    found = discover_paths(root, registry, rules=rules)
    assert effective_game(root / "CLIPS/TEMP/clip.mp4", root, registry, rules) == "Counter-Strike 2"
    row, = game_folder_rows(found, root, registry, rules)
    assert row.relative_path == "Clips\\Temp"


def test_nvidia_and_nonautomatic_folders_ignore_rules(tmp_path, registry):
    root = make_capture(tmp_path / "recordings", "VAL/one.mp4", "Recording/two.mp4")
    rules = {os.path.normcase("VAL"): None, os.path.normcase("Recording"): "VALORANT"}
    assert {item["game"] for item in discover_paths(root, registry, kind="nvidia", rules=rules)} == {
        "VALORANT", "Recording",
    }
    assert {item["game"] for item in discover_paths(
        root, registry, forced_game="Counter-strike 2", rules=rules,
    )} == {"Counter-strike 2"}
    assert {item["game"] for item in discover_paths(
        root, registry, assignment_mode="unclassified", rules=rules,
    )} == {None}


def test_scan_applies_rules_and_preserves_assigned_games(catalogue, registry, tmp_path, monkeypatch):
    monkeypatch.setattr("dfsorter.scanning.tool", lambda name: None)
    root = make_capture(tmp_path / "recordings", "VAL/one.mp4", "temp/two.mp4", "temp/three.mp4")
    folder_id = catalogue.add_folder(root)
    catalogue.ingest(folder_id, [{"path": root / "temp/two.mp4", "game": "Overwatch 2"}])
    catalogue.save_folder_mapping(folder_id, {"VAL": None, "temp": "VALORANT"}, [], [])
    ScanCoordinator(catalogue, registry).run(catalogue.folders())
    assert {Path(clip["source_path"]).name: clip["game"] for clip in catalogue.clips()} == {
        "one.mp4": None, "two.mp4": "Overwatch 2", "three.mp4": "VALORANT",
    }


def test_profile_only_applies_at_the_immediate_parent(tmp_path, registry):
    root = make_capture(
        tmp_path / "capture", "Videos/Overwolf/Outplayed/Unknown Game/x.mp4",
        "Clips/NieR Automata/nier.mp4",
    )
    profiles = profile_index(["Overwolf", "NieR:Automata"])
    found = discover_paths(root, registry, profiles=profiles)
    assert {Path(item["path"]).name: (item["game"], item.get("learned_label")) for item in found} == {
        "x.mp4": (None, None),
        "nier.mp4": ("NieR:Automata", "NieR Automata"),
    }


def test_immediate_profile_wins_over_registered_ancestor_but_not_same_level_registry(tmp_path, registry):
    root = make_capture(
        tmp_path / "VAL", "NieR Automata/nier.mp4", "VAL/registered.mp4",
        "NieR Automata/session/ancestor.mp4", "Palworld/blocked.mp4",
    )
    profiles = profile_index(["NieR:Automata", "Palworld", "Val"])
    rules = {os.path.normcase("Palworld"): None}
    found = discover_paths(root, registry, rules=rules, profiles=profiles)
    assert {Path(item["path"]).name: (item["game"], item.get("learned_label")) for item in found} == {
        "nier.mp4": ("NieR:Automata", "NieR Automata"),
        "registered.mp4": ("VALORANT", None),
        "ancestor.mp4": ("VALORANT", None),
        "blocked.mp4": (None, None),
    }


def test_nvidia_root_profile_uses_the_same_registry_precedence(tmp_path, registry):
    root = make_capture(tmp_path / "Val", "clip.mp4")
    item, = discover_paths(root, registry, kind="nvidia")
    assert item["game"] is None
    item, = discover_paths(root, registry, kind="nvidia", profiles=profile_index(["Val"]))
    assert item["game"] == "VALORANT" and "learned_label" not in item
    root = make_capture(tmp_path / "NieR Automata", "clip.mp4")
    item, = discover_paths(root, registry, kind="nvidia", profiles=profile_index(["NieR:Automata"]))
    assert (item["game"], item["learned_label"]) == ("NieR:Automata", "NieR Automata")
