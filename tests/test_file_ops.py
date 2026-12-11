import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dfsorter import file_ops, output
from dfsorter.config_store import GameFile


def test_replace_retries_permission_errors(tmp_path, monkeypatch):
    temporary = tmp_path / "temporary"
    target = tmp_path / "target"
    temporary.write_bytes(b"new")
    target.write_bytes(b"original")
    sleep = Mock()
    monkeypatch.setattr(file_ops, "sleep", sleep)
    blocked = Mock(side_effect=[PermissionError(), PermissionError(), None])

    def replace(source, destination):
        blocked()
        os.replace(source, destination)

    file_ops.replace_with_retry(temporary, target, operation=replace)

    assert blocked.call_count == 3
    assert sleep.call_count == 2
    assert target.read_bytes() == b"new"
    assert not temporary.exists()


@pytest.fixture
def game_file(tmp_path):
    path = tmp_path / "example.yaml"
    path.write_text("name: Example\ncode: EXP\nfields: {}\ndisplay_order: [mainline]\n", encoding="utf-8")
    return GameFile(path)


def test_failed_game_save_cleans_up_temporary_file(game_file, monkeypatch):
    original = game_file.path.read_bytes()
    error = PermissionError("access denied")
    replace = Mock(side_effect=error)
    sleep = Mock()
    monkeypatch.setattr(os, "replace", replace)
    monkeypatch.setattr(file_ops, "sleep", sleep)

    with pytest.raises(PermissionError) as raised:
        game_file.save({**game_file.draft(), "code": "NEW"}, game_file.path.parent)

    assert raised.value is error
    assert replace.call_count == 10
    assert sleep.call_count == 9
    assert game_file.path.read_bytes() == original
    assert not replace.call_args.args[0].exists()


def test_game_save_retries_permission_errors(game_file, monkeypatch):
    original_replace = os.replace
    blocked = Mock(side_effect=[PermissionError(), PermissionError(), None])
    sleep = Mock()

    def replace(source, target):
        blocked(source, target)
        original_replace(source, target)

    monkeypatch.setattr(os, "replace", replace)
    monkeypatch.setattr(file_ops, "sleep", sleep)

    game_file.save({**game_file.draft(), "code": "NEW"}, game_file.path.parent)

    assert blocked.call_count == 3
    assert sleep.call_count == 2
    assert game_file.draft()["code"] == "NEW"
    assert not blocked.call_args.args[0].exists()


def test_windows_export_uses_next_suffix_without_retry(tmp_path, monkeypatch):
    source = tmp_path / "source.mp4"
    source.write_bytes(b"clip")
    collision = tmp_path / "clip.mp4"
    collision.write_bytes(b"existing")
    rename = Path.rename
    attempted = []

    def rename_exclusively(temporary, target):
        attempted.append(target)
        if target.exists():
            raise FileExistsError(target)
        return rename(temporary, target)

    monkeypatch.setattr(output, "os", SimpleNamespace(name="nt"))
    monkeypatch.setattr(Path, "rename", rename_exclusively)
    sleep = Mock()
    on_abort = Mock()
    monkeypatch.setattr(file_ops, "sleep", sleep)

    target, _ = output._copy_resumable(
        {"source_path": str(source), "stem": "clip"}, tmp_path, "test",
        lambda: False, lambda amount: None, on_abort=on_abort,
    )

    assert attempted == [collision, tmp_path / "clip (1).mp4"]
    assert Path(target).read_bytes() == b"clip"
    assert collision.read_bytes() == b"existing"
    assert not list(tmp_path.glob("*.part"))
    sleep.assert_not_called()
    on_abort.assert_not_called()
