import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from test_interface_mode import app_root as app_root
from test_interface_mode import application as application
from test_interface_mode import open_window as open_window

from dfsorter.catalogue import Catalogue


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
