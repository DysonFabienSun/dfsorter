import random

from dfsorter.tips import TipLibrary


def test_tip_rotation_filters_by_game_and_exhausts_eligible_pool(tmp_path, monkeypatch):
    (tmp_path / "default.yaml").write_text("tips: [Generic A, Generic B]\n", encoding="utf-8")
    (tmp_path / "VALORANT.yaml").write_text(
        "game: VALORANT\ntips: [VALORANT only]\n", encoding="utf-8"
    )
    library = TipLibrary(tmp_path)
    monkeypatch.setattr(random, "choice", lambda options: options[0])
    assert [library.next("VALORANT") for _ in range(3)] == [
        "Generic A", "Generic B", "VALORANT only"
    ]
    assert library.next("VALORANT") in {"VALORANT only", "Generic A", "Generic B"}
    assert library.next(None) in {"Generic A", "Generic B"}


def test_invalid_tip_file_does_not_load_partial_entries(tmp_path):
    (tmp_path / "default.yaml").write_text("tips: [Valid, '']\n", encoding="utf-8")
    library = TipLibrary(tmp_path)
    assert library.tips == []
    assert len(library.errors) == 1


def test_tip_language_prefers_a_localized_file_and_falls_back_per_file(tmp_path, monkeypatch):
    (tmp_path / "default.yaml").write_text("tips: [Generic]\n", encoding="utf-8")
    (tmp_path / "VALORANT.yaml").write_text(
        "game: VALORANT\ntips: [VALORANT only]\n", encoding="utf-8"
    )
    localized = tmp_path / "zh_CN"
    localized.mkdir()
    (localized / "default.yaml").write_text("tips: [中文提示]\n", encoding="utf-8")
    monkeypatch.setattr(random, "choice", lambda options: options[0])

    chinese = TipLibrary(tmp_path, language="zh_CN")
    assert {chinese.next("VALORANT"), chinese.next("VALORANT")} == {"中文提示", "VALORANT only"}
    english = TipLibrary(tmp_path, language="en")
    assert {english.next("VALORANT"), english.next("VALORANT")} == {"Generic", "VALORANT only"}
