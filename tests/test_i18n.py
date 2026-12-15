import shutil

import pytest
from PySide6.QtCore import QCoreApplication, QLocale
from PySide6.QtWidgets import QApplication, QDialogButtonBox

from dfsorter.app_paths import ROOT
from dfsorter.i18n import install_translators, resolve_language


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


def test_real_zh_cn_catalog_loads_app_and_qt_strings(tmp_path):
    source = tmp_path / "i18n/dfsorter_zh_CN.ts"
    source.parent.mkdir()
    shutil.copyfile(ROOT / "i18n/dfsorter_zh_CN.ts", source)
    application = QApplication.instance() or QApplication([])
    install_translators(application, tmp_path, "zh_CN")
    translators = getattr(application, "dfsorter_translators", ())
    try:
        assert (tmp_path / "cache/i18n/dfsorter_zh_CN.qm").is_file()
        assert len(translators) == 2
        assert QCoreApplication.translate("ui", "Home") == "主页"
        assert QCoreApplication.translate("browse", "Share") == "分享"
        assert QCoreApplication.translate("activities", "Output Jobs") == "输出任务"
        assert QCoreApplication.translate("clip_library", "Delete marked…") == "删除已标记片段…"
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        assert buttons.button(QDialogButtonBox.StandardButton.Ok).text().startswith("确定")
        assert buttons.button(QDialogButtonBox.StandardButton.Cancel).text().startswith("取消")
    finally:
        for translator in translators:
            application.removeTranslator(translator)
        if translators:
            del application.dfsorter_translators
