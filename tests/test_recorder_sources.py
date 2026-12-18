from dataclasses import replace

from dfsorter import recorder_sources as registry


def test_registry_order_and_dismissal_identity():
    assert registry.kinds() == ("nvidia", "medal")
    assert registry.source("nvidia") is registry.NVIDIA
    assert registry.source("nvidia").dismissed_state_key == "nvidia_dismissed_root"
    assert registry.source("manual") is None


def test_detect_roots_omits_missing_sources(tmp_path, monkeypatch):
    monkeypatch.setattr(registry, "SOURCES", (
        replace(registry.NVIDIA, detect=lambda: None),
        replace(registry.MEDAL, detect=lambda: tmp_path),
    ))

    assert registry.detect_roots() == {"medal": tmp_path}
