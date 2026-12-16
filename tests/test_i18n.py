import shutil
from datetime import datetime

import pytest
from PySide6.QtCore import QCoreApplication, QLocale
from PySide6.QtGui import QFont, QFontDatabase, QTextDocument
from PySide6.QtWidgets import QApplication, QDialogButtonBox

from dfsorter.app_paths import ROOT
from dfsorter.i18n import install_translators, resolve_language
from dfsorter.parsing import preview_command
from dfsorter.session_queue import SessionQueueStack, capture_date_label, queue_segments
from dfsorter.theme import SIZES, apply_theme, cjk_ui, font, help_text, line_gap, mono_font
from dfsorter.widgets import panel_heading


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


def test_real_zh_cn_catalog_loads_app_and_qt_strings(tmp_path, monkeypatch, registry):
    source = tmp_path / "i18n/dfsorter_zh_CN.ts"
    source.parent.mkdir()
    shutil.copyfile(ROOT / "i18n/dfsorter_zh_CN.ts", source)
    application = QApplication.instance() or QApplication([])
    assert not cjk_ui()
    monkeypatch.setattr(QLocale, "system", lambda: QLocale("zh_TW"))
    install_translators(application, tmp_path, "system")
    translators = getattr(application, "dfsorter_translators", ())
    try:
        assert cjk_ui()
        apply_theme(application, "dark")
        heading = panel_heading("片库")
        lite_heading = panel_heading("片库", lite=True)
        assert heading.font().pixelSize() == 13
        assert heading.font().weight() == QFont.Weight.DemiBold
        assert heading.font().capitalization() == QFont.Capitalization.MixedCase
        assert heading.font().letterSpacing() == 0
        assert font("xs").pixelSize() == 11
        assert line_gap("card_line_gap") == SIZES["card_line_gap"] + 2
        if {"Segoe UI", "Microsoft YaHei UI"} <= set(QFontDatabase.families()):
            # Latin keeps the English face; YaHei UI covers Chinese glyphs only.
            assert application.font().families()[:2] == ["Segoe UI", "Microsoft YaHei UI"]
            assert lite_heading.font().families()[0] != "Microsoft YaHei UI"
            assert "Microsoft YaHei UI" in lite_heading.font().families()
            assert mono_font().families()[-1] == "Microsoft YaHei UI"
        document = QTextDocument()
        document.setHtml(help_text("第一行\n第二行"))
        assert document.firstBlock().blockFormat().lineHeight() == 150
        assert (tmp_path / "cache/i18n/dfsorter_zh_CN.qm").is_file()
        assert len(translators) == 2
        assert QCoreApplication.translate("ui", "Home") == "主页"
        assert QCoreApplication.translate("browse", "Share") == "分享"
        assert QCoreApplication.translate("activities", "Output Jobs") == "输出任务"
        assert QCoreApplication.translate("clip_library", "Delete marked…") == "删除已标记片段…"
        assert QCoreApplication.translate("session_page", "No pending clips in this scope.") == "此范围内没有待定片段。"
        assert QCoreApplication.translate("editing", "Save and return to clip") == "保存并返回片段"
        assert QCoreApplication.translate("project_summary", "Ready {count}").format(count=2) == "可导出 2"
        assert QCoreApplication.translate("project_export_dialog", "Filename format") == "文件名格式"
        _, state, message = preview_command("bogus:abc", "VALORANT", registry, submitted=True)
        assert state == "invalid"
        assert message == "未知的字段前缀：bogus"
        captured = datetime(2026, 12, 16).astimezone()
        assert capture_date_label(captured, "%b %Y", month_only=True) == "2026年12月"
        segment, = queue_segments([("VALORANT", captured)])
        tooltip = SessionQueueStack._tooltip(segment)
        assert tooltip.startswith("VALORANT · 1")
        assert tooltip.endswith("2026年12月16日")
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
        apply_theme(application, "dark")
    assert not cjk_ui()
    assert font("xs").pixelSize() == 11
    assert capture_date_label(captured, "%b %Y", month_only=True) == captured.strftime("%b %Y")
    assert SessionQueueStack._tooltip(segment) == f"VALORANT · 1 clips\n{captured:%d %b %Y}"


@pytest.mark.parametrize("compiler", ["base_interpreter", "missing"])
def test_source_run_loads_zh_cn_without_venv_scripts(tmp_path, monkeypatch, compiler):
    import os
    import sys

    from dfsorter import i18n

    source = tmp_path / "i18n/dfsorter_zh_CN.ts"
    source.parent.mkdir()
    shutil.copyfile(ROOT / "i18n/dfsorter_zh_CN.ts", source)
    # The Dev shortcut starts uv's base pythonw.exe, which has no pyside6-lrelease beside it.
    monkeypatch.setattr(sys, "executable", str(tmp_path / "base/pythonw.exe"))
    if compiler == "missing":
        compiled = tmp_path / "cache/i18n/dfsorter_zh_CN.qm"
        compiled.parent.mkdir(parents=True)
        i18n._compile_translation(source, compiled)
        os.utime(source, ns=(compiled.stat().st_mtime_ns + 10**9,) * 2)
        monkeypatch.setattr(i18n, "lrelease_executable", lambda: tmp_path / "missing.exe")
    application = QApplication.instance() or QApplication([])
    install_translators(application, tmp_path, "zh_CN")
    translators = getattr(application, "dfsorter_translators", ())
    try:
        assert len(translators) == 2
        assert QCoreApplication.translate("ui", "Home") == "主页"
    finally:
        for translator in translators:
            application.removeTranslator(translator)
        if translators:
            del application.dfsorter_translators
