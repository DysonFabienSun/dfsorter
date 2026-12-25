import hashlib
import os
import shutil
import time
from collections import Counter
from datetime import date, datetime
from pathlib import Path

os.environ.setdefault("QT_MEDIA_BACKEND", "ffmpeg")

import PySide6
import pytest
from PySide6.QtCore import QCoreApplication, QPoint, Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QStyleOptionViewItem
from shiboken6 import isValid

from dfsorter import batch_export
from dfsorter.app_paths import ROOT
from dfsorter.batch_export import BatchExportDialog, capture_period, select_clips
from dfsorter.output import prepare_batch_manifest, run_export_manifest
from dfsorter.ui import Window, style_application
from dfsorter.widgets import FOLDER_ROLE

TODAY = date(2026, 12, 26)


def local(*parts):
    return datetime(*parts).astimezone()


def make_clip(path, clip_id="a", game="VALORANT", triage=None, mainline=None):
    return {"clip_id": clip_id, "source_path": str(path), "game": game,
            "triage": triage, "mainline": mainline}


def chosen(clips, times=None, **options):
    options.setdefault("games", None)
    options.setdefault("verdicts", {None, "keep", "discard"})
    options.setdefault("period", None)
    selected, without_time, unavailable = select_clips(
        clips, captured=lambda clip: (times or {}).get(clip["clip_id"]),
        available=lambda clip: clip["clip_id"] != "gone", **options,
    )
    return [clip["clip_id"] for clip in selected], without_time, unavailable


def test_filter_by_game_verdict_and_availability():
    clips = [
        make_clip("a", "a", triage="keep"),
        make_clip("b", "b", game=None),
        make_clip("c", "c", game="Escape from Tarkov", triage="discard"),
        make_clip("gone", "gone"),
    ]
    assert chosen(clips) == (["a", "b", "c"], 0, 1)
    assert chosen(clips, games={"VALORANT"}) == (["a"], 0, 1)
    assert chosen(clips, games={None}) == (["b"], 0, 0)
    assert chosen(clips, verdicts={None, "keep"}) == (["a", "b"], 0, 1)
    assert chosen(clips, games=set()) == ([], 0, 0)


@pytest.mark.parametrize(("preset", "first_day"), [("today", 26), ("week", 20), ("month", None)])
def test_presets_count_back_from_today(preset, first_day):
    start, end = capture_period(preset, today=TODAY)
    assert start == (local(2026, 11, 27) if first_day is None else local(2026, 12, first_day))
    assert end == local(2026, 12, 27)
    clips = [make_clip("x", name) for name in ("before", "first", "last", "after", "unknown")]
    times = {"before": start.replace(microsecond=0) - (local(2026, 1, 1, 0, 1) - local(2026, 1, 1)),
             "first": start, "last": local(2026, 12, 26, 23, 59), "after": end}
    assert chosen(clips, times, period=(start, end)) == (["first", "last"], 1, 0)


def test_all_keeps_clips_without_a_capture_time():
    assert capture_period("all", today=TODAY) is None
    assert chosen([make_clip("a")]) == (["a"], 0, 0)


@pytest.mark.parametrize(("start", "end", "expected"), [
    ("2026-12-20", "2026-12-22", ["midnight", "evening", "late"]),
    ("12-20 18:30", "12-22", ["evening", "late"]),
    ("2026-12-20 18:31", "", ["late", "next"]),
    ("", "2026-12-20 18:30", ["previous", "midnight", "evening"]),
    ("2026-12-20 18:30", "2026-12-20 18:30", ["evening"]),
])
def test_custom_from_and_through_edges(start, end, expected):
    times = {
        "previous": local(2026, 12, 19, 23, 59),
        "midnight": local(2026, 12, 20),
        "evening": local(2026, 12, 20, 18, 30, 59),
        "late": local(2026, 12, 22, 23, 59, 59),
        "next": local(2026, 12, 23),
    }
    clips = [make_clip("x", name) for name in times]
    period = capture_period("custom", start, end, today=TODAY)
    assert chosen(clips, times, period=period)[0] == expected


@pytest.mark.parametrize(("start", "end"), [
    ("2026-13-01", ""), ("20 Dec", ""), ("2026-12-20 24:00", ""), ("", "2026-12-20 18:30 x"),
    ("2026-12-21", "2026-12-20"), ("2026-12-20 18:30", "2026-12-20 18:29"), ("9999-12-31", "9999-12-31"),
])
def test_invalid_custom_dates_are_refused(start, end):
    with pytest.raises(ValueError):
        capture_period("custom", start, end, today=TODAY)


def test_batch_manifest_names_folders_and_missing_sources(tmp_path, registry):
    captures = tmp_path / "captures"
    captures.mkdir()
    paths = {}
    for name in ("2026.12.22 - 20.41.12.06.DVR", "untitled", "no game", "other"):
        paths[name] = captures / f"{name}.mp4"
        paths[name].write_bytes(name.encode())
    clips = [
        make_clip(paths["2026.12.22 - 20.41.12.06.DVR"], "titled", mainline='  Cronen: "Squall" '),
        make_clip(paths["untitled"], "untitled", triage="discard"),
        make_clip(paths["no game"], "no-game", game=None, mainline="Loose clip"),
        make_clip(paths["other"], "other", game="Some: Game"),
        make_clip(captures / "missing.mp4", "missing"),
    ]
    folders = [{"path": str(captures)}]
    destination = tmp_path / "out"
    code = registry.game("VALORANT").code

    def names(**options):
        manifest = prepare_batch_manifest(clips, registry, destination, folders, **options)
        assert manifest["destination"] == str(destination.resolve())
        return {item["clip_id"]: (item["directory"], item["stem"]) for item in manifest["items"]}

    assert names() == {
        "titled": ("VALORANT", "2026.12.22 - 20.41.12.06.DVR"),
        "untitled": ("VALORANT", "untitled"),
        "no-game": ("No game", "no game"),
        "other": ("Some_ Game", "other"),
    }
    assert names(custom_titles=True, by_game=False) == {
        "titled": ("", f"{code}_Cronen_ _Squall_"),
        "untitled": ("", "untitled"),
        "no-game": ("", "Loose clip"),
        "other": ("", "other"),
    }
    assert names(custom_titles=True, game_code=False)["titled"] == ("VALORANT", "Cronen_ _Squall_")
    item = prepare_batch_manifest(clips[:1], registry, destination, folders)["items"][0]
    stat = Path(item["source_path"]).stat()
    assert (item["source_size"], item["source_mtime_ns"], item["completed"]) == (
        stat.st_size, stat.st_mtime_ns, None,
    )
    assert not destination.exists()
    with pytest.raises(ValueError):
        prepare_batch_manifest(clips, registry, captures / "out", folders)


@pytest.fixture(scope="module")
def application():
    QCoreApplication.addLibraryPath(str(Path(PySide6.__file__).parent / "plugins"))
    instance = QApplication.instance() or QApplication([])
    style_application(instance)
    return instance


def start_window(root, application, mode="lite"):
    result = Window(root, settings_state=({"interface_mode": mode, "theme": "dark"}, None))
    result.show()
    application.processEvents()
    return result


@pytest.fixture
def lite(tmp_path, application, close_window):
    root = tmp_path / "app"
    shutil.copytree(ROOT / "configs/shipped", root / "configs/games")
    shutil.copytree(ROOT / "configs/tips", root / "configs/tips")
    result = start_window(root, application)
    yield result
    if isValid(result) and result.isVisible():
        close_window(result, application)


def add_folder(window, tmp_path, name="captures", games=("VALORANT", "VALORANT", "Escape from Tarkov", None)):
    """Add a capture folder of small generated files and return its id and clips."""
    folder = tmp_path / name
    folder.mkdir()
    folder_id = window.catalogue.add_folder(folder)
    found = []
    for number, game in enumerate(games):
        path = folder / f"clip-{number}.mp4"
        path.write_bytes(bytes([number]) * 1000 * (number + 1))
        found.append({"path": str(path), "game": game})
    window.catalogue.ingest(folder_id, found)
    return folder_id, {Path(clip["source_path"]).name: clip for clip in window.catalogue.clips()
                       if Path(clip["source_path"]).parent.name == name}


def test_dialog_counts_and_disabled_states(lite, tmp_path, monkeypatch):
    folder_id, clips = add_folder(lite, tmp_path)
    lite.catalogue.patch(clips["clip-1.mp4"]["clip_id"], {"triage": "discard"})
    dialog = BatchExportDialog(lite, folder_id)
    assert dialog.windowTitle() == "Batch export · captures"
    assert [action.text() for action in dialog.games.game_actions.values()] == [
        "VALORANT (2)", "Escape from Tarkov (1)", "No game (1)",
    ]
    assert dialog.games.text() == "Games (3)"
    assert all(action.isChecked() for action in dialog.games.game_actions.values())
    assert [control.isChecked() for control in dialog.verdicts.values()] == [True, True, False]
    assert dialog.summary.text().startswith("3 clips · ")
    assert not dialog.submit_button.isEnabled()  # No destination yet.
    dialog.destination.setText(str(tmp_path / "out"))
    assert dialog.submit_button.isEnabled()
    dialog.verdicts["discard"].setChecked(True)
    assert dialog.summary.text().startswith("4 clips · ")

    dialog.games.all_action.trigger()
    assert dialog.games.text() == "Games (0)"
    assert dialog.summary.text().startswith("0 clips · ")
    assert not dialog.submit_button.isEnabled()
    dialog.games.game_actions["VALORANT"].trigger()
    assert not dialog.games.all_action.isChecked()
    assert dialog.summary.text().startswith("2 clips · ")
    dialog.games.all_action.trigger()
    assert dialog.games.text() == "Games (3)"

    assert not dialog.custom_row.isVisibleTo(dialog)
    dialog.when["custom"].setChecked(True)
    assert dialog.custom_row.isVisibleTo(dialog)
    dialog.from_input.setText("2026-13-1")
    assert dialog.date_error.isVisibleTo(dialog) and not dialog.submit_button.isEnabled()
    dialog.from_input.setText("2026-12-21")
    dialog.through_input.setText("2026-12-20")
    assert dialog.date_error.text() == "From must not be later than Through."
    assert not dialog.submit_button.isEnabled()

    monkeypatch.setattr(
        lite, "capture_datetime",
        lambda clip: None if clip["clip_id"] == clips["clip-0.mp4"]["clip_id"] else datetime.now().astimezone(),
    )
    Path(clips["clip-2.mp4"]["source_path"]).unlink()
    dialog.read_clips()
    dialog.when["today"].setChecked(True)
    assert not dialog.date_error.isVisibleTo(dialog)
    assert dialog.summary.text().startswith("2 clips · ")
    assert dialog.left_out.text() == (
        "1 clip without a capture time left out\n1 unavailable clip left out"
    )
    dialog.when["all"].setChecked(True)
    assert dialog.left_out.text() == "1 unavailable clip left out"

    monkeypatch.setattr(batch_export, "free_bytes", lambda destination: 10)
    dialog.refresh()
    assert dialog.space_warning.isVisibleTo(dialog) and not dialog.submit_button.isEnabled()
    dialog.deleteLater()


def test_dialog_preview_submit_and_remembered_settings(lite, tmp_path, monkeypatch):
    folder_id, clips = add_folder(lite, tmp_path)
    lite.catalogue.patch(clips["clip-1.mp4"]["clip_id"], {"mainline": "Last Round"})
    lite.settings["export_folder"] = str(tmp_path / "full-default")
    started = []
    monkeypatch.setattr(lite, "add_export_job", lambda job_id, label: started.append((job_id, label)))
    dialog = BatchExportDialog(lite, folder_id)
    code = lite.registry.game("VALORANT").code
    assert dialog.destination.text() == str(tmp_path / "full-default")
    assert not dialog.custom_titles.isChecked() and not dialog.game_code.isEnabled()
    assert dialog.game_code.text() == f"Game code [{code}]"
    assert dialog.preview.text() == "clip-1.mp4"
    dialog.custom_titles.setChecked(True)
    assert dialog.game_code.isEnabled()
    assert dialog.preview.text() == f"{code}_Last Round.mp4"
    assert dialog.preview.spans == [(len(code) + 1, len("Last Round"))]
    dialog.game_code.setChecked(False)
    assert dialog.preview.text() == "Last Round.mp4"

    dialog.destination.setText(str(tmp_path / "captures" / "inside"))
    dialog.submit()
    assert "outside" in dialog.error.text() and not lite.catalogue.export_jobs()
    assert "batch_export" not in lite.settings

    destination = str(tmp_path / "out")
    dialog.destination.setText(destination)
    dialog.layouts[False].setChecked(True)
    dialog.verdicts["keep"].setChecked(False)
    dialog.submit()
    job, = lite.catalogue.export_jobs()
    assert started == [(job["job_id"], "Export · captures")]
    assert job["status"] == "Queued" and job["manifest"]["project_name"] == "captures"
    assert {item["stem"] for item in job["manifest"]["items"]} == {
        "clip-0", "Last Round", "clip-2", "clip-3",
    }
    assert {item["directory"] for item in job["manifest"]["items"]} == {""}
    assert lite.settings["batch_export"] == {
        "destination": destination, "custom_titles": True, "game_code": False, "by_game": False,
    }
    assert lite.settings["export_folder"] == str(tmp_path / "full-default")
    assert lite.catalogue.clip(clips["clip-1.mp4"]["clip_id"])["triage"] is None

    reopened = BatchExportDialog(lite, folder_id)
    assert reopened.destination.text() == destination
    assert reopened.custom_titles.isChecked() and not reopened.game_code.isChecked()
    assert reopened.layouts[False].isChecked()
    assert reopened.verdicts["keep"].isChecked() and reopened.when["all"].isChecked()


def folder_card(window, folder_id):
    """Return the Home card's index and a style option matching its painted geometry."""
    view = window.folders
    row = next(row for row in range(view.count())
               if view.item(row).data(Qt.ItemDataRole.UserRole) == folder_id)
    index = view.model().index(row, 0)
    option = QStyleOptionViewItem()
    view.initViewItemOption(option)
    option.rect = view.visualRect(index)
    return index, option


def test_card_button_opens_that_folder_without_selecting_it(lite, application, tmp_path, monkeypatch):
    first_id, _ = add_folder(lite, tmp_path)
    second_id, _ = add_folder(lite, tmp_path, "other", games=("VALORANT",))
    empty_id, _ = add_folder(lite, tmp_path, "empty", games=())
    lite.refresh_references()
    lite.panel("Home")
    application.processEvents()
    opened = []
    monkeypatch.setattr(BatchExportDialog, "exec", lambda dialog: opened.append(dialog.folder_id))
    view = lite.folders
    view.setCurrentItem(view.item(0))
    selected = view.currentItem().data(Qt.ItemDataRole.UserRole)
    delegate = view.itemDelegate()

    def click(folder_id):
        index, option = folder_card(lite, folder_id)
        rect = delegate.batch_rect(option, index)
        assert not rect.isEmpty() and option.rect.contains(rect)
        title, _, marker = delegate.title_layout(option, index)
        assert not title.intersects(rect) and not marker.intersects(rect)
        QTest.mouseMove(view.viewport(), rect.center())
        QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=rect.center())
        application.processEvents()

    click(second_id)
    click(first_id)
    assert opened == [second_id, first_id]
    assert view.currentItem().data(Qt.ItemDataRole.UserRole) == selected

    assert folder_card(lite, empty_id)[0].data(FOLDER_ROLE)["batch"] is False
    click(empty_id)
    assert opened == [second_id, first_id]
    assert view.viewport().cursor().shape() == Qt.CursorShape.ArrowCursor
    assert view.currentItem().data(Qt.ItemDataRole.UserRole) == selected

    # The rest of the card still selects it, and the context menu offers the same action.
    index, option = folder_card(lite, second_id)
    QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton,
                     pos=option.rect.topLeft() + QPoint(20, 10))
    assert view.currentIndex().row() == index.row()
    assert lite.folder_export_action in lite.folder_context_menu.actions()
    lite.update_folder_actions()
    assert lite.folder_export_action.isEnabled()
    lite.folder_export_action.trigger()
    assert opened[-1] == second_id
    view.setCurrentIndex(folder_card(lite, empty_id)[0])
    lite.update_folder_actions()
    assert not lite.folder_export_action.isEnabled()


def test_lite_card_keeps_its_hidden_games_toggle(lite, application, tmp_path):
    names = [game.name for game in lite.registry.games.values()][:7]
    assert len(names) == 7
    games = [name for name in names for _ in range(2)] + [f"Extra {number}" for number in range(4)]
    folder_id, _ = add_folder(lite, tmp_path, games=games)
    lite.refresh_references()
    lite.panel("Home")
    application.processEvents()
    delegate = lite.folders.itemDelegate()
    index, option = folder_card(lite, folder_id)
    collapsed = option.rect.height()
    assert delegate.visible_games(index)[1] == "+1 more game"
    QTest.mouseClick(lite.folders.viewport(), Qt.MouseButton.LeftButton,
                     pos=delegate.toggle_rect(option, index).center())
    application.processEvents()
    index, option = folder_card(lite, folder_id)
    assert delegate.visible_games(index)[1] == "Show fewer" and option.rect.height() > collapsed


def test_full_cards_have_no_batch_export(tmp_path, application, close_window):
    root = tmp_path / "app"
    shutil.copytree(ROOT / "configs/shipped", root / "configs/games")
    shutil.copytree(ROOT / "configs/tips", root / "configs/tips")
    window = start_window(root, application, "full")
    try:
        folder_id, _ = add_folder(window, tmp_path)
        window.refresh_references()
        window.panel("Home")
        application.processEvents()
        index, option = folder_card(window, folder_id)
        assert "batch" not in index.data(FOLDER_ROLE)
        assert window.folders.itemDelegate().batch_rect(option, index).isEmpty()
        assert window.folder_export_action is None
    finally:
        close_window(window, application)


def wait_for(application, predicate, timeout=12):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        application.processEvents()
        if predicate():
            return True
        QTest.qWait(20)
    return False


def fingerprints(clips):
    result = {}
    for name, clip in clips.items():
        path = Path(clip["source_path"])
        stat = path.stat()
        result[name] = (stat.st_size, stat.st_mtime_ns, hashlib.sha256(path.read_bytes()).hexdigest())
    return result


@pytest.mark.parametrize("resume_mode", ["lite", "full"])
def test_cancelled_export_returns_paused_and_finishes_after_restart(
    lite, application, tmp_path, monkeypatch, close_window, resume_mode,
):
    folder_id, clips = add_folder(lite, tmp_path, games=(
        "VALORANT", "VALORANT", "Escape from Tarkov", "Escape from Tarkov", None,
    ))
    lite.catalogue.patch(clips["clip-2.mp4"]["clip_id"], {"mainline": "Extract"})
    originals = fingerprints(clips)
    captured = {"clip-0.mp4": "2026-12-20T18:00", "clip-1.mp4": "2026-12-19T12:00",
                "clip-2.mp4": "2026-12-21T09:00", "clip-3.mp4": "2026-12-22T23:59",
                "clip-4.mp4": "2026-12-21T09:00"}
    for name, moment in captured.items():
        lite.media_info[clips[name]["source_path"]] = {
            "created": datetime.fromisoformat(moment).astimezone().isoformat()
        }

    def cancel_after_first_copy(catalogue, job_id, cancelled, progress):
        def stop():
            items = catalogue.export_jobs()[0]["manifest"]["items"]
            return cancelled() or any(item["completed"] for item in items)

        return run_export_manifest(catalogue, job_id, stop, progress)

    monkeypatch.setattr("dfsorter.project_workspace.run_export_manifest", cancel_after_first_copy)
    destination = tmp_path / "out"
    dialog = BatchExportDialog(lite, folder_id)
    dialog.games.game_actions[None].trigger()
    dialog.when["custom"].setChecked(True)
    dialog.from_input.setText("2026-12-20 18:00")
    dialog.through_input.setText("2026-12-22")
    dialog.custom_titles.setChecked(True)
    dialog.destination.setText(str(destination))
    dialog.submit()
    assert wait_for(application, lambda: lite.catalogue.export_jobs()[0]["status"] == "Cancelled"
                    and not lite.activities.busy())

    def exported():
        return sorted(path.relative_to(destination).as_posix()
                      for path in destination.rglob("*") if path.is_file())

    assert len(exported()) == 1
    root = lite.root
    close_window(lite, application)
    monkeypatch.setattr("dfsorter.project_workspace.run_export_manifest", run_export_manifest)

    window = start_window(root, application, resume_mode)
    try:
        job, = window.activities.jobs
        assert job.state == "Paused" and job.title == "Export · captures"
        window.activities.resume(job)
        assert wait_for(application, lambda: job.state == "Completed")
        code = window.registry.game("Escape from Tarkov").code
        assert exported() == sorted([
            "Escape from Tarkov/clip-3.mp4", f"Escape from Tarkov/{code}_Extract.mp4",
            "VALORANT/clip-0.mp4",
        ])
        assert not window.catalogue.export_jobs()
        assert fingerprints(clips) == originals
    finally:
        close_window(window, application)


def text_contrast(widget):
    """Contrast between a widget's background and its most distinct painted pixel."""
    image = widget.grab().toImage()
    pixels = [image.pixelColor(x, y) for y in range(2, image.height() - 2)
              for x in range(2, image.width() - 2)]

    def luminance(color):
        channels = (color.redF(), color.greenF(), color.blueF())
        linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

    background = luminance(QColor(Counter(c.rgb() for c in pixels).most_common(1)[0][0]))
    return max(
        (max(value, background) + 0.05) / (min(value, background) + 0.05)
        for value in map(luminance, pixels)
    )


def test_preview_and_game_menu_stay_legible_after_live_theme_switches(lite, application, tmp_path):
    folder_id, clips = add_folder(lite, tmp_path)
    lite.catalogue.patch(clips["clip-0.mp4"]["clip_id"], {"mainline": "Last Round"})
    dialog = BatchExportDialog(lite, folder_id)
    dialog.show()
    menu = dialog.games.menu()
    for theme in ("light", "dark", "light"):
        lite.set_theme(theme)
        menu.popup(dialog.mapToGlobal(QPoint()))
        application.processEvents()
        assert dialog.preview.text() == "clip-0.mp4"
        assert text_contrast(dialog.preview) > 4.5, theme
        assert text_contrast(menu) > 4.5, theme
        menu.hide()
    dialog.close()
    dialog.deleteLater()
