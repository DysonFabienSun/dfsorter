import json
import os

import pytest

from dfsorter import medal


@pytest.mark.parametrize("suffix", ["", os.sep])
def test_detect_nested_root(tmp_path, suffix):
    clips = tmp_path / "Clips"
    clips.mkdir()
    settings = tmp_path / "settings.json"
    settings.write_text(
        json.dumps({
            "recorder": {"clipFolder": str(tmp_path) + suffix},
            "clipFolder": "relative",
        }),
        encoding="utf-8-sig",
    )

    assert medal.detect_root(settings_path=settings) == clips.resolve()


@pytest.mark.parametrize("recorder", [None, {}, {"clipFolder": 42}])
def test_detect_top_level_fallback(tmp_path, recorder):
    clips = tmp_path / "Clips"
    clips.mkdir()
    settings = tmp_path / "settings.json"
    payload = {"clipFolder": str(tmp_path)}
    if recorder is not None:
        payload["recorder"] = recorder
    settings.write_text(json.dumps(payload), encoding="utf-8")

    assert medal.detect_root(settings_path=settings) == clips.resolve()


def test_invalid_nested_string_does_not_use_top_level(tmp_path, caplog, monkeypatch):
    monkeypatch.setattr(medal, "_warned", False)
    (tmp_path / "Clips").mkdir()
    settings = tmp_path / "settings.json"
    settings.write_text(json.dumps({
        "recorder": {"clipFolder": "relative"},
        "clipFolder": str(tmp_path),
    }), encoding="utf-8")

    assert medal.detect_root(settings_path=settings) is None
    assert "not an absolute path" in caplog.text


@pytest.mark.parametrize("content", [None, "{", "{}", '{"clipFolder": "relative"}', "missing_clips"])
def test_invalid_settings_warn_once(tmp_path, caplog, monkeypatch, content):
    monkeypatch.setattr(medal, "_warned", False)
    settings = tmp_path / "settings.json"
    if content == "missing_clips":
        content = json.dumps({"clipFolder": str(tmp_path)})
    if content is not None:
        settings.write_text(content, encoding="utf-8")

    assert medal.detect_root(settings_path=settings) is None
    assert medal.detect_root(settings_path=settings) is None
    assert len([record for record in caplog.records if "Medal settings.json" in record.message]) == 1
