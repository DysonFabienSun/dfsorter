"""Recorder discovery, classification policy, and display metadata."""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QT_TRANSLATE_NOOP

from . import medal, nvidia


@dataclass(frozen=True)
class RecorderSource:
    kind: str
    display_name: str
    detect: Callable[[], Path | None]
    no_game_folders: frozenset[str]
    game_metadata: Callable[[Path], tuple[dict, dict]] | None
    found_title: str
    moved_title: str
    dismiss_label: str
    found_hint: str
    locked_note: str
    allow_root_profile: bool = False

    @property
    def dismissed_state_key(self):
        return f"{self.kind}_dismissed_root"


def _nvidia_metadata(root):
    tracker = nvidia.tracker_index(root)
    return tracker, nvidia.display_names() if tracker else {}


NVIDIA = RecorderSource(
    kind="nvidia",
    allow_root_profile=True,
    display_name="NVIDIA",
    detect=nvidia.detect_root,
    no_game_folders=frozenset(),
    game_metadata=_nvidia_metadata,
    found_title=QT_TRANSLATE_NOOP("folder_controller", "NVIDIA recordings found"),
    moved_title=QT_TRANSLATE_NOOP("folder_controller", "NVIDIA now saves to"),
    dismiss_label=QT_TRANSLATE_NOOP("folder_controller", "Dismiss NVIDIA recording folder"),
    found_hint=QT_TRANSLATE_NOOP("widgets", "Found automatically from NVIDIA App settings"),
    locked_note=QT_TRANSLATE_NOOP(
        "folder_preview_dialog", "NVIDIA folders detect games from NVIDIA's folder names"
    ),
)
MEDAL = RecorderSource(
    kind="medal",
    display_name="Medal",
    detect=medal.detect_root,
    no_game_folders=frozenset({"screen recording"}),
    game_metadata=None,
    found_title=QT_TRANSLATE_NOOP("folder_controller", "Medal recordings found"),
    moved_title=QT_TRANSLATE_NOOP("folder_controller", "Medal now saves to"),
    dismiss_label=QT_TRANSLATE_NOOP("folder_controller", "Dismiss Medal recording folder"),
    found_hint=QT_TRANSLATE_NOOP("widgets", "Found automatically from Medal settings"),
    locked_note=QT_TRANSLATE_NOOP(
        "folder_preview_dialog", "Medal folders detect games from Medal's folder names"
    ),
)

QT_TRANSLATE_NOOP("catalogue", "NVIDIA folders detect games from NVIDIA's folder names")
QT_TRANSLATE_NOOP("catalogue", "Medal folders detect games from Medal's folder names")

SOURCES = (NVIDIA, MEDAL)


def source(kind) -> RecorderSource | None:
    return next((recorder for recorder in SOURCES if recorder.kind == kind), None)


def kinds() -> tuple[str, ...]:
    return tuple(recorder.kind for recorder in SOURCES)


def detect_roots() -> dict[str, Path]:
    return {
        recorder.kind: root
        for recorder in SOURCES
        if (root := recorder.detect()) is not None
    }
