import json
import os

import pytest

from dfsorter import medal


@pytest.mark.parametrize("suffix", ["", os.sep])
def test_detect_root(tmp_path, suffix):
    clips = tmp_path / "Clips"
    clips.mkdir()
    settings = tmp_path / "settings.json"
    settings.write_text(json.dumps({"clipFolder": str(tmp_path) + suffix}), encoding="utf-8-sig")

    assert medal.detect_root(settings_path=settings) == clips.resolve()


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
