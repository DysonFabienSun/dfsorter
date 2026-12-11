import json

import pytest

from dfsorter import nvidia_profiles


@pytest.fixture
def cache_path(tmp_path, monkeypatch):
    path = tmp_path / "cache" / "nvidia-profiles.json"
    monkeypatch.setattr(nvidia_profiles, "_CACHE_PATH", path)
    nvidia_profiles._profile_names.cache_clear()
    yield path
    nvidia_profiles._profile_names.cache_clear()


def test_missing_dll_warns_once_and_uses_disk(cache_path, monkeypatch, caplog):
    def missing_dll():
        raise FileNotFoundError("nvapi64.dll")

    monkeypatch.setattr(nvidia_profiles, "_read_driver", missing_dll)
    assert nvidia_profiles.profile_names() == nvidia_profiles.profile_names() == []
    assert len(caplog.records) == 1
    assert "nvapi64.dll" in caplog.records[0].message

    nvidia_profiles._profile_names.cache_clear()
    cache_path.parent.mkdir()
    cache_path.write_text(json.dumps({"names": ["NieR:Automata"], "count": 1}), encoding="utf-8")
    assert nvidia_profiles.profile_names() == ["NieR:Automata"]


def test_live_names_are_cached_and_disk_refreshes_on_count_change(cache_path, monkeypatch):
    names = ["NieR:Automata"]
    monkeypatch.setattr(nvidia_profiles, "_read_driver", lambda: names.copy())
    assert nvidia_profiles.profile_names() == names
    assert json.loads(cache_path.read_text(encoding="utf-8")) == {"names": names, "count": 1}

    names[:] = ["Palworld"]
    assert nvidia_profiles.profile_names() == ["NieR:Automata"]
    nvidia_profiles._profile_names.cache_clear()
    assert nvidia_profiles.profile_names() == names
    assert json.loads(cache_path.read_text(encoding="utf-8"))["names"] == ["NieR:Automata"]

    names.append("NieR:Automata")
    nvidia_profiles._profile_names.cache_clear()
    assert nvidia_profiles.profile_names() == names
    assert json.loads(cache_path.read_text(encoding="utf-8")) == {"names": names, "count": 2}


def test_profile_keys_match_apostrophes_and_preserve_first_spelling():
    pubg = "PLAYERUNKNOWN'S BATTLEGROUNDS"
    index = nvidia_profiles.profile_index([pubg, "PLAYERUNKNOWN’S BATTLEGROUNDS", "NieR:Automata"])
    assert index[nvidia_profiles.profile_key("PLAYERUNKNOWNS BATTLEGROUNDS")] == pubg
    assert index[nvidia_profiles.profile_key("NieR Automata")] == "NieR:Automata"
    assert nvidia_profiles.profile_key("temp") not in index
