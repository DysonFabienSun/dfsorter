"""Read the Medal clip folder from local settings."""

import json
import logging
import os
from pathlib import Path

from .nvidia import _root


_warned = False


def _warn_once(error):
    global _warned
    if not _warned:
        _warned = True
        logging.warning("Could not read Medal settings.json: %s", error)


def detect_root(*, settings_path=None):
    if os.name != "nt" and settings_path is None:
        return None
    try:
        if settings_path is None:
            appdata = os.environ.get("APPDATA")
            if not appdata:
                raise ValueError("APPDATA is unavailable")
            settings_path = Path(appdata, "Medal", "store", "settings.json")
        with Path(settings_path).open(encoding="utf-8-sig") as stream:
            settings = json.load(stream)
        clips = (_root(settings["clipFolder"]) / "Clips").resolve()
        if not clips.is_dir():
            raise ValueError("The Medal Clips directory is unavailable")
        return clips
    except (OSError, ValueError, TypeError, KeyError, RuntimeError) as error:
        _warn_once(error)
        return None
