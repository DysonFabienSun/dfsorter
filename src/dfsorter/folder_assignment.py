from PySide6.QtCore import QT_TRANSLATE_NOOP, QCoreApplication

from .recorder_sources import source

translate = QCoreApplication.translate
MODES = {
    "automatic": QT_TRANSLATE_NOOP("folder_assignment", "Detect from folder names"),
    "single_game": QT_TRANSLATE_NOOP("folder_assignment", "Assign one game"),
    "unclassified": QT_TRANSLATE_NOOP("folder_assignment", "Leave unclassified"),
}


def validate_assignment(mode=None, game=None, games=None):
    mode = mode or ("single_game" if game else "automatic")
    if mode not in MODES:
        raise ValueError(translate("folder_assignment", "Unknown game assignment mode"))
    if mode == "single_game":
        if not game:
            raise ValueError(
                translate("folder_assignment", "Select a game for this capture folder")
            )
        if games is not None and game not in games:
            raise ValueError(
                translate(
                    "folder_assignment", "Capture folder game configuration unavailable: {game}"
                ).format(game=game)
            )
    else:
        game = None
    return mode, game


def assigned_game(detected, mode, game):
    if mode == "single_game":
        return game
    return detected if mode == "automatic" else None


def assignment_summary(folder):
    if source(folder.get("kind")) is not None:
        return translate("folder_assignment", "Automatic")
    mode, game = validate_assignment(folder.get("assignment_mode"), folder.get("forced_game"))
    return (
        translate("folder_assignment", "Single game · {game}").format(game=game)
        if mode == "single_game"
        else {
            "automatic": translate("folder_assignment", "Automatic"),
            "unclassified": translate("folder_assignment", "Unclassified"),
        }[mode]
    )
