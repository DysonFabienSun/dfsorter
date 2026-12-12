import pytest
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtTest import QTest
from test_interface_mode import app_root as app_root
from test_interface_mode import application as application
from test_interface_mode import open_window as open_window

from dfsorter.catalogue import Catalogue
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
    assert page.title_input.font().pixelSize() == page.working_title.font().pixelSize()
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


def test_verdict_keys_and_buttons(browse, application):
    page = browse.browse
    clip_id = browse.browse_id
    page.title_input.setFocus()
    QTest.keyClicks(page.title_input, "kd")
    assert page.title_input.text() == "kd"
    assert page.clip["triage"] is None
    QTest.keyClick(page.title_input, Qt.Key.Key_Escape)

    QTest.keyClick(page.player, Qt.Key.Key_K)
    assert page.verdict_buttons["keep"].isChecked()
    repeated = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_K, Qt.KeyboardModifier.NoModifier, "k", True)
    application.sendEvent(page.player, repeated)
    assert page.clip["triage"] == "keep"
    QTest.keyClick(page.player, Qt.Key.Key_D)
    assert page.verdict_buttons["discard"].isChecked()
    assert not page.verdict_buttons["keep"].isChecked()
    assert page.clip["triage"] == "discard"
    assert browse.browse_id == clip_id
    assert browse.library.currentItem().data(Qt.ItemDataRole.UserRole) == clip_id
    page.verdict_buttons["discard"].click()
    assert page.clip["triage"] is None


def test_share_title_prefill_preserves_manual_text(browse):
    page = browse.browse
    first = browse.browse_id
    other = next(clip["clip_id"] for clip in browse.catalogue.clips() if clip["clip_id"] != first)
    browse.catalogue.patch(other, {"mainline": "other title"})
    browse.set_lite_fields(first, mainline="first title")
    assert page.custom_title.text() == "first title"
    browse.set_lite_fields(first, mainline="updated title")
    assert page.custom_title.text() == "updated title"
    page.custom_title.selectAll()
    QTest.keyClicks(page.custom_title, "custom kd")
    browse.set_lite_fields(first, mainline="again")
    assert page.custom_title.text() == "custom kd"
    assert page.clip["triage"] is None
    item = next(
        browse.library.item(row) for row in range(browse.library.count())
        if browse.library.item(row).data(Qt.ItemDataRole.UserRole) == other
    )
    browse.library.setCurrentItem(item)
    assert page.custom_title.text() == "custom kd"
    page.custom_title.clear()
    browse.set_lite_fields(other, mainline="new other title")
    assert page.custom_title.text() == "new other title"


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
    clips, games, projects = browse.browse_filter_buttons
    games.set_selected_values({""})
    projects.set_selected_values({unrelated})
    item = browse.library.item(0)
    assert item.data(Qt.ItemDataRole.UserRole) == target
    browse.browse_library_clip(item)
    assert browse.current_panel == "Browse"
    assert browse.browse_id == target
    assert browse.library.currentItem().data(Qt.ItemDataRole.UserRole) == target
    assert clips.selected_values() == {None, "keep", "discard"}
    assert games.selected_values() == {"", "VALORANT"}
    assert projects.selected_values() == {unrelated, selected_project}
    assert projects.all_selected() is not assigned
    assert browse.statusBar().currentMessage() == "Filters widened to show this clip"
