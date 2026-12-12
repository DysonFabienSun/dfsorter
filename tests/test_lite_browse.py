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
