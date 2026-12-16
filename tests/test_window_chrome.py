import ctypes
from types import SimpleNamespace

import pytest

from dfsorter import window_chrome
from dfsorter.theme import THEMES


@pytest.mark.parametrize(("scheme", "ground", "text"), [
    ("dark", 0x000B0807, 0x00DCD1C5),
    ("light", 0x00E6E1DC, 0x002B251F),
])
def test_window_chrome_packs_dwm_attributes(monkeypatch, caplog, scheme, ground, text):
    calls = []

    def set_window_attribute(handle, attribute, value, size):
        calls.append((handle, attribute, ctypes.cast(value, ctypes.POINTER(ctypes.c_uint32))[0], size))
        return -2147024809 if attribute == 35 else 0

    monkeypatch.setattr(window_chrome.sys, "platform", "win32")
    monkeypatch.setattr(window_chrome, "QGuiApplication", SimpleNamespace(platformName=lambda: "windows"))
    monkeypatch.setattr(ctypes, "windll", SimpleNamespace(dwmapi=SimpleNamespace(
        DwmSetWindowAttribute=set_window_attribute,
    )), raising=False)
    with caplog.at_level("DEBUG", logger=window_chrome.__name__):
        window_chrome.apply_caption_colors(SimpleNamespace(winId=lambda: 42), THEMES[scheme])

    assert calls == [(42, 35, ground, 4), (42, 36, text, 4), (42, 34, ground, 4)]
    assert "DwmSetWindowAttribute(35) returned 0x80070057" in caplog.text
