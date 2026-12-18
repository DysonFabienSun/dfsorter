import os
from pathlib import Path
import pytest
from dfsorter import start_menu

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows shortcuts")

def test_shortcut_roundtrip_and_app_id(tmp_path):
    path = tmp_path / "DFSorter.lnk"
    target = tmp_path / "DFSorter.exe"
    target.touch()
    start_menu.write_shortcut(path, target, tmp_path, tmp_path / "icon.ico", "DFSorter.Desktop")
    assert start_menu.read_target(path).resolve() == target.resolve()
    assert start_menu.read_app_user_model_id(path) == "DFSorter.Desktop"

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
        start_menu.write_shortcut(path, new_target, tmp_path, tmp_path / "icon.ico", "DFSorter.Desktop")
    assert start_menu.read_target(path).resolve() == old_target.resolve()
    assert not list(tmp_path.glob("*.lnk.tmp"))
    assert not [candidate for candidate in tmp_path.iterdir() if candidate.name.startswith(".DFSorter-")]
