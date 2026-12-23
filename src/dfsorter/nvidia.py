"""Read NVIDIA recording preferences and optional game metadata."""

import json
import logging
import os
from pathlib import Path

from .game_identity import normalize_label

_OVERLAY = "NVIDIA Overlay"
_SHADOWPLAY_KEY = r"Software\NVIDIA Corporation\Global\ShadowPlay\NVSPCAPS"
_warned = set()


def _warn_once(source, error):
    if source not in _warned:
        _warned.add(source)
        logging.warning("Could not read NVIDIA %s: %s", source, error)


def _json(path, *parts):
    if path is None:
        local = os.environ.get("LOCALAPPDATA")
        if not local:
            raise ValueError("LOCALAPPDATA is unavailable")
        path = Path(local, "NVIDIA Corporation", *parts)
    with Path(path).open(encoding="utf-8-sig") as stream:
        return json.load(stream)


def _registry_root():
    import winreg

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _SHADOWPLAY_KEY) as key:
        data, kind = winreg.QueryValueEx(key, "DefaultPathW")
    if kind != winreg.REG_BINARY:
        raise ValueError("DefaultPathW is not a binary value")
    return data.decode("utf-16-le").rstrip("\0")


def _root(value):
    if not isinstance(value, str) or not value.strip() or "\0" in value:
        raise ValueError("The recording root is missing or invalid")
    path = Path(value)
    if not path.is_absolute():
        raise ValueError("The recording root is not an absolute path")
    return path.resolve()


def detect_root(*, gallery_path=None, registry_reader=None):
    if os.name != "nt" and gallery_path is None and registry_reader is None:
        return None
    try:
        gallery = _json(gallery_path, _OVERLAY, "GallerySettings.json")
        return _root(gallery["settings"]["currentDirectoryV2"])
    except (OSError, ValueError, TypeError, KeyError, RuntimeError) as error:
        _warn_once("GallerySettings.json", error)
    try:
        return _root((registry_reader or _registry_root)())
    except (OSError, ValueError, ImportError, RuntimeError) as error:
        _warn_once("recording registry", error)
        return None


def _entries(path, key, *parts):
    try:
        entries = _json(path, *parts)[key]
        if not isinstance(entries, list):
            raise ValueError(f"{key} is not a list")
        return entries
    except (OSError, ValueError, KeyError, TypeError) as error:
        _warn_once(parts[-1], error)
        return []


def _text(value):
    return value.strip() or None if isinstance(value, str) else None


def _cms_id(value):
    text = str(value) if type(value) is int else _text(value)
    # NVIDIA writes 0 for applications that have no catalog ID.
    return None if text == "0" else text


def tracker_index(root, *, tracker_path=None):
    root = Path(root).resolve()
    index = {}
    for entry in _entries(tracker_path, "UGC", _OVERLAY, "UGCTracker.json"):
        if not isinstance(entry, dict):
            continue
        label, path = _text(entry.get("profileName")), _text(entry.get("path"))
        if not label or not path or "\0" in path or not Path(path).is_relative_to(root):
            continue
        key = normalize_label(label).casefold()
        short_name, cms_id = _text(entry.get("shortName")), _cms_id(entry.get("cmsId"))
        previous_short, previous_cms_id = index.get(key, (None, None))
        index[key] = (previous_short or short_name, previous_cms_id or cms_id)
    return index


def display_names(*, storage_path=None):
    names = {}
    for entry in _entries(storage_path, "Applications", "NVIDIA app", "NvBackend",
                          "ApplicationStorage.json"):
        application = entry.get("Application") if isinstance(entry, dict) else None
        if not isinstance(application, dict):
            continue
        cms_id = _cms_id(application.get("CmsId"))
        name = _text(application.get("DisplayName"))
        if cms_id and name:
            names[cms_id] = normalize_label(name)
    return names
