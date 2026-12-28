import sys
from pathlib import Path
from unittest.mock import Mock

import pytest
from PySide6.QtCore import QEvent, QPoint, Qt
from PySide6.QtGui import QColor, QImage, QKeyEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog, QLabel, QMessageBox, QPushButton
from test_interface_mode import app_root as app_root
from test_interface_mode import application as application
from test_interface_mode import open_window as open_window

from dfsorter.catalogue import Catalogue
from dfsorter.deletion import delete_reviewed, preview, recycle_original
from dfsorter.deletion_dialog import DeletionDialog
from dfsorter.folder_mapping_table import NewFolderGameDialog
from dfsorter.folder_preview_dialog import FolderPreviewDialog
from dfsorter.theme import COLORS, FONT_SIZES, THEMES
from dfsorter.widgets import CLIP_ROLE


@pytest.fixture(params=["lite"])
def browse(request, app_root, open_window, application):
    (app_root / "data/settings.yaml").write_text(
        f"theme: dark\ninterface_mode: {request.param}\n", encoding="utf-8"
    )
    captures = app_root / "captures"
    captures.mkdir()
    catalogue = Catalogue(app_root / "data/dfsorter.db")
    folder = catalogue.add_folder(captures)
    paths = [captures / f"clip-{i}.mp4" for i in range(3)]
    for path in paths:
        path.touch()
    catalogue.ingest(folder, [{"path": str(path), "game": "VALORANT"} for path in paths])
    window = open_window()
    window.panel("Browse")
    window.activateWindow()
    application.processEvents()
    return window


def test_working_area_glass_normalizes_thumbnails_and_stays_inside_frames(browse, application, monkeypatch):
    window = browse
    clip = window.catalogue.clip(window.browse_id)
    key = window.thumbnails.signature(clip)
    thumbnail = QImage(168, 96, QImage.Format.Format_RGB32)
    window.cancel_page_transition()
    frame = window.browse.clip_panel
    clip_point = QPoint(frame.width() // 2, 8)
    dark = THEMES["dark"]
    base = QColor(dark["work_surface"])
    samples = []
    corners = []
    field_samples = []
    for color in ("#F8F2DC", "#0000FF", "#777777", "#030405"):
        thumbnail.fill(QColor(color))
        window.thumbnails.ready.emit(clip["clip_id"], key, thumbnail)
        QTest.qWait(20)
        samples.append(frame.grab().toImage().pixelColor(clip_point))
        field = window.panel_ground.work_glass()
        corners.extend(
            field.pixelColor(x, y) for x in (0, field.width() - 1) for y in (3, field.height() - 1)
        )
        field_samples.extend(
            field.pixelColor(x, y) for y in range(0, field.height(), 25) for x in range(0, field.width(), 25)
        )

    assert samples[1] != samples[2]
    # The field stores 8-bit RGB, so the HSL bounds can round by half a channel level.
    lightness_rounding = 0.5 / 255
    for sample in corners:
        hue_distance = abs((sample.hslHueF() - base.hslHueF() + 0.5) % 1 - 0.5) * 360
        assert hue_distance <= dark["work_glass_hue_cap"]
        assert 0.10 - lightness_rounding <= sample.lightnessF() <= 0.19 + lightness_rounding

    def relative_luminance(color):
        rgb = color.getRgbF()[:3]
        red, green, blue = [
            channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4
            for channel in rgb
        ]
        return 0.2126 * red + 0.7152 * green + 0.0722 * blue

    for text_role, threshold in (("text_primary", 7), ("text_secondary", 4.5)):
        text_color = dark[text_role]
        text_luminance = relative_luminance(QColor(text_color))
        ratios = [(text_luminance + 0.05) / (relative_luminance(sample) + 0.05) for sample in field_samples]
        print(f"{text_color} minimum field contrast: {min(ratios):.2f}:1")
        assert min(ratios) >= threshold
    handle = window.splitter.handle(1)
    gutter_point = handle.mapTo(window, QPoint(1, 60))
    assert window.grab().toImage().pixelColor(gutter_point) == QColor("#0E131A")

    window.set_theme("light", persist=False)
    application.processEvents()
    assert frame.grab().toImage().pixelColor(clip_point) == QColor("#F8F6FF")

    window.set_theme("dark", persist=False)
    monkeypatch.setattr(window.thumbnails, "request", lambda clip: (key, None))
    window.refresh_work_glass()
    fallback = frame.grab().toImage().pixelColor(clip_point)
    assert fallback.getRgb()[:3] == pytest.approx(QColor("#1D1B28").getRgb()[:3], abs=3)


def test_title_undo_shortcut(browse):
    clip_id = browse.browse_id
    assert browse.set_lite_fields(clip_id, mainline="New title")
    assert browse.catalogue.clip(clip_id)["mainline"] == "New title"
    assert browse.undo_button.isEnabled()
    browse.browse.player.setFocus()
    QTest.keyClick(browse.browse.player, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert browse.catalogue.clip(clip_id)["mainline"] is None
    assert browse.redo_button.isEnabled()
    browse.redo_button.click()
    assert browse.catalogue.clip(clip_id)["mainline"] == "New title"


def test_lite_slate_rich_title_uses_window_palette_after_refresh(browse, monkeypatch):
    assert browse.set_lite_fields(browse.browse_id, mainline="Clean extraction")
    monkeypatch.setitem(COLORS, "text_primary", "#334455")
    browse.set_theme("dark", persist=False)

    rich_title = browse.library.currentItem().data(CLIP_ROLE)["rich_title"]
    assert 'color:#DCE5ED; font-size:14px; font-weight:700">clean extraction</span>' in rich_title
    assert 'color:#E37BA8; font-size:13px; font-weight:600">VAL </span>' in rich_title


def test_lite_slate_working_title_uses_window_palette_after_refresh(browse, monkeypatch):
    assert browse.set_lite_fields(browse.browse_id, mainline="Clean extraction")
    monkeypatch.setitem(COLORS, "text_primary", "#334455")
    browse.set_theme("dark", persist=False)

    working_title = browse.browse.working_title.text()
    assert 'color:#DCE5ED; font-size:16px; font-weight:700">clean extraction</span>' in working_title
    assert 'color:#E37BA8; font-size:13px; font-weight:600">VAL_</span>' in working_title


def test_verdict_history_keeps_selected_clip(browse):
    clip_id = browse.browse_id
    browse.set_lite_fields(clip_id, triage="keep")
    browse.set_lite_fields(clip_id, triage="discard")
    assert browse.catalogue.clip(clip_id)["triage"] == "discard"
    assert browse.browse_id == clip_id
    browse.undo_button.click()
    assert browse.catalogue.clip(clip_id)["triage"] == "keep"
    browse.undo_button.click()
    assert browse.catalogue.clip(clip_id)["triage"] is None
    assert not browse.undo_button.isEnabled()


@pytest.mark.parametrize("browse", ["full"], indirect=True)
def test_full_browse_undo_disabled(browse):
    clip_id = browse.browse_id
    assert not browse.set_lite_fields(clip_id, mainline="New title")
    assert not browse.undo_button.isEnabled()
    assert not browse.redo_button.isEnabled()
    assert browse.catalogue.clip(clip_id)["mainline"] is None


def test_title_keys_and_focus_save(browse):
    page = browse.browse
    clip_id = browse.browse_id
    QTest.keyClick(page.player, Qt.Key.Key_F2)
    assert page.title_input.hasFocus()
    QTest.keyClicks(page.title_input, "new title")
    QTest.keyClick(page.title_input, Qt.Key.Key_Return)
    assert page.player.hasFocus()
    assert browse.catalogue.clip(clip_id)["mainline"] == "new title"
    assert browse.library.currentItem().data(CLIP_ROLE)["title"] == "VAL new title"
    assert page.title_input.font().pixelSize() == FONT_SIZES["inline_title"] == 15
    assert page.title_input.font().weight() == page.working_title.font().weight()

    QTest.keyClick(page.player, Qt.Key.Key_Return)
    assert page.title_input.hasFocus()
    QTest.keyClicks(page.title_input, " cancelled")
    QTest.keyClick(page.title_input, Qt.Key.Key_Escape)
    assert page.player.hasFocus()
    assert page.title_input.text() == "new title"
    assert browse.catalogue.clip(clip_id)["mainline"] == "new title"

    page.title_input.setFocus()
    QTest.keyClicks(page.title_input, " saved on blur")
    page.player.setFocus()
    assert browse.catalogue.clip(clip_id)["mainline"] == "new title saved on blur"


def test_title_pencil_focuses_at_end(browse):
    page = browse.browse
    title = page.title_input
    browse.set_lite_fields(browse.browse_id, mainline="Park operator loadout")
    page.player.setFocus()
    title.setCursorPosition(0)

    assert title.pencil.isVisible()
    assert title.pencil.focusPolicy() == Qt.FocusPolicy.NoFocus
    QTest.mouseClick(title.pencil, Qt.MouseButton.LeftButton)
    assert title.hasFocus()
    assert title.cursorPosition() == len(title.text())
    assert title.pencil.isHidden()
    page.player.setFocus()
    assert title.pencil.isVisible()


def test_title_pencil_follows_placeholder_and_pins_for_long_title(browse):
    page = browse.browse
    title = page.title_input
    page.player.setFocus()
    assert not title.text()
    text_start = title.pencil.x() - title.fontMetrics().horizontalAdvance(title.placeholderText()) - 6

    title.setText("Park")
    assert title.pencil.x() == text_start + title.fontMetrics().horizontalAdvance("Park") + 6

    title.setText("Long title " * 100)
    assert title.rect().contains(title.pencil.geometry())
    right_inset = title.width() - title.pencil.x() - title.pencil.width()
    assert right_inset == text_start
    assert title.textMargins().right() >= title.pencil.width() + 6


def test_verdict_keys_and_buttons(browse, application):
    page = browse.browse
    clip_id = browse.browse_id
    assert page.verdict_buttons[None].isChecked()
    page.title_input.setFocus()
    QTest.keyClicks(page.title_input, "kdu")
    assert page.title_input.text() == "kdu"
    assert page.clip["triage"] is None
    QTest.keyClick(page.title_input, Qt.Key.Key_Escape)

    QTest.keyClick(page.player, Qt.Key.Key_K)
    assert page.verdict_buttons["keep"].isChecked()
    assert browse.library.currentItem().data(CLIP_ROLE)["verdict_glyph"] == "star"
    QTest.keyClick(page.player, Qt.Key.Key_K)
    repeated = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_D, Qt.KeyboardModifier.NoModifier, "d", True)
    application.sendEvent(page.player, repeated)
    assert page.clip["triage"] == "keep"
    QTest.keyClick(page.player, Qt.Key.Key_D)
    assert page.verdict_buttons["discard"].isChecked()
    assert not page.verdict_buttons["keep"].isChecked()
    assert page.clip["triage"] == "discard"
    assert browse.browse_id == clip_id
    assert browse.library.currentItem().data(Qt.ItemDataRole.UserRole) == clip_id
    assert browse.library.currentItem().data(CLIP_ROLE)["verdict_glyph"] == "trash-2"
    page.verdict_buttons["discard"].click()
    assert page.clip["triage"] == "discard"
    QTest.keyClick(page.player, Qt.Key.Key_U)
    assert page.clip["triage"] is None
    assert page.verdict_buttons[None].isChecked()
    assert browse.library.currentItem().data(CLIP_ROLE)["verdict_glyph"] == "dot"
    QTest.keyClick(page.player, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert page.verdict_buttons["discard"].isChecked()
    browse.undo_button.click()
    assert page.verdict_buttons["keep"].isChecked()
    browse.undo_button.click()
    assert page.verdict_buttons[None].isChecked()
    assert not browse.undo_button.isEnabled()

    page.verdict_buttons["keep"].click()
    assert page.clip["triage"] == "keep"
    page.verdict_buttons[None].click()
    assert page.clip["triage"] is None


def select_other_clip(browse):
    item = next(
        browse.library.item(row) for row in range(browse.library.count())
        if browse.library.item(row).data(Qt.ItemDataRole.UserRole) != browse.browse_id
    )
    browse.library.setCurrentItem(item)


def test_share_name_follows_live_title_and_requires_a_name(browse):
    page = browse.browse
    page.destination.setText(str(Path(page.clip["source_path"]).parent))
    assert not page.share_button.isEnabled()
    assert page.share_button.toolTip() == "Add a title or rename"
    page.title_input.setFocus()
    QTest.keyClicks(page.title_input, "  first title  ")
    assert page.effective_share_name() == "first title"
    assert page.share_name_label.accessibleName() == "first title.mp4"
    assert page.share_button.isEnabled()
    assert browse.catalogue.clip(browse.browse_id)["mainline"] is None
    QTest.keyClick(page.title_input, Qt.Key.Key_Escape)
    assert not page.share_button.isEnabled()


def test_share_rename_open_during_clip_change_is_discarded(browse):
    page = browse.browse
    browse.set_lite_fields(browse.browse_id, mainline="first title")
    page.set_share_expanded(True)
    page.share_rename_button.click()
    QTest.keyClicks(page.share_rename_input, "pending name")
    assert page.share_rename_input.hasFocus()
    select_other_clip(browse)
    assert page.share_rename_input.isHidden()
    assert page.share_override == ""
    browse.set_lite_fields(browse.browse_id, mainline="other title")
    assert page.effective_share_name() == "other title"


def test_share_rename_is_local_to_the_clip(browse):
    page = browse.browse
    first = browse.browse_id
    browse.set_lite_fields(first, mainline="first title")
    page.set_share_expanded(True)
    page.share_rename_button.click()
    assert page.share_rename_input.selectedText() == "first title"
    QTest.keyClicks(page.share_rename_input, "  custom kdu  ")
    QTest.keyClick(page.share_rename_input, Qt.Key.Key_Return)
    assert page.effective_share_name() == "custom kdu"
    assert page.share_reset_button.isVisible()
    assert page.clip["triage"] is None
    browse.set_lite_fields(first, mainline="updated title")
    assert page.effective_share_name() == "custom kdu"
    page.share_rename_button.click()
    QTest.keyClicks(page.share_rename_input, "cancelled")
    QTest.keyClick(page.share_rename_input, Qt.Key.Key_Escape)
    assert page.effective_share_name() == "custom kdu"
    assert page.share_rename_input.isHidden()
    assert browse.catalogue.clip(first)["mainline"] == "updated title"
    select_other_clip(browse)
    assert page.effective_share_name() == ""
    browse.set_lite_fields(browse.browse_id, mainline="other title")
    assert page.effective_share_name() == "other title"
    assert not page.share_reset_button.isVisible()


def test_share_rename_focus_out_and_reset(browse):
    page = browse.browse
    browse.set_lite_fields(browse.browse_id, mainline="clip title")
    page.set_share_expanded(True)
    page.share_rename_button.click()
    QTest.keyClicks(page.share_rename_input, "override")
    page.player.setFocus()
    assert page.effective_share_name() == "override"
    assert page.share_rename_input.isHidden()
    page.share_reset_button.click()
    assert page.effective_share_name() == "clip title"
    for value in ("clip title", ""):
        page.share_rename_button.click()
        page.share_rename_input.setText(value)
        QTest.keyClick(page.share_rename_input, Qt.Key.Key_Return)
        assert page.effective_share_name() == "clip title"
        assert not page.share_reset_button.isVisible()


def test_share_bar_row_toggles_and_remembers(browse):
    page = browse.browse
    assert not page.share_expanded
    assert page.filename.isVisible() and page.verdict_switch.isVisible()
    QTest.mouseClick(page.share_button, Qt.MouseButton.LeftButton)
    assert not page.share_expanded  # Disabled Share does not open the panel.
    QTest.mouseClick(page.share_header.range_label, Qt.MouseButton.LeftButton)
    assert page.share_expanded and page.share_body.isVisible()
    assert page.filename.isHidden() and page.verdict_switch.isHidden()
    assert page.title_input.isVisible()
    select_other_clip(browse)
    assert page.share_expanded and page.filename.isHidden()
    browse.panel("Home")
    browse.panel("Browse")
    assert page.share_expanded and page.share_body.isVisible()
    QTest.mouseClick(page.share_header, Qt.MouseButton.LeftButton)
    assert not page.share_expanded
    assert page.filename.isVisible() and page.verdict_switch.isVisible()


def test_share_hdr_flag_refresh_and_fold(browse):
    page = browse.browse
    flag = page.hdr_flag
    source = page.clip["source_path"]
    browse.media_info.pop(source, None)
    page.update_share()
    assert flag.isHidden() and page.color_summary.isHidden()

    browse.remember_media([{"path": source, "hdr": False}])
    assert flag.isHidden() and page.color_summary.isHidden()
    browse.remember_media([{"path": source, "hdr": True}])
    assert flag.isVisible() and not page.color_summary.isHidden()
    assert flag.accessibleName() == "HDR → SDR"
    assert flag.focusPolicy() == Qt.FocusPolicy.NoFocus
    assert flag.toolTip() == flag.accessibleDescription() == page.color_summary.text()

    browse.settings["hdr_sdr_mapping"] = "hable"
    browse.refresh_video_preferences()
    assert "Hable" in flag.toolTip()
    assert flag.toolTip() == flag.accessibleDescription() == page.color_summary.text()

    page.set_share_expanded(True)
    QTest.mouseClick(flag, Qt.MouseButton.LeftButton)
    assert not page.share_body.isVisible()
    assert flag.isVisible()
    browse.remember_media([{"path": source, "hdr": False}])
    assert flag.isHidden() and page.color_summary.isHidden()


def test_share_bar_chevron_keyboard(browse):
    page = browse.browse
    page.verdict_buttons["discard"].setFocus()
    QTest.keyClick(page.verdict_buttons["discard"], Qt.Key.Key_Tab)
    assert page.share_header.chevron.hasFocus()
    assert page.share_header.chevron.accessibleName() == "Show share options"
    QTest.keyClick(page.share_header.chevron, Qt.Key.Key_Space)
    assert page.share_expanded
    assert page.share_header.chevron.accessibleName() == "Hide share options"
    QTest.keyClick(page.share_header.chevron, Qt.Key.Key_Return)
    assert not page.share_expanded


def test_share_bar_range_summary(browse, monkeypatch):
    page = browse.browse
    monkeypatch.setattr(page.player.media, "duration", lambda: 120_000)
    page.in_ms, page.out_ms = 2_400, 62_900
    page.refresh_range(default=True)
    assert page.share_header.range_label.text() == "Selected range · 00:02–01:02"
    page.mode.setCurrentIndex(0)
    assert page.share_header.range_label.text() == "Whole clip"


def test_share_bar_paints_folder_and_filename_on_one_baseline(browse, monkeypatch):
    page = browse.browse
    summary = page.share_header.summary
    summary.set_summary("Clips", "loadout")
    painter = Mock()
    monkeypatch.setattr("dfsorter.browse_share.QPainter", lambda widget: painter)
    summary.paintEvent(None)

    runs = [call.args for call in painter.drawText.call_args_list]
    assert [text for _, text in runs] == ["Clips", "  ·  ", "loadout", ".mp4"]
    assert all(isinstance(point, QPoint) for point, _ in runs)
    header = page.share_header

    def text_baseline(label):
        metrics = label.fontMetrics()
        area = label.contentsRect()
        return label.y() + area.y() + (area.height() - metrics.height()) // 2 + metrics.ascent()

    baseline = text_baseline(header.range_label)
    assert abs(text_baseline(header.heading) - baseline) <= 1
    assert abs(text_baseline(header.arrow) - baseline) <= 1
    assert all(abs(point.y() + summary.y() - baseline) <= 1 for point, _ in runs)
    center = baseline + header.heading.fontMetrics().tightBoundingRect(header.heading.text()).center().y()
    for control in (header.heading_icon, header.share_button, header.chevron):
        assert abs(control.geometry().center().y() - center) <= 1
    assert painter.setFont.call_args_list[2].args == (summary.name_font,)

    painter.reset_mock()
    summary.set_summary("Clips", "")
    summary.paintEvent(None)
    assert painter.drawText.call_args_list[2].args[1] == "No title"
    assert painter.setFont.call_args_list[2].args == (summary.font(),)
    assert painter.setPen.call_args_list[2] == painter.setPen.call_args_list[1]


def test_share_form_label_column_fits_widest_label(browse, application):
    page = browse.browse
    page.set_share_expanded(True)
    application.processEvents()
    form = page.share_body.layout().itemAt(0).layout()
    label_widths = [form.itemAtPosition(row, 0).widget().sizeHint().width() for row in range(3)]
    label_cell = form.cellRect(0, 0)
    control_cell = form.cellRect(0, 1)
    assert label_cell.width() == max(label_widths) < 84
    assert control_cell.left() - (label_cell.right() + 1) == 12
    assert form.itemAtPosition(1, 1).layout().spacing() == 8


def test_share_bar_keeps_last_folder_segment_before_eliding_name(browse):
    page = browse.browse
    summary = page.share_header.summary
    title = "Park operator loadout and squad extraction from the east warehouse"
    browse.set_lite_fields(browse.browse_id, mainline=title)
    page.destination.setText(r"E:\Library\Recordings\2026\Highlights\Export\Queue\Final clips")
    summary.resize(240, summary.height())

    folder, _, name, suffix = summary.visible_text()
    assert folder == r"…\Final clips"
    assert name.endswith("…") and title.startswith(name[:-1])
    assert suffix == ".mp4"

    page.destination.setText(r"E:\Library\Recordings\Final clips and highlights from the east warehouse")
    folder, _, name, suffix = summary.visible_text()
    assert folder.startswith(r"…\Final clips") and folder.endswith("…")
    assert name.endswith("…") and suffix == ".mp4"


@pytest.mark.parametrize("expanded", [False, True], ids=["folded", "expanded"])
def test_share_bar_submission(browse, monkeypatch, expanded):
    page = browse.browse
    page.set_share_expanded(expanded)
    page.destination.setText(str(Path(page.clip["source_path"]).parent))
    submissions = []
    encodes = []
    monkeypatch.setattr(browse.activities, "submit", lambda *args, **kwargs: submissions.append((args, kwargs)))
    monkeypatch.setattr("dfsorter.browse.share_clip", lambda *args, **kwargs: encodes.append((args, kwargs)))
    page.title_input.setFocus()
    QTest.keyClicks(page.title_input, "edited title")
    assert page.title_input.isModified()
    if expanded:
        page.share_override = "share only"
    if expanded:
        page.share_button.setFocus()
        QTest.keyClick(page.share_button, Qt.Key.Key_Return)
    else:
        page.share_button.click()
    assert not page.share_expanded
    assert browse.catalogue.clip(browse.browse_id)["mainline"] == "edited title"
    expected_name = "share only" if expanded else "edited title"
    [(args, job)] = submissions
    assert job["subtitle"] == f"{expected_name}.mp4"
    args[2](lambda: False, lambda *_: None)
    assert encodes[0][1]["custom"] == expected_name


@pytest.mark.parametrize("browse", ["lite", "full"], indirect=True)
def test_filter_labels_and_defaults(browse):
    labels = ("Unsorted", "Keep", "Delete later") if browse.lite else ("Pending", "Keep", "Discard")
    for clip_filter in (browse.browse_filter_buttons[0], browse.shared_filter_buttons[0]):
        assert [action.text() for action in clip_filter.menu().actions() if not action.isSeparator()] == [
            "All clips", *labels,
        ]
        assert clip_filter.selected_values() == {None, "keep"}
        assert clip_filter.text() == f"Clips: {labels[0].lower()}, keep"
        clip_filter.set_selected_values({"discard"})
        assert clip_filter.text() == f"Clips: {labels[2].lower()}"
    assert browse.search.placeholderText() == (
        "Search clips" if browse.lite else "Search or game:VAL agent:Jett kill:>=4"
    )


def test_lite_card_verdict_glyphs(browse):
    item = browse.library.currentItem()
    assert item.data(CLIP_ROLE)["verdict_glyph"] == "dot"
    for verdict, glyph in [("keep", "star"), ("discard", "trash-2")]:
        browse.set_lite_fields(browse.browse_id, triage=verdict)
        assert browse.library.currentItem().data(CLIP_ROLE)["verdict_glyph"] == glyph


@pytest.mark.parametrize("browse", ["lite", "full"], indirect=True)
@pytest.mark.parametrize("assigned", [True, False], ids=["project-member", "no-project"])
def test_home_opens_clip_by_widening_browse_filters(browse, assigned):
    catalogue = browse.catalogue
    target = browse.browse_id
    catalogue.patch(target, {"triage": "discard"})
    unrelated = catalogue.save_project("Unrelated")
    selected_project = catalogue.save_project("Target")
    if assigned:
        catalogue.batch_membership(selected_project, [target], True)
    browse.panel("Home")
    browse.refresh_references()
    browse.shared_filter_buttons[0].set_selected_values({"discard"})
    clips, games, *project_filters = browse.browse_filter_buttons
    games.set_selected_values({""})
    if browse.lite:
        assert len(browse.shared_filter_buttons) == len(browse.browse_filter_buttons) == 2
        assert browse.project_filter is None
    else:
        (projects,) = project_filters
        projects.set_selected_values({unrelated})
    item = browse.library.item(0)
    assert item.data(Qt.ItemDataRole.UserRole) == target
    browse.browse_library_clip(item)
    assert browse.current_panel == "Browse"
    assert browse.browse_id == target
    assert browse.library.currentItem().data(Qt.ItemDataRole.UserRole) == target
    assert clips.selected_values() == {None, "keep", "discard"}
    assert games.selected_values() == {"", "VALORANT"}
    if browse.lite:
        assert browse.project_filter is None
    else:
        assert projects.selected_values() == {unrelated, selected_project}
        assert projects.all_selected() is not assigned
    assert browse.notifications.messages[0][1] == "Filters widened to show this clip"


@pytest.fixture
def synchronous_deletion(browse, monkeypatch):
    monkeypatch.setattr(
        browse, "background", lambda operation, done: done(operation(lambda: False, lambda message: None))
    )


@pytest.mark.skipif(sys.platform != "win32", reason="The recycle operation is available on Windows")
@pytest.mark.parametrize("outcome", ["success", "missing-bin"])
def test_lite_immediate_recycle(browse, synchronous_deletion, monkeypatch, outcome):
    clip_id = browse.browse_id
    source = Path(browse.browse.clip["source_path"])
    shell_calls = []

    def recycle(path):
        shell_calls.append(path)
        if outcome == "missing-bin":
            raise OSError("No Recycle Bin on this drive")
        path.unlink()

    def confirm(parent, title, text, buttons, default):
        assert title == "Move to Recycle Bin…"
        assert "Move this video to the Recycle Bin?" in text
        return QMessageBox.StandardButton.Yes

    monkeypatch.setattr("dfsorter.deletion._shell_recycle", recycle)
    monkeypatch.setattr(QMessageBox, "warning", confirm)
    browse.browse.recycle_action.trigger()
    assert shell_calls == [source]
    assert browse.catalogue.clip(clip_id)["clip_id"] == clip_id
    if outcome == "success":
        assert not source.exists()
        assert clip_id in browse.catalogue.hidden_deleted_ids()
        assert not browse.source_available(str(source))
        assert browse.notifications.messages[0][1] == "Moved to Recycle Bin"
    else:
        assert source.exists()
        assert clip_id not in browse.catalogue.hidden_deleted_ids()
        assert any(
            "No Recycle Bin on this drive" in problem.title
            for problem in browse.notifications.problems.values()
        )


def test_lite_recycle_menu_availability(browse, monkeypatch):
    page = browse.browse
    menu = page.clip_actions.menu()
    assert menu.actions() == [page.recycle_action]
    menu.aboutToShow.emit()
    assert page.recycle_action.isEnabled()
    monkeypatch.setattr(browse.activities, "busy", lambda: True)
    menu.aboutToShow.emit()
    assert not page.recycle_action.isEnabled()
    monkeypatch.setattr(browse.activities, "busy", lambda: False)
    Path(page.clip["source_path"]).unlink()
    menu.aboutToShow.emit()
    assert not page.recycle_action.isEnabled()


@pytest.mark.skipif(sys.platform != "win32", reason="The recycle operation is available on Windows")
def test_changed_signature_is_skipped_before_recycling(browse, monkeypatch):
    clip_id = browse.browse_id
    source = Path(browse.browse.clip["source_path"])
    candidates = preview(browse.catalogue, clip_id=clip_id)
    source.write_bytes(b"changed")
    monkeypatch.setattr("dfsorter.deletion._shell_recycle", lambda path: pytest.fail("Unexpected Shell call"))
    assert "File changed since preview" in delete_reviewed(
        browse.catalogue, candidates, remove=recycle_original, require_discard=False
    )[0][1]
    with pytest.raises(ValueError, match="File changed since preview"):
        recycle_original(source, candidates[0].signature)
    assert source.read_bytes() == b"changed"


@pytest.mark.skipif(sys.platform != "win32", reason="The recycle operation is available on Windows")
def test_lite_delete_marked_footer_preview_and_result(browse, synchronous_deletion, application, monkeypatch):
    page = browse.browse
    footer = browse.browse_deletion_footer
    action = next(action for action in browse.settings_menu.actions() if action.text() == "Delete marked clips…")
    assert action.isEnabled()
    assert not footer.isVisible()
    QTest.keyClick(page.player, Qt.Key.Key_D)
    assert footer.isVisible()
    assert browse.browse_deletion_count.text() == "1 marked for deletion"
    QTest.keyClick(page.player, Qt.Key.Key_K)
    assert not footer.isVisible()
    QTest.keyClick(page.player, Qt.Key.Key_D)
    marked = {Path(page.clip["source_path"])}
    second = next(clip for clip in browse.catalogue.clips() if clip["clip_id"] != browse.browse_id)
    browse.catalogue.patch(second["clip_id"], {"triage": "discard"})
    browse.refresh_library()
    marked.add(Path(second["source_path"]))
    assert browse.browse_deletion_count.text() == "2 marked for deletion"

    def confirm(dialog):
        assert dialog.delete_button.text() == "Move 2 files to Recycle Bin"
        assert any(label.text() == "Space is freed when the Recycle Bin is emptied."
                   for label in dialog.findChildren(QLabel))
        assert {Path(candidate.path) for candidate in dialog.candidates} == marked
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(DeletionDialog, "exec", confirm)
    monkeypatch.setattr(QDialog, "exec", lambda dialog: QDialog.DialogCode.Accepted)
    monkeypatch.setattr("dfsorter.deletion._shell_recycle", Path.unlink)
    footer.findChild(QPushButton).click()
    application.processEvents()
    assert all(not path.exists() for path in marked)
    assert not footer.isVisible()
    assert len(browse.catalogue.hidden_deleted_ids()) == 2


@pytest.mark.parametrize("browse", ["full"], indirect=True)
def test_full_browse_uses_permanent_delete(browse, synchronous_deletion, monkeypatch):
    action = next(action for action in browse.settings_menu.actions() if action.text() == "Delete discarded originals…")
    assert not action.isEnabled()
    assert not hasattr(browse, "browse_deletion_footer")
    source = browse.browse.clip["source_path"]
    calls = []

    def permanent(path, expected):
        calls.append((path, expected))
        Path(path).unlink()

    monkeypatch.setattr("dfsorter.browse.delete_original", permanent)
    monkeypatch.setattr("dfsorter.deletion._shell_recycle", lambda path: pytest.fail("Unexpected Shell call"))
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: QMessageBox.StandardButton.Yes)
    browse.browse.delete_button.click()
    assert calls[0][0] == source
    assert len(calls) == 1
    assert not Path(source).exists()


def test_lite_folder_mapping_new_game_uses_driver_profiles(browse, monkeypatch):
    monkeypatch.setattr("dfsorter.nvidia_profiles.driver_profile_index", lambda: {
        "zulu": "Zulu Hero", "beta": "beta Player", "alpha": "Alpha Sky",
    })
    clip = browse.browse.clip
    folder = Path(clip["source_path"]).parent
    preview_dialog = FolderPreviewDialog(
        str(folder), [clip], browse.registry.games, browse, registry=browse.registry, lite=True
    )
    mapping = preview_dialog.mapping
    combo, = mapping.combos

    def select_name(dialog):
        assert [dialog.profile_list.item(row).text() for row in range(dialog.profile_list.count())] == [
            "Alpha Sky", "beta Player", "Zulu Hero",
        ]
        assert dialog.name.isReadOnly()
        assert not dialog.create.isEnabled()
        dialog.profile_search.setText("PlAy")
        assert dialog.profile_list.count() == 1
        assert not dialog.create.isEnabled()
        dialog.profile_list.setCurrentRow(0)
        assert dialog.name.text() == "beta Player"
        assert dialog.code.text() == "BP"
        assert dialog.create.isEnabled()
        QTest.keyClicks(dialog.name, "changed")
        assert dialog.name.text() == "beta Player"
        dialog.code.setText("BET")
        assert dialog.create.isEnabled()
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(NewFolderGameDialog, "exec", select_name)
    combo.activated.emit(combo.findText("New game…"))
    assert mapping.new_games == [{"game_id": "beta_player", "name": "beta Player", "code": "BET"}]
    assert list(mapping.rules.values()) == ["beta Player"]


@pytest.mark.parametrize("browse, profiles", [("lite", {}), ("full", {"alpha": "Alpha Sky"})], indirect=["browse"])
def test_folder_game_free_text_without_profiles_or_in_full(browse, monkeypatch, profiles):
    monkeypatch.setattr("dfsorter.nvidia_profiles.driver_profile_index", lambda: profiles)
    dialog = NewFolderGameDialog("Example folder", browse.registry, [], browse, lite=browse.lite)
    assert not hasattr(dialog, "profile_search")
    assert not dialog.name.isReadOnly()
    assert dialog.name.text() == "Example folder"
    assert dialog.code.text() == "EF"
    dialog.name.setText("Custom game")
    assert dialog.create.isEnabled()
    assert dialog.candidate()["name"] == "Custom game"


def test_share_picture_memory_and_late_result(browse, monkeypatch, application):
    from dfsorter.share_picture import NO_BARS, ORIGINAL, STRETCHED, Crop, Picture

    page = browse.browse
    tag = page.picture_tag
    worker = browse.picture_worker
    monkeypatch.setattr(worker, "request", lambda *_: None)
    source = page.clip.copy()
    barred = Picture.from_video(
        {"width": 1920, "height": 1080}, [Crop(1440, 1080, 240, 0)] * 5,
    )
    narrow = Picture.from_video({"width": 1440, "height": 1080}, [])
    tag.load(source)
    assert tag.isHidden()
    worker.ready.emit(tag.ticket, narrow)
    assert tag.choice == ORIGINAL and "1440×1080" in tag.text()
    assert tag.isVisible()

    QTest.mouseClick(tag, Qt.MouseButton.LeftButton)
    menu = application.activePopupWidget()
    assert menu is not None
    assert [item.isChecked() for item in menu.actions()] == [True, False]
    menu.actions()[1].trigger()
    menu.close()
    assert not page.share_expanded
    assert tag.choice == STRETCHED and "1920×1080" in tag.text()
    assert browse.settings["share_stretch_games"] == ["VALORANT"]

    tag.load(source)
    stale = tag.ticket
    tag.load(dict(source, game="Other"))
    worker.ready.emit(stale, barred)
    assert tag.isHidden()
    worker.ready.emit(tag.ticket, barred)
    assert tag.choice == NO_BARS

    tag.load(source)
    worker.ready.emit(tag.ticket, barred)
    assert tag.choice == STRETCHED
    tag.choose(ORIGINAL)
    assert browse.settings["share_stretch_games"] == []
    tag.load(source)
    worker.ready.emit(tag.ticket, barred)
    assert tag.choice == NO_BARS


def test_share_picture_submission_before_result(browse, monkeypatch, tmp_path):
    from dfsorter.share_picture import ORIGINAL, STRETCHED, Picture, PictureRequest

    page = browse.browse
    tag = page.picture_tag
    monkeypatch.setattr(browse.picture_worker, "request", lambda *_: None)
    tag.load(page.clip)
    browse.settings["share_stretch_games"] = ["VALORANT"]
    page.share_override = "pending"
    page.destination.setText(str(tmp_path))
    jobs = []
    encoded = []
    monkeypatch.setattr(browse.activities, "submit", lambda *args, **kwargs: jobs.append(args[2]))
    monkeypatch.setattr("dfsorter.browse.share_clip", lambda *args, **kwargs: encoded.append(kwargs))
    page.share()
    narrow = Picture.from_video({"width": 1440, "height": 1080}, [])
    browse.picture_worker.ready.emit(tag.ticket, narrow)
    assert tag.choice == STRETCHED
    tag.choose(ORIGINAL)
    jobs[0](lambda: False, lambda *_: None)
    assert encoded[0]["picture_request"] == PictureRequest(remember_stretch=True)


def test_share_picture_range_compacts_only_as_needed(browse, monkeypatch):
    from dfsorter.share_picture import STRETCHED, Picture

    page = browse.browse
    header = page.share_header
    tag = page.picture_tag
    monkeypatch.setattr(page.player.media, "duration", lambda: 2000)
    page.in_ms, page.out_ms = 200, 1800
    page.refresh_range(default=True)
    header.summary.set_summary("Recordings/Long folder name/Shares", "a longer filename")
    full_range = "Selected range · 00:00–00:01"
    assert header.range_label.text() == full_range

    def layout_at(width):
        header.setFixedWidth(width)
        header.layout().activate()

    picture = Picture.from_video({"width": 1440, "height": 1080}, [])
    tag.picture = picture
    tag.choice = STRETCHED
    tag.refresh()
    layout_at(1000)
    assert tag.show_size
    assert not header.arrow.isHidden()
    assert header.range_label.text() == full_range

    # Test a width with room for the choice but no dimensions or folder/filename.
    row = header.layout()
    margins = row.contentsMargins()
    fixed = (header.heading_icon, header.heading, header.arrow, header.share_button, header.chevron)
    controls = sum(widget.sizeHint().width() for widget in fixed)
    controls += margins.left() + margins.right() + 7 * row.spacing()
    limit = controls + header.range_label.sizeHint().width() + tag.label_width(include_size=False)
    layout_at(limit)
    assert not tag.show_size
    assert header.range_label.text() == full_range
    assert header.arrow.isHidden()
    assert header.summary.isHidden()
    assert tag.width() >= tag.label_width(include_size=False)

    # An even tighter width leaves room for the choice after compacting the range.
    narrow = limit - 55
    layout_at(narrow)
    assert not tag.show_size
    assert header.range_label.text() == "00:00–00:01"
    assert header.range_label.accessibleName() == full_range
    assert header.range_label.toolTip() == full_range
    assert tag.width() >= tag.label_width(include_size=False)

    layout_at(limit)
    assert header.range_label.text() == full_range
    assert not tag.show_size
    layout_at(1000)
    assert tag.show_size
    assert not header.arrow.isHidden()
    assert not header.range_label.toolTip()
    assert not header.summary.isHidden()

    tag.picture = None
    tag.refresh()
    layout_at(narrow)
    assert header.range_label.text() == full_range
    assert not header.arrow.isHidden()

    flag = page.hdr_flag
    flag.set_summary("HDR treatment")
    flag_room = flag.label_width(flag.LABEL) + row.spacing()
    short_room = flag.label_width("SDR") + row.spacing()
    range_width = header.range_label.fontMetrics().horizontalAdvance(full_range)
    time_width = header.range_label.fontMetrics().horizontalAdvance(header.time_span)
    alone_limit = controls - row.spacing()
    layout_at(alone_limit + range_width + flag_room)
    assert header.range_label.text() == full_range
    assert flag.text() == flag.LABEL
    layout_at(alone_limit + time_width + flag_room)
    assert header.range_label.text() == header.time_span
    assert flag.text() == flag.LABEL
    layout_at(alone_limit + time_width + short_room)
    assert flag.text() == "SDR"
    assert flag.accessibleName() == flag.LABEL
    layout_at(1000)
    assert flag.text() == flag.LABEL
    assert header.range_label.text() == full_range

    tag.picture = picture
    tag.refresh()
    both_limit = limit + flag_room
    layout_at(both_limit)
    assert not tag.show_size
    assert flag.text() == flag.LABEL
    assert header.range_label.text() == full_range
    both_compact = both_limit - range_width + time_width
    layout_at(both_compact)
    assert header.range_label.text() == header.time_span
    assert flag.text() == flag.LABEL
    both_short = both_compact - flag_room + short_room
    layout_at(both_short)
    assert flag.text() == "SDR"
    layout_at(both_short - header.arrow.sizeHint().width() - row.spacing() - 8)
    assert tag.width() < tag.label_width(include_size=False)
    assert tag.choice_label(STRETCHED) in tag.toolTip()
    assert not tag.geometry().intersects(flag.geometry())
    layout_at(both_compact)
    assert flag.text() == flag.LABEL
    assert tag.width() >= tag.label_width(include_size=False)
    layout_at(both_limit)
    assert header.range_label.text() == full_range
    layout_at(1000)
    assert tag.show_size
    assert not header.arrow.isHidden()


@pytest.mark.parametrize("browse", ["lite", "full"], indirect=True)
def test_share_picture_same_clip_updates_game(browse, monkeypatch):
    from dfsorter.share_picture import ORIGINAL, STRETCHED, Picture, PictureRequest

    page = browse.browse
    tag = page.picture_tag
    clip = {**page.clip, "game": "VALORANT"}
    reassigned = {**clip, "game": "Apex Legends"}
    monkeypatch.setattr(page.player, "loaded_clip", clip)
    monkeypatch.setattr(
        browse.picture_worker, "request", lambda *_: pytest.fail("Clip was inspected again")
    )
    browse.settings["share_stretch_games"] = ["Apex Legends"]
    pending = object()
    tag.ticket = pending
    page.load(reassigned)
    assert tag.ticket is pending
    assert tag.game == page.clip["game"] == "Apex Legends"
    assert tag.request() == PictureRequest(remember_stretch=True)

    picture = Picture.from_video({"width": 1440, "height": 1080}, [])
    browse.picture_worker.ready.emit(pending, picture)
    assert tag.choice == STRETCHED
    page.load(clip)
    assert tag.choice == ORIGINAL
    assert browse.settings["share_stretch_games"] == ["Apex Legends"]

    tag.choose(ORIGINAL)
    page.load(reassigned)
    assert tag.choice == ORIGINAL
    assert tag.picture is picture
    assert browse.settings["share_stretch_games"] == ["Apex Legends"]
    tag.choose(ORIGINAL)
    assert browse.settings["share_stretch_games"] == []
    tag.choose(STRETCHED)
    assert browse.settings["share_stretch_games"] == ["Apex Legends"]
