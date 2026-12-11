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
