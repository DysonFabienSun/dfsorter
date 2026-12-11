from types import SimpleNamespace

import pytest

from dfsorter.config import Registry
from dfsorter.game_identity import generate_code, normalize_label, slug


def test_normalize_label():
    assert normalize_label("  Arknights\t\u2003Endfield  ") == "Arknights Endfield"


@pytest.mark.parametrize(("label", "expected"), [
    ("Counter-strike 2", "counter_strike_2"),
    ("ACE COMBAT 8  WINGS OF THEVE", "ace_combat_8_wings_of_theve"),
    (" 明日方舟__终末地 ", "明日方舟_终末地"),
    ("", "game_da39a3ee"),
])
def test_slug(label, expected):
    assert slug(label) == expected


@pytest.mark.parametrize(("label", "expected"), [
    ("Counter-strike 2", "CS2"),
    ("Call of Duty Modern Warfare 4", "CODMW4"),
    ("Cyberpunk 2077", "C2077"),
    ("Valorant", "VAL"),
    ("ACE COMBAT 8: WINGS OF THEVE", "AC8"),
    ("007 First Light", "007FL"),
    ("PLAYERUNKNOWN'S BATTLEGROUNDS", "PB"),
    ("PLAYERUNKNOWN’S BATTLEGROUNDS", "PB"),
    ("明日方舟 终末地", "GM"),
    ("--", "GM"),
])
def test_generate_code(label, expected):
    assert generate_code(label, set()) == expected


def test_code_collisions():
    assert generate_code("ACE COMBAT 8: WINGS OF THEVE", {"AC8"}) == "AC2"
    assert generate_code("Valorant", {"VAL"}) == "VA2"
    taken = {"CODMW4", *(f"CODMW{index}" for index in range(2, 10))}
    assert generate_code("Call of Duty Modern Warfare 4", taken) == "CODM10"
    assert generate_code("明日方舟", {"GM"}) == "G2"


def test_registry_resolves_learned_games_and_folds_into_config(registry, catalogue):
    catalogue.learn_game("valorant", "Original name", aliases=("Original label",), nvidia_cms_id="42")
    catalogue.learn_game("a_different_id", "Another name", aliases=("VAL",))
    catalogue.learn_game("learned_game", "Learned game", aliases=("Capture label",))
    combined = Registry(registry.directory, learned=catalogue.games())
    assert combined.folds == [("a_different_id", "VALORANT"), ("valorant", "VALORANT")]
    assert combined.game("Original label") is combined.games["VALORANT"]
    game = combined.game("capture label")
    assert game is combined.games["Learned game"]
    assert (game.source, game.game_id, game.fields, game.display_order) == (
        "nvidia", "learned_game", {}, ["mainline"],
    )
    assert game.review_fields == game.field_order == ["mainline", "rating", "tag"]
    for learned_id, name in combined.folds:
        catalogue.fold_into_config(learned_id, name)
    reloaded = Registry(registry.directory, learned=catalogue.games(), overlays=catalogue.game_overlays())
    assert not reloaded.folds
    assert reloaded.game("Original name") is reloaded.games["VALORANT"]
    assert reloaded.game("Original label").nvidia_cms_id == "42"


def test_registry_reports_duplicate_config_ids(tmp_path):
    replacements = {
        "first.yaml": {"name": "Example name", "code": "EN1", "fields": {}, "display_order": []},
        "second.yaml": {"name": "Example-name", "code": "EN2", "fields": {}, "display_order": []},
    }
    registry = Registry(tmp_path, replacements)
    assert registry.errors == ["second.yaml: Duplicate game ID"]


def catalogue_registry(directory, catalogue, *, database=None):
    return Registry(
        directory,
        learned=catalogue.games(database=database),
        overlays=catalogue.game_overlays(database=database),
    )


def test_restore_folded_orphan_preserves_nvidia_identity(tmp_path, catalogue):
    directory = tmp_path / "configs/games"
    directory.mkdir(parents=True)
    yaml_file = directory / "Example.yaml"
    yaml_text = (
        "name: Example Game\ncode: CFG\naliases: [Old label]\n"
        "fields: {}\ndisplay_order: [mainline]\n"
    )
    yaml_file.write_text(yaml_text, encoding="utf-8")
    catalogue.learn_game("old_label", "Old label", aliases=("Recording label",), nvidia_cms_id="42")
    folder_id = catalogue.add_folder(tmp_path)
    catalogue.ingest(folder_id, [{"path": str(tmp_path / "clip.mp4"), "game": "Old label"}])
    assert catalogue_registry(directory, catalogue).folds == [("old_label", "Example Game")]
    catalogue.fold_into_config("old_label", "Example Game")
    overlay, = catalogue.game_overlays()
    clips = catalogue.clips()
    assert clips[0]["game"] == "Example Game"
    yaml_file.unlink()

    with catalogue.connection() as database:
        database.execute("BEGIN IMMEDIATE")
        registry = catalogue_registry(directory, catalogue, database=database)
        assert registry.game("Example Game") is None
        assert catalogue.restore_orphan_games(registry, database=database) == ["Example Game"]

    restored, = catalogue.games()
    assert restored["game_id"] == overlay["game_id"] == "example_game"
    assert restored["aliases"] == overlay["aliases"] == ["Old label", "Recording label"]
    assert restored["nvidia_cms_id"] == overlay["nvidia_cms_id"] == "42"
    assert restored["source"] == "nvidia"
    assert restored["code"] == "EG"
    assert catalogue.game_overlays() == []
    assert catalogue.clips() == clips
    reloaded = catalogue_registry(directory, catalogue)
    assert reloaded.game("Example Game") is reloaded.game("Recording label")
    assert reloaded.game("Example Game").source == "nvidia"
    assert catalogue.learn_game("old_label", "Old label", nvidia_cms_id="42") == restored
    assert catalogue.games() == [restored]

    yaml_file.write_text(yaml_text, encoding="utf-8")
    folded = catalogue_registry(directory, catalogue)
    assert folded.folds == [("example_game", "Example Game")]
    catalogue.fold_into_config(*folded.folds[0])
    reloaded = catalogue_registry(directory, catalogue)
    assert not catalogue.games()
    assert not reloaded.folds
    assert reloaded.game("Recording label").code == "CFG"
    assert catalogue.clips() == clips


def test_restore_rule_and_forced_game_orphans_with_collisions(tmp_path, catalogue):
    directory = tmp_path / "configs/games"
    directory.mkdir(parents=True)
    (directory / "Configured.yaml").write_text(
        "name: Configured\ncode: RG\nfields: {}\ndisplay_order: [mainline]\n",
        encoding="utf-8",
    )
    catalogue.learn_game("rule_game", "Other Game", code="R2")
    automatic = tmp_path / "automatic"
    automatic.mkdir()
    folder_id = catalogue.add_folder(automatic)
    catalogue.save_folder_mapping(folder_id, {"subfolder": "Rule Game"}, [], [])
    forced = tmp_path / "forced"
    forced.mkdir()
    forced_id = catalogue.add_folder(forced, forced_game="Forced Game")

    with catalogue.connection() as database:
        database.execute("BEGIN IMMEDIATE")
        registry = catalogue_registry(directory, catalogue, database=database)
        assert catalogue.restore_orphan_games(registry, database=database) == ["Forced Game", "Rule Game"]

    reloaded = catalogue_registry(directory, catalogue)
    assert reloaded.game("Forced Game").source == "folder"
    rule = reloaded.game("Rule Game")
    assert (rule.source, rule.game_id, rule.code) == ("folder", "rule_game_2", "R3")
    assert catalogue.folder_rules(folder_id) == {"subfolder": "Rule Game"}
    folder, = catalogue.rows("SELECT forced_game FROM folders WHERE folder_id=?", (forced_id,))
    assert folder["forced_game"] == "Forced Game"
    assert not catalogue.clips()


def test_registry_load_defers_orphan_restore_when_a_yaml_is_broken(tmp_path, catalogue):
    from dfsorter.ui import Window

    directory = tmp_path / "configs/games"
    directory.mkdir(parents=True)
    bad_yaml = directory / "Broken.yaml"
    bad_yaml.write_text("name: [unclosed\n", encoding="utf-8")
    folder_id = catalogue.add_folder(tmp_path)
    catalogue.ingest(folder_id, [{"path": str(tmp_path / "clip.mp4"), "game": "Example Game"}])
    window = SimpleNamespace(root=tmp_path, catalogue=catalogue)

    Window.load_game_registry(window)
    assert window.registry.errors[0].startswith("Broken.yaml:")
    assert window.registry.game("Example Game") is None
    assert catalogue.games() == []

    bad_yaml.unlink()
    Window.load_game_registry(window)
    assert window.registry.errors == [f"No game YAML files found in {directory}"]
    assert window.registry.game("Example Game").source == "folder"
    assert [game["name"] for game in catalogue.games()] == ["Example Game"]
