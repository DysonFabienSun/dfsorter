import ctypes
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import Mock

import pytest
from PySide6.QtWidgets import QApplication, QMessageBox

from dfsorter import app_paths, start_menu
from dfsorter.ui import Window

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows shortcuts")


@pytest.mark.parametrize("hresult", [0x80070005, -2147024891], ids=["unsigned", "signed"])
def test_failed_hresult_raises_oserror(hresult):
    with pytest.raises(OSError) as error:
        start_menu._check(hresult)
    assert error.value.winerror & 0xFFFFFFFF == 0x80070005


def test_write_shortcut_from_mta_thread(tmp_path):
    path = tmp_path / "DFSorter.lnk"
    target = tmp_path / "DFSorter.exe"
    target.touch()

    def write_in_mta():
        ole32 = ctypes.WinDLL("ole32")
        assert ole32.CoInitializeEx(None, 0) == 0  # COINIT_MULTITHREADED
        try:
            start_menu.write_shortcut(
                path,
                target,
                tmp_path,
                tmp_path / "icon.ico",
                "DFSorter.Desktop",
            )
        finally:
            ole32.CoUninitialize()

    with ThreadPoolExecutor(max_workers=1) as executor:
        executor.submit(write_in_mta).result()
    assert start_menu.read_target(path) == target
    assert start_menu.read_app_user_model_id(path) == "DFSorter.Desktop"


def test_shortcut_roundtrip_and_app_id(tmp_path):
    path = tmp_path / "DFSorter.lnk"
    target = tmp_path / "DFSorter.exe"
    target.touch()
    start_menu.write_shortcut(path, target, tmp_path, tmp_path / "icon.ico", "DFSorter.Desktop")
    assert start_menu.read_target(path).resolve() == target.resolve()
    assert start_menu.read_app_user_model_id(path) == "DFSorter.Desktop"


def test_shortcut_path_is_inside_the_programs_folder():
    shell = ctypes.WinDLL("shell32")
    folder = ctypes.create_unicode_buffer(260)
    assert shell.SHGetFolderPathW(None, 0x0002, None, 0, folder) == 0  # CSIDL_PROGRAMS
    assert start_menu.shortcut_path() == Path(folder.value) / "DFSuite/DFSorter.lnk"
    assert start_menu.misplaced_shortcut_path() == (
        Path(folder.value).parent / "DFSuite/DFSorter.lnk"
    )


@pytest.mark.parametrize("case", ["own", "own-with-neighbor", "other-copy", "missing"])
def test_remove_misplaced_shortcut_only_for_this_copy(tmp_path, monkeypatch, case):
    path = tmp_path / "Start Menu/DFSuite/DFSorter.lnk"
    target = tmp_path / "DFSorter.exe"
    other = tmp_path / "other.exe"
    target.touch()
    other.touch()
    monkeypatch.setattr(start_menu, "misplaced_shortcut_path", lambda: path)
    if case != "missing":
        start_menu.write_shortcut(
            path, other if case == "other-copy" else target, tmp_path,
            tmp_path / "icon.ico", "DFSorter.Desktop",
        )
    neighbor = path.with_name("DFReel.lnk")
    if case == "own-with-neighbor":
        neighbor.touch()
    start_menu.remove_misplaced_shortcut(target)
    assert path.exists() == (case == "other-copy")
    assert neighbor.exists() == (case == "own-with-neighbor")
    assert path.parent.exists() == (case in {"own-with-neighbor", "other-copy"})


def test_failed_removal_of_misplaced_shortcut_is_not_an_error(tmp_path, monkeypatch):
    path = tmp_path / "DFSuite/DFSorter.lnk"
    target = tmp_path / "DFSorter.exe"
    target.touch()
    start_menu.write_shortcut(path, target, tmp_path, tmp_path / "icon.ico", "DFSorter.Desktop")
    monkeypatch.setattr(start_menu, "misplaced_shortcut_path", lambda: path)
    monkeypatch.setattr(Path, "unlink", Mock(side_effect=PermissionError("Access denied")))
    start_menu.remove_misplaced_shortcut(target)
    assert path.exists()


def test_overwrite(tmp_path):
    path = tmp_path / "DFSorter.lnk"
    first = tmp_path / "a.exe"
    second = tmp_path / "b.exe"
    first.touch()
    second.touch()
    start_menu.write_shortcut(path, first, tmp_path, tmp_path / "icon.ico", "DFSorter.Desktop")
    start_menu.write_shortcut(path, second, tmp_path, tmp_path / "icon.ico", "DFSorter.Desktop")
    assert start_menu.read_target(path).resolve() == second.resolve()


def test_failed_publish_keeps_previous_link_and_cleans_temporary(tmp_path, monkeypatch):
    path = tmp_path / "DFSorter.lnk"
    old_target = tmp_path / "old.exe"
    new_target = tmp_path / "new.exe"
    old_target.touch()
    new_target.touch()
    start_menu.write_shortcut(path, old_target, tmp_path, tmp_path / "icon.ico", "DFSorter.Desktop")
    original_replace = start_menu.os.replace

    def fail_replace(source, destination):
        if Path(destination) == path:
            raise OSError("publish failed")
        return original_replace(source, destination)

    monkeypatch.setattr(start_menu.os, "replace", fail_replace)
    with pytest.raises(OSError, match="publish failed"):
        start_menu.write_shortcut(
            path, new_target, tmp_path, tmp_path / "icon.ico", "DFSorter.Desktop"
        )
    assert start_menu.read_target(path).resolve() == old_target.resolve()
    assert not list(tmp_path.glob("*.lnk.tmp"))
    assert not [
        candidate for candidate in tmp_path.iterdir() if candidate.name.startswith(".DFSorter-")
    ]


@pytest.fixture
def shortcut_window(tmp_path, monkeypatch, close_window):
    application = QApplication.instance() or QApplication([])
    monkeypatch.setattr(app_paths, "portable_release", lambda: True)
    monkeypatch.setattr("dfsorter.ui.installed_release", lambda: False)
    window = Window(tmp_path, settings_state=({"theme": "dark"}, None))
    yield window
    close_window(window, application)


@pytest.fixture
def shortcut_mocks(shortcut_window, tmp_path, monkeypatch):
    shortcut = tmp_path / "DFSuite/DFSorter.lnk"
    target = tmp_path / "DFSorter.exe"
    target.touch()
    monkeypatch.setattr("sys.executable", str(target))
    monkeypatch.setattr(app_paths, "ROOT", tmp_path)
    monkeypatch.setattr(start_menu, "shortcut_path", Mock(return_value=shortcut))
    monkeypatch.setattr(start_menu, "read_target", Mock(return_value=None))
    monkeypatch.setattr(start_menu, "write_shortcut", Mock())
    monkeypatch.setattr(start_menu, "remove_misplaced_shortcut", Mock())
    monkeypatch.setattr(shortcut_window, "confirm", Mock())
    monkeypatch.setattr(QMessageBox, "information", Mock())
    monkeypatch.setattr(QMessageBox, "warning", Mock())
    return shortcut, target


def test_menu_shortcut_absent_outside_portable_release(shortcut_window, monkeypatch):
    monkeypatch.setattr(app_paths, "portable_release", lambda: False)
    shortcut_window.build_settings_menu()
    assert "Create Start menu shortcut" not in [
        action.text() for action in shortcut_window.settings_menu.actions()
    ]


def test_menu_shortcut_follows_check_for_updates(shortcut_window):
    actions = shortcut_window.settings_menu.actions()
    index = [action.text() for action in actions].index("Check for updates…")
    assert actions[index + 1].text() == "Create Start menu shortcut"
    assert not actions[index + 1].isCheckable()


@pytest.mark.parametrize("same_target", [False, True], ids=["new", "repair"])
def test_action_creates_or_repairs_shortcut(shortcut_window, shortcut_mocks, same_target):
    shortcut, target = shortcut_mocks
    if same_target:
        start_menu.read_target.return_value = target.with_name("dfsorter.exe")
    action = next(
        action
        for action in shortcut_window.settings_menu.actions()
        if action.text() == "Create Start menu shortcut"
    )
    action.trigger()
    shortcut_window.confirm.assert_not_called()
    start_menu.read_target.assert_called_once_with(shortcut)
    start_menu.write_shortcut.assert_called_once_with(
        shortcut,
        target.resolve(),
        target.parent,
        app_paths.resource_path("resources/mascot/dfsorter.ico"),
        "DFSorter.Desktop",
    )
    QMessageBox.information.assert_called_once_with(
        shortcut_window,
        "Create Start menu shortcut",
        "Start menu shortcut created: DFSuite › DFSorter.",
    )
    start_menu.remove_misplaced_shortcut.assert_called_once_with(target.resolve())


@pytest.mark.parametrize("replace", [False, True], ids=["no", "yes"])
def test_action_confirms_replacing_other_shortcut(shortcut_window, shortcut_mocks, replace):
    shortcut, target = shortcut_mocks
    other = target.parent / "other/DFSorter.exe"
    start_menu.read_target.return_value = other
    shortcut_window.confirm.return_value = replace
    shortcut_window.create_start_menu_shortcut()
    shortcut_window.confirm.assert_called_once_with(
        f"The Start menu shortcut DFSuite › DFSorter opens another DFSorter folder:\n"
        f"{other}\n\nReplace it with a shortcut to this copy?"
    )
    if replace:
        start_menu.write_shortcut.assert_called_once_with(
            shortcut,
            target.resolve(),
            target.parent,
            app_paths.resource_path("resources/mascot/dfsorter.ico"),
            "DFSorter.Desktop",
        )
        QMessageBox.information.assert_called_once()
    else:
        start_menu.write_shortcut.assert_not_called()
        start_menu.remove_misplaced_shortcut.assert_not_called()
        QMessageBox.information.assert_not_called()


@pytest.mark.parametrize("failure", ["shortcut_path", "write_shortcut"])
def test_action_warns_on_shortcut_error(shortcut_window, shortcut_mocks, failure):
    getattr(start_menu, failure).side_effect = OSError("Access denied")
    shortcut_window.create_start_menu_shortcut()
    QMessageBox.warning.assert_called_once_with(
        shortcut_window,
        "Create Start menu shortcut",
        "Could not create the Start menu shortcut.\n\nAccess denied",
    )
    QMessageBox.information.assert_not_called()
