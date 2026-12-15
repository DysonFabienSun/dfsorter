import pytest
from PySide6.QtCore import QLocale

from dfsorter.i18n import resolve_language


@pytest.mark.parametrize(
    ("preference", "locale", "expected"),
    [
        ("system", "zh_CN", "zh_CN"),
        ("system", "zh_TW", "zh_CN"),
        ("system", "en_US", "en"),
        (None, "zh_CN", "zh_CN"),
        (["invalid"], "en_US", "en"),
        ("en", "zh_CN", "en"),
        ("zh_CN", "en_US", "zh_CN"),
    ],
)
def test_resolve_language(monkeypatch, preference, locale, expected):
    monkeypatch.setattr(QLocale, "system", lambda: QLocale(locale))
    assert resolve_language(preference) == expected
