import json
import logging

import pytest

from dfsorter import nvidia


@pytest.fixture(autouse=True)
def reset_warnings(monkeypatch):
    monkeypatch.setattr(nvidia, "_warned", set())


def write_json(path, document):
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


def test_gallery_wins_and_registry_is_fallback(tmp_path):
    gallery = tmp_path / "GallerySettings.json"
    fallback = tmp_path / "fallback"
    assert nvidia.detect_root(gallery_path=gallery, registry_reader=lambda: str(fallback)) == fallback
    write_json(gallery, {"settings": {"currentDirectoryV2": str(tmp_path)}})
    assert nvidia.detect_root(gallery_path=gallery, registry_reader=lambda: str(fallback)) == tmp_path


@pytest.mark.parametrize("contents", [None, "{", '{"info":{"version":7}}', '{"UGC":{}}'])
def test_bad_tracker_is_optional_and_warns_once(tmp_path, caplog, contents):
    tracker = tmp_path / "UGCTracker.json"
    if contents is not None:
        tracker.write_text(contents, encoding="utf-8")
    for _ in range(2):
        assert nvidia.tracker_index(tmp_path, tracker_path=tracker) == {}
    assert len([row for row in caplog.records if row.levelno == logging.WARNING]) == 1


@pytest.mark.parametrize("missing", [0, "0"])
def test_zero_cms_id_is_not_joined(tmp_path, missing):
    root = tmp_path / "NVIDIA"
    tracker = write_json(tmp_path / "UGCTracker.json", {"UGC": [
        {"path": str(root / "Defilade" / "clip.mp4"), "profileName": "Defilade",
         "shortName": "", "cmsId": missing},
    ]})
    storage = write_json(tmp_path / "ApplicationStorage.json", {"Applications": [
        {"Application": {"CmsId": missing, "DisplayName": "Adobe Premiere Pro"}},
    ]})
    assert nvidia.tracker_index(root, tracker_path=tracker) == {"defilade": (None, None)}
    assert nvidia.display_names(storage_path=storage) == {}


def test_tracker_and_application_storage_join_by_cms_id(tmp_path):
    root = tmp_path / "NVIDIA"
    label = "ACE COMBAT 8  WINGS OF THEVE"
    tracker = write_json(tmp_path / "UGCTracker.json", {
        "info": {"version": 7},
        "UGC": [
            {"path": str(root / label / "clip.mp4"), "profileName": label,
             "shortName": "ace_combat_8_wings_of_theve", "cmsId": 42},
            {"path": str(tmp_path / "Other" / "Valorant" / "clip.mp4"),
             "profileName": "Valorant", "shortName": "valorant", "cmsId": 7},
        ],
    })
    storage = write_json(tmp_path / "ApplicationStorage.json", {"Applications": [
        {"Application": {"CmsId": 42, "DisplayName": "ACE COMBAT 8: Wings of Theve"}},
        {"Application": {"CmsId": 7, "DisplayName": ""}},
        {},
    ]})
    assert nvidia.tracker_index(root, tracker_path=tracker) == {
        "ace combat 8 wings of theve": ("ace_combat_8_wings_of_theve", "42"),
    }
    assert nvidia.display_names(storage_path=storage) == {"42": "ACE COMBAT 8: Wings of Theve"}
