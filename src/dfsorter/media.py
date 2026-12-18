import json
import os
import subprocess
import time
from pathlib import Path

from PySide6.QtCore import QCoreApplication

from .app_paths import tool
from .folder_assignment import assigned_game, validate_assignment
from .folder_mapping import folder_decision, recorder_folder_label
from .recorder_sources import source

translate = QCoreApplication.translate


def inspect_media(path: Path, executable=None, cancelled=lambda: False, timeout=20) -> dict:
    info = {"duration": None, "created": None, "error": None, "hdr": None}
    executable = executable or tool("ffprobe")
    if not executable:
        info["error"] = "ffprobe unavailable; duration and media capture time unavailable"
        return info
    process = None
    try:
        if cancelled():
            raise InterruptedError(translate("media", "Scan canceled"))
        process = subprocess.Popen(
            [executable, "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        deadline = time.monotonic() + timeout
        while True:
            if cancelled():
                raise InterruptedError(translate("media", "Scan canceled"))
            if time.monotonic() >= deadline:
                raise ValueError(
                    translate("media", "Media inspection timed out after {timeout} seconds").format(
                        timeout=timeout
                    )
                )
            try:
                stdout, stderr = process.communicate(timeout=0.1)
                break
            except subprocess.TimeoutExpired:
                pass
        if process.returncode:
            raise ValueError(stderr.strip() or translate("media", "Media inspection failed"))
        result = json.loads(stdout)
        data = result["format"]
        info["duration"] = float(data["duration"]) if "duration" in data else None
        info["created"] = data.get("tags", {}).get("creation_time")
        video = next((stream for stream in result.get("streams", []) if stream.get("codec_type") == "video"), None)
        info["hdr"] = int(video.get("color_transfer") in {"smpte2084", "arib-std-b67"}) if video else 0
    except InterruptedError:
        raise
    except FileNotFoundError:
        info["error"] = "ffprobe unavailable; duration and media capture time unavailable"
        info["tool_unavailable"] = True
    except (OSError, ValueError, KeyError, TypeError) as error:
        info["error"] = str(error)
    finally:
        if process is not None and process.poll() is None:
            process.kill()
            process.communicate()
    return info


def discover_paths(
    root: Path, registry, forced_game=None, cancelled=lambda: False, progress=lambda text: None,
    *, assignment_mode=None, kind="manual", rules=None, profiles=None,
):
    assignment_mode, forced_game = validate_assignment(assignment_mode, forced_game, registry.games)
    root = root.resolve()
    if not root.is_dir():
        raise ValueError(translate("media", "Capture folder unavailable: {root}").format(root=root))
    recorder = source(kind)
    found = []

    def walk_error(error):
        raise error

    for directory, subdirectories, filenames in os.walk(
        root, followlinks=False, onerror=walk_error
    ):
        if cancelled():
            raise InterruptedError(translate("media", "Scan canceled"))
        subdirectories[:] = sorted(
            (name for name in subdirectories if not (Path(directory) / name).is_symlink()),
            key=str.casefold,
        )
        progress(translate("media", "Discovering files: {count} videos").format(count=len(found)))
        for filename in sorted(filenames, key=str.casefold):
            if cancelled():
                raise InterruptedError(translate("media", "Scan canceled"))
            path = Path(directory) / filename
            if path.suffix.casefold() != ".mp4" or path.is_symlink():
                continue
            game = None
            label = None
            parent = path.parent
            if assignment_mode == "automatic":
                _, game, label = folder_decision(
                    parent, root, registry, rules if kind == "manual" else None,
                    profiles, source=recorder,
                )
            item = {"path": str(path), "game": assigned_game(game, assignment_mode, forced_game)}
            if label is not None:
                item.update(learned_label=label, profile_name=game)
            elif recorder and assignment_mode == "automatic" and game is None:
                label = recorder_folder_label(parent, root, recorder)
                if label is not None:
                    item.update(learned_label=label, game=label)
            found.append(item)
    return found


def discover(root, registry, forced_game=None, cancelled=lambda: False, progress=lambda text: None):
    return [
        {**item, **inspect_media(Path(item["path"]))}
        for item in discover_paths(root, registry, forced_game, cancelled, progress)
    ]
