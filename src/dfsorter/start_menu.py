"""Windows Start menu shortcut support."""

from __future__ import annotations

import ctypes
import logging
import os
import uuid
from ctypes import wintypes
from pathlib import Path
from uuid import UUID

_COM_OK = 0
_COM_S_FALSE = 1
_RPC_E_CHANGED_MODE = ctypes.c_int32(0x80010106).value
_COINIT_APARTMENTTHREADED = 2
_CLSCTX_INPROC_SERVER = 1
_SHELLLINK_GET_PATH = 3
_SHELLLINK_SET_PATH = 20
_SHELLLINK_SET_WORKING_DIRECTORY = 9
_SHELLLINK_SET_ICON_LOCATION = 17
_IPERSISTFILE_LOAD = 5
_IPERSISTFILE_SAVE = 6
_IPROPERTY_STORE_SET_VALUE = 6
_IPROPERTY_STORE_COMMIT = 7
_PROPERTYKEY_APPUSERMODEL_ID = 5


class _GUID(ctypes.Structure):
    _fields_ = [
        ("data1", ctypes.c_uint32),
        ("data2", ctypes.c_uint16),
        ("data3", ctypes.c_uint16),
        ("data4", ctypes.c_ubyte * 8),
    ]


class _PROPVARIANT(ctypes.Structure):
    _fields_ = [
        ("vt", ctypes.c_ushort),
        ("reserved", ctypes.c_ushort * 3),
        ("value", ctypes.c_void_p),
        ("reserved2", ctypes.c_ulonglong),
    ]


class _PROPERTYKEY(ctypes.Structure):
    _fields_ = [("fmtid", _GUID), ("pid", ctypes.c_uint32)]


_CLSID_SHELLLINK = _GUID.from_buffer_copy(UUID("00021401-0000-0000-C000-000000000046").bytes_le)
_IID_ISHELLLINKW = _GUID.from_buffer_copy(UUID("000214F9-0000-0000-C000-000000000046").bytes_le)
_IID_IPERSISTFILE = _GUID.from_buffer_copy(UUID("0000010B-0000-0000-C000-000000000046").bytes_le)
_IID_IPROPERTY_STORE = _GUID.from_buffer_copy(UUID("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99").bytes_le)
_START_MENU_FOLDER = _GUID.from_buffer_copy(UUID("625B53C3-AB48-4EC1-BA1F-A1EF4146FC19").bytes_le)
_PROGRAMS_FOLDER = _GUID.from_buffer_copy(UUID("A77F5D77-2E2B-44C3-A6A2-ABA601054A51").bytes_le)
_APPUSERMODEL_ID_KEY = _GUID.from_buffer_copy(UUID("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3").bytes_le)


def _check(result):
    result = ctypes.c_int32(result).value
    if result < 0:
        raise ctypes.WinError(result)


def _com_method(interface, slot, result, *parameters):
    table = ctypes.cast(interface, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
    return ctypes.WINFUNCTYPE(result, ctypes.c_void_p, *parameters)(table[slot])


def _release(interface):
    if interface:
        _com_method(interface, 2, wintypes.ULONG)(interface)


def _initialize_com():
    ole32 = ctypes.WinDLL("ole32")
    result = ctypes.c_int32(ole32.CoInitializeEx(None, _COINIT_APARTMENTTHREADED)).value
    if result not in (_COM_OK, _COM_S_FALSE, _RPC_E_CHANGED_MODE):
        _check(result)
    return ole32, result in (_COM_OK, _COM_S_FALSE)


def _shortcut_in(folder) -> Path:
    if os.name != "nt":
        raise OSError("Start menu shortcuts require Windows")
    shell32 = ctypes.WinDLL("shell32", use_last_error=True)
    output = ctypes.c_wchar_p()
    _check(
        shell32.SHGetKnownFolderPath(ctypes.byref(folder), 0, None, ctypes.byref(output))
    )
    path = Path(output.value) / "DFSuite" / "DFSorter.lnk"
    ctypes.WinDLL("ole32").CoTaskMemFree(output)
    return path


def shortcut_path() -> Path:
    return _shortcut_in(_PROGRAMS_FOLDER)


def misplaced_shortcut_path() -> Path:
    """Where v2.0.1 to v2.1.0 wrote the shortcut: beside Programs, not inside it."""
    return _shortcut_in(_START_MENU_FOLDER)


def _create_shell_link():
    ole32 = ctypes.WinDLL("ole32", use_last_error=True)
    output = ctypes.c_void_p()
    _check(
        ole32.CoCreateInstance(
            ctypes.byref(_CLSID_SHELLLINK),
            None,
            _CLSCTX_INPROC_SERVER,
            ctypes.byref(_IID_ISHELLLINKW),
            ctypes.byref(output),
        )
    )
    return output


def read_target(path: Path) -> Path | None:
    if os.name != "nt" or not Path(path).is_file():
        return None
    ole32, should_uninitialize = _initialize_com()
    link = persist = None
    try:
        link = _create_shell_link()
        persist = ctypes.c_void_p()
        query_interface = _com_method(
            link, 0, ctypes.c_long, ctypes.POINTER(_GUID), ctypes.POINTER(ctypes.c_void_p)
        )
        _check(query_interface(link, ctypes.byref(_IID_IPERSISTFILE), ctypes.byref(persist)))
        load = _com_method(
            persist, _IPERSISTFILE_LOAD, ctypes.c_long, ctypes.c_wchar_p, wintypes.DWORD
        )
        _check(load(persist, str(path), 0))
        target = ctypes.create_unicode_buffer(32768)
        get_path = _com_method(
            link, _SHELLLINK_GET_PATH, ctypes.c_long,
            ctypes.c_wchar_p, wintypes.INT, ctypes.c_void_p, wintypes.DWORD,
        )
        _check(get_path(link, target, len(target), None, 0))
        return Path(target.value) if target.value else None
    except (OSError, ValueError):
        return None
    finally:
        _release(persist)
        _release(link)
        if should_uninitialize:
            ole32.CoUninitialize()


def read_app_user_model_id(path: Path) -> str | None:
    if os.name != "nt" or not Path(path).is_file():
        return None
    shell32 = ctypes.WinDLL("shell32")
    ole32, should_uninitialize = _initialize_com()
    store = None
    variant = _PROPVARIANT()
    try:
        store = ctypes.c_void_p()
        _check(
            shell32.SHGetPropertyStoreFromParsingName(
                str(path), None, 0, ctypes.byref(_IID_IPROPERTY_STORE), ctypes.byref(store)
            )
        )
        key = _PROPERTYKEY(_APPUSERMODEL_ID_KEY, _PROPERTYKEY_APPUSERMODEL_ID)
        get_value = _com_method(
            store, 5, ctypes.c_long, ctypes.POINTER(_PROPERTYKEY), ctypes.POINTER(_PROPVARIANT)
        )
        _check(get_value(store, ctypes.byref(key), ctypes.byref(variant)))
        return ctypes.wstring_at(variant.value) if variant.vt == 31 and variant.value else None
    finally:
        prop_variant_clear = ole32.PropVariantClear
        prop_variant_clear.argtypes = [ctypes.POINTER(_PROPVARIANT)]
        prop_variant_clear(ctypes.byref(variant))
        _release(store)
        if should_uninitialize:
            ole32.CoUninitialize()


def write_shortcut(path: Path, target: Path, working_directory: Path, icon: Path, app_id: str):
    if os.name != "nt":
        raise OSError("Start menu shortcuts require Windows")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.parent / f".{path.stem}-{uuid.uuid4().hex}.lnk"
    ole32, should_uninitialize = _initialize_com()
    link = persist = store = None
    try:
        link = _create_shell_link()
        set_path = _com_method(link, _SHELLLINK_SET_PATH, ctypes.c_long, ctypes.c_wchar_p)
        _check(set_path(link, str(target)))
        set_working_directory = _com_method(
            link, _SHELLLINK_SET_WORKING_DIRECTORY, ctypes.c_long, ctypes.c_wchar_p
        )
        _check(set_working_directory(link, str(working_directory)))
        set_icon_location = _com_method(
            link, _SHELLLINK_SET_ICON_LOCATION, ctypes.c_long, ctypes.c_wchar_p, ctypes.c_int
        )
        _check(set_icon_location(link, str(icon), 0))
        store = ctypes.c_void_p()
        query_interface = _com_method(
            link, 0, ctypes.c_long, ctypes.POINTER(_GUID), ctypes.POINTER(ctypes.c_void_p)
        )
        _check(query_interface(link, ctypes.byref(_IID_IPROPERTY_STORE), ctypes.byref(store)))
        value = _PROPVARIANT(vt=31, value=ctypes.cast(ctypes.c_wchar_p(app_id), ctypes.c_void_p))
        key = _PROPERTYKEY(_APPUSERMODEL_ID_KEY, _PROPERTYKEY_APPUSERMODEL_ID)
        set_value = _com_method(
            store, _IPROPERTY_STORE_SET_VALUE, ctypes.c_long,
            ctypes.POINTER(_PROPERTYKEY), ctypes.POINTER(_PROPVARIANT),
        )
        _check(set_value(store, ctypes.byref(key), ctypes.byref(value)))
        _check(_com_method(store, _IPROPERTY_STORE_COMMIT, ctypes.c_long)(store))
        persist = ctypes.c_void_p()
        _check(query_interface(link, ctypes.byref(_IID_IPERSISTFILE), ctypes.byref(persist)))
        save = _com_method(
            persist, _IPERSISTFILE_SAVE, ctypes.c_long, ctypes.c_wchar_p, wintypes.BOOL
        )
        _check(save(persist, str(temporary), True))
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
        _release(store)
        _release(persist)
        _release(link)
        if should_uninitialize:
            ole32.CoUninitialize()


def remove_misplaced_shortcut(target: Path):
    """Remove the shortcut left by v2.0.1 to v2.1.0 when it opens this copy."""
    try:
        path = misplaced_shortcut_path()
        existing = read_target(path)
        if existing is None or os.path.normcase(existing.resolve()) != os.path.normcase(
            Path(target).resolve()
        ):
            return
        path.unlink()
        if not any(path.parent.iterdir()):
            path.parent.rmdir()
    except OSError:
        logging.warning("Could not remove the misplaced Start menu shortcut", exc_info=True)
