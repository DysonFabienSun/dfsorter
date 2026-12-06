"""Debounce on-disk game configuration changes, including atomic replacements."""

from pathlib import Path

from PySide6.QtCore import QFileSystemWatcher, QObject, QTimer, Signal

from .config_store import fingerprint


def game_file_snapshot(directory: Path) -> dict[str, str | None]:
    snapshot = {}
    for path in directory.glob("*.yaml"):
        try:
            digest = fingerprint(path)
        except FileNotFoundError:
            continue
        except OSError:
            # An unreadable file is still present and must be checked by the registry.
            snapshot[path.name] = None
        else:
            if digest is not None:
                snapshot[path.name] = digest
    return snapshot


class GameConfigWatcher(QObject):
    checked = Signal(dict)

    def __init__(self, directory: Path, parent: QObject):
        super().__init__(parent)
        self.directory = directory
        self.watcher = QFileSystemWatcher(self)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(400)
        self.timer.timeout.connect(self.check)
        self.watcher.fileChanged.connect(self.schedule)
        self.watcher.directoryChanged.connect(self.schedule)
        self.refresh_paths()
        self.schedule()

    def schedule(self):
        self.timer.start()

    def check(self):
        self.refresh_paths()
        self.checked.emit(game_file_snapshot(self.directory))

    def refresh_paths(self):
        directory = self.directory
        wanted = {str(directory), *(str(path) for path in directory.glob("*.yaml"))}
        if not directory.is_dir():
            wanted = {str(directory.parent)}
        watched = set(self.watcher.directories()) | set(self.watcher.files())
        if obsolete := watched - wanted:
            self.watcher.removePaths(sorted(obsolete))
        if missing := wanted - watched:
            self.watcher.addPaths(sorted(missing))
