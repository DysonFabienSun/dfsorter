import pytest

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
    ("ACE COMBAT 8  WINGS OF THEVE", "AC8WOT"),
    ("明日方舟 终末地", "GM"),
    ("--", "GM"),
])
def test_generate_code(label, expected):
    assert generate_code(label, set()) == expected


def test_code_collisions():
    assert generate_code("Valorant", {"VAL"}) == "VA2"
    taken = {"CODMW4", *(f"CODMW{index}" for index in range(2, 10))}
    assert generate_code("Call of Duty Modern Warfare 4", taken) == "CODM10"
    assert generate_code("明日方舟", {"GM"}) == "G2"
