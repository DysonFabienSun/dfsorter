"""Read and cache NVIDIA driver profile names without modifying the driver."""

import ctypes
import json
import logging
import sys
from functools import cache
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock

from .app_paths import ROOT
from .game_identity import slug

_CACHE_PATH = ROOT / "cache" / "nvidia-profiles.json"
_LOCK = Lock()
_INTERFACES = {
    "Initialize": 0x0150E828,
    "DRS_CreateSession": 0x0694D52E,
    "DRS_LoadSettings": 0x375DBD6B,
    "DRS_GetNumProfiles": 0x1DAE4FBC,
    "DRS_EnumProfiles": 0xBC371EE0,
    "DRS_GetProfileInfo": 0x61CD6FD6,
    "DRS_DestroySession": 0xDAD9CFF8,
}


class _Profile(ctypes.Structure):
    _fields_ = [
        ("version", ctypes.c_uint32),
        ("name", ctypes.c_uint16 * 2048),
        ("gpu_support", ctypes.c_uint32),
        ("is_predefined", ctypes.c_uint32),
        ("application_count", ctypes.c_uint32),
        ("setting_count", ctypes.c_uint32),
    ]


def _read_driver():
    if sys.platform != "win32":
        raise OSError("NVAPI is available only on Windows")
    dll = ctypes.WinDLL("nvapi64.dll")
    query = dll.nvapi_QueryInterface
    query.restype = ctypes.c_void_p
    query.argtypes = [ctypes.c_uint32]

    def operation(name, *argtypes):
        address = query(_INTERFACES[name])
        if not address:
            raise RuntimeError(f"{name} unavailable")
        function = ctypes.CFUNCTYPE(ctypes.c_int, *argtypes)(address)

        def check(*args):
            status = function(*args)
            if status != 0:
                raise RuntimeError(f"{name} failed with status {status}")

        return check

    handle = ctypes.c_void_p
    handle_pointer = ctypes.POINTER(handle)
    operation("Initialize")()
    destroy = operation("DRS_DestroySession", handle)
    session = handle()
    operation("DRS_CreateSession", handle_pointer)(ctypes.byref(session))
    try:
        operation("DRS_LoadSettings", handle)(session)
        count = ctypes.c_uint32()
        operation("DRS_GetNumProfiles", handle, ctypes.POINTER(ctypes.c_uint32))(
            session, ctypes.byref(count),
        )
        enumerate_profile = operation("DRS_EnumProfiles", handle, ctypes.c_uint32, handle_pointer)
        get_info = operation("DRS_GetProfileInfo", handle, handle, ctypes.POINTER(_Profile))
        names = []
        for index in range(count.value):
            profile_handle = handle()
            enumerate_profile(session, index, ctypes.byref(profile_handle))
            profile = _Profile(version=ctypes.sizeof(_Profile) | (1 << 16))
            get_info(session, profile_handle, ctypes.byref(profile))
            names.append(bytes(profile.name).decode("utf-16-le").split("\0", 1)[0])
        return names
    finally:
        destroy(session)


def _read_disk():
    try:
        with _CACHE_PATH.open(encoding="utf-8") as stream:
            data = json.load(stream)
        names = data["names"]
        if (isinstance(names, list) and all(isinstance(name, str) for name in names)
                and type(data["count"]) is int and data["count"] == len(names)):
            return names
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None


def _write_disk(names):
    temporary = None
    try:
        _CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=_CACHE_PATH.parent, delete=False,
        ) as stream:
            temporary = Path(stream.name)
            json.dump({"names": names, "count": len(names)}, stream, ensure_ascii=False)
        temporary.replace(_CACHE_PATH)
    except OSError as error:
        logging.warning("Could not cache NVIDIA driver profiles: %s", error)
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass


@cache
def _profile_names():
    cached = _read_disk()
    try:
        names = _read_driver()
    except (OSError, AttributeError, RuntimeError, ValueError) as error:
        logging.warning("Could not read NVIDIA driver profiles: %s", error)
        return cached or []
    if cached is None or len(names) != len(cached):
        _write_disk(names)
    return names


def profile_names() -> list[str]:
    with _LOCK:
        return list(_profile_names())


def profile_key(label: str) -> str:
    return slug(label.casefold().translate({ord("'"): None, ord("’"): None}))


def profile_index(names):
    index = {}
    for name in names:
        if name.strip():
            index.setdefault(profile_key(name), name)
    return index


def driver_profile_index():
    return profile_index(profile_names())
