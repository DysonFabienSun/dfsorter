import sqlite3

import pytest

from dfsorter.catalogue import Catalogue
from dfsorter.notifications import Notifications


def test_dismissed_file_stays_hidden_until_its_mtime_changes(catalogue, tmp_path):
    source = tmp_path / "recording.mp4"
    source.touch()
    folder_id = catalogue.add_folder(tmp_path)
    issue = dict(path=str(source), folder_id=folder_id, size=10, mtime_ns=1, error="Broken")
    key = f"file:{source}"
    notifications = Notifications(store=catalogue)
    notifications.replace_file_problems([folder_id], [issue])
    notifications.dismiss(key)

    reopened = Catalogue(catalogue.path)
    restarted = Notifications(store=reopened)
    restarted.replace_file_problems([folder_id], [dict(issue, error="Different probe output")])
    assert restarted.problems == {}
    assert reopened.dismissed_problems() == {key: (10, 1)}

    restarted.replace_file_problems([folder_id], [dict(issue, mtime_ns=2)])
    assert restarted.problems[key].signature == (10, 2)
    assert restarted.unseen_count == 1
    assert reopened.dismissed_problems() == {}


def test_scan_prunes_dismissals_for_vanished_files_in_memory_and_on_disk(catalogue, tmp_path):
    source = tmp_path / "recording.mp4"
    source.touch()
    folder_id = catalogue.add_folder(tmp_path)
    key = f"file:{source}"
    catalogue.save_dismissed_problem(key, (10, 1), folder_id)
    notifications = Notifications(store=catalogue)

    source.unlink()
    notifications.replace_file_problems([], [])
    assert catalogue.dismissed_problems() == {key: (10, 1)}
    notifications.replace_file_problems([folder_id], [])
    assert catalogue.dismissed_problems() == {}

    source.touch()
    issue = dict(path=str(source), folder_id=folder_id, size=10, mtime_ns=1, error="Broken")
    notifications.replace_file_problems([folder_id], [issue])
    assert key in notifications.problems


def test_dismissed_scan_problem_stays_hidden_until_its_reason_changes(catalogue):
    key = "scan:failed"
    notifications = Notifications(store=catalogue)
    notifications.report(key, "Automatic scan", "First reason")
    notifications.dismiss(key)
    notifications.resolve(key)

    restarted = Notifications(store=Catalogue(catalogue.path))
    restarted.report(key, "Automatic scan", "First reason")
    assert restarted.problems == {}

    restarted.report(key, "Automatic scan", "New reason")
    assert restarted.problems[key].reason == "New reason"
    assert catalogue.dismissed_problems() == {}


@pytest.mark.parametrize("method", ["save_dismissed_problem", "forget_dismissed_problems"])
@pytest.mark.parametrize("error", [sqlite3.OperationalError, OSError])
def test_failed_dismissal_write_preserves_the_in_memory_change(catalogue, monkeypatch, method, error):
    def fail(*args):
        raise error("Catalog unavailable")

    monkeypatch.setattr(catalogue, method, fail)
    notifications = Notifications(store=catalogue)
    key = "scan:failed"
    notifications.report(key, "Automatic scan", "First reason")
    notifications.dismiss(key)
    notifications.report(key, "Automatic scan", "First reason")
    assert notifications.problems == {}

    notifications.report(key, "Automatic scan", "New reason")
    assert notifications.problems[key].reason == "New reason"
    notifications.resolve(key)
    notifications.report(key, "Automatic scan", "First reason")
    assert notifications.problems[key].reason == "First reason"
