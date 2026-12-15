import ctypes
import os
import stat
from contextlib import ExitStack
from ctypes import wintypes
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from uuid import UUID

from PySide6.QtCore import QCoreApplication

translate = QCoreApplication.translate


@dataclass(frozen=True)
class Candidate:
    clip_id: str
    path: str
    size: int
    signature: tuple | None
    date: str
    problem: str = ""
    display_path: str = ""


def display_path(path):
    if os.name != "nt":
        return path
    source = Path(path)
    result = Path(source.anchor.upper())
    for component in source.parts[1:]:
        try:
            with os.scandir(result) as entries:
                component = next(
                    (
                        entry.name
                        for entry in entries
                        if entry.name.casefold() == component.casefold()
                    ),
                    component,
                )
        except OSError:
            pass
        result /= component
    return str(result)


def source_stat(path):
    source = Path(path)
    for part in (source, *source.parents):
        if part.is_symlink() or part.is_junction():
            raise ValueError(translate("deletion", "Symbolic links and junctions are excluded"))
    details = source.stat(follow_symlinks=False)
    if not stat.S_ISREG(details.st_mode):
        raise ValueError(translate("deletion", "Not a regular video file"))
    return details


def signature(details):
    return (
        details.st_dev,
        details.st_ino,
        details.st_size,
        details.st_mtime_ns,
        details.st_birthtime_ns if os.name == "nt" else details.st_ctime_ns,
    )


def preview(catalogue, media_info=None, cancelled=lambda: False, progress=lambda text: None, *, clip_id=None):
    candidates = []
    explicitly_deleted = set() if clip_id is not None else catalogue.hidden_deleted_ids()
    for clip in catalogue.clips():
        if cancelled():
            raise InterruptedError(
                translate("deletion", "Deletion preview canceled; no files deleted")
            )
        if clip_id is not None:
            if clip["clip_id"] != clip_id:
                continue
        elif clip["triage"] != "discard":
            continue
        if clip["clip_id"] in explicitly_deleted:
            continue
        path = clip["source_path"]
        displayed = display_path(path)
        progress(translate("deletion", "Checking {path}").format(path=path))
        try:
            details = source_stat(path)
            captured = (media_info or {}).get(path, {}).get("created")
            date = (
                translate("deletion", "{captured} (media)").format(captured=captured)
                if captured
                else datetime.fromtimestamp(details.st_mtime)
                .astimezone()
                .isoformat(timespec="seconds")
                + translate("deletion", " (file modified)")
            )
            candidates.append(
                Candidate(
                    clip["clip_id"],
                    path,
                    details.st_size,
                    signature(details),
                    date,
                    display_path=displayed,
                )
            )
        except (OSError, ValueError) as error:
            candidates.append(
                Candidate(
                    clip["clip_id"],
                    path,
                    0,
                    None,
                    translate("deletion", "Unavailable"),
                    str(error),
                    displayed,
                )
            )
    return tuple(candidates)


def delete_original(path, expected):
    if os.name != "nt":
        raise OSError(translate("deletion", "Safe permanent deletion currently requires Windows"))
    import msvcrt

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.argtypes = [
        wintypes.LPCWSTR,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.LPVOID,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.HANDLE,
    ]
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.SetFileInformationByHandle.argtypes = [
        wintypes.HANDLE,
        ctypes.c_int,
        wintypes.LPVOID,
        wintypes.DWORD,
    ]
    kernel.SetFileInformationByHandle.restype = wintypes.BOOL
    handle = kernel.CreateFileW(path, 0x80000000 | 0x00010000, 1, None, 3, 0x00200000, None)
    if handle == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        descriptor = msvcrt.open_osfhandle(handle, os.O_RDONLY | os.O_BINARY)
    except Exception:
        kernel.CloseHandle(handle)
        raise
    try:
        if signature(os.fstat(descriptor)) != expected:
            raise ValueError(translate("deletion", "File changed since preview; review again"))
        source_stat(path)
        disposition = wintypes.BOOL(True)
        if not kernel.SetFileInformationByHandle(
            handle, 4, ctypes.byref(disposition), ctypes.sizeof(disposition)
        ):
            raise ctypes.WinError(ctypes.get_last_error())
    finally:
        os.close(descriptor)


class _GUID(ctypes.Structure):
    _fields_ = [
        ("data1", ctypes.c_uint32),
        ("data2", ctypes.c_uint16),
        ("data3", ctypes.c_uint16),
        ("data4", ctypes.c_ubyte * 8),
    ]


_IID_ISHELLITEM = _GUID.from_buffer_copy(UUID("43826d1e-e718-42ee-bc55-a1e261c37bfe").bytes_le)
_IID_ITRANSFERSOURCE = _GUID.from_buffer_copy(UUID("00adb003-bde9-45c6-8e29-d09f9353e108").bytes_le)
_BHID_TRANSFER = _GUID.from_buffer_copy(UUID("d5e346a1-f753-4932-b403-4574800e2498").bytes_le)
_FOLDERID_RECYCLEBIN = _GUID.from_buffer_copy(UUID("b7534046-3ecb-4c18-be4e-64cd4cb7d6ac").bytes_le)


def _com_method(interface, slot, result, *parameters):
    vtable = ctypes.cast(interface, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
    return ctypes.WINFUNCTYPE(result, ctypes.c_void_p, *parameters)(vtable[slot])


def _release(interface):
    if interface:
        _com_method(interface, 2, wintypes.ULONG)(interface)


def _check_recycle_result(result, action):
    if ctypes.c_int32(result).value >= 0:
        return
    status = result & 0xFFFFFFFF
    if status in {0x80270036, 0x8027003A}:  # COPYENGINE_E_RECYCLE_FORCE_NUKE / BIN_NOT_FOUND
        raise OSError(translate("deletion", "No Recycle Bin on this drive"))
    raise OSError(
        translate("deletion", "{action} failed (0x{status:08X})").format(
            action=action, status=status
        )
    )


def _shell_recycle(path):
    shell = ctypes.WinDLL("shell32")
    ole = ctypes.WinDLL("ole32")
    hresult = ctypes.c_long
    pointer = ctypes.c_void_p
    guid_pointer = ctypes.POINTER(_GUID)
    output_pointer = ctypes.POINTER(pointer)

    initialize = ole.CoInitializeEx
    initialize.argtypes = [pointer, wintypes.DWORD]
    initialize.restype = hresult
    ole.CoUninitialize.argtypes = []
    ole.CoUninitialize.restype = None
    create_item = shell.SHCreateItemFromParsingName
    create_item.argtypes = [wintypes.LPCWSTR, pointer, guid_pointer, output_pointer]
    create_item.restype = hresult
    known_folder = shell.SHGetKnownFolderItem
    known_folder.argtypes = [guid_pointer, wintypes.DWORD, wintypes.HANDLE, guid_pointer, output_pointer]
    known_folder.restype = hresult

    with ExitStack() as cleanup:
        _check_recycle_result(
            initialize(None, 2),
            translate("deletion", "Windows Shell initialization"),  # COINIT_APARTMENTTHREADED
        )
        cleanup.callback(ole.CoUninitialize)

        source = pointer()
        parent = pointer()
        recycle_bin = pointer()
        transfer = pointer()
        recycled = pointer()
        for interface in (source, parent, recycle_bin, transfer, recycled):
            cleanup.callback(_release, interface)
        iid_shell_item = ctypes.byref(_IID_ISHELLITEM)
        _check_recycle_result(
            create_item(str(path), None, iid_shell_item, ctypes.byref(source)),
            translate("deletion", "Opening video in the Windows Shell"),
        )
        get_parent = _com_method(source, 4, hresult, output_pointer)  # IShellItem::GetParent
        _check_recycle_result(
            get_parent(source, ctypes.byref(parent)), translate("deletion", "Opening source folder")
        )
        _check_recycle_result(
            known_folder(ctypes.byref(_FOLDERID_RECYCLEBIN), 0, None, iid_shell_item, ctypes.byref(recycle_bin)),
            translate("deletion", "Opening Recycle Bin"),
        )
        bind = _com_method(parent, 3, hresult, pointer, guid_pointer, guid_pointer, output_pointer)
        _check_recycle_result(
            bind(parent, None, ctypes.byref(_BHID_TRANSFER), ctypes.byref(_IID_ITRANSFERSOURCE),
                 ctypes.byref(transfer)),
            translate("deletion", "Opening recycle operation"),
        )
        # ITransferSource::RecycleItem has a distinct vtable slot from RemoveItem.
        recycle_item = _com_method(transfer, 8, hresult, pointer, pointer, ctypes.c_int, output_pointer)
        _check_recycle_result(
            recycle_item(transfer, source, recycle_bin, 0, ctypes.byref(recycled)),
            translate("deletion", "Moving video to Recycle Bin"),
        )
        if not recycled:
            raise OSError(
                translate("deletion", "Windows Shell did not confirm recycling the video")
            )


def recycle_original(path, expected):
    if os.name != "nt":
        raise OSError(translate("deletion", "Moving videos to the Recycle Bin requires Windows"))
    if signature(source_stat(path)) != expected:
        raise ValueError(translate("deletion", "File changed since preview; review again"))
    _shell_recycle(Path(path).absolute())


def delete_reviewed(
    catalogue,
    candidates,
    remove=delete_original,
    cancelled=lambda: False,
    progress=lambda text: None,
    *,
    require_discard=True,
    lite=False,
):
    results = []
    seen = set()
    for candidate in candidates:
        if cancelled():
            results.extend(
                (remaining.path, translate("deletion", "Canceled; not deleted"))
                for remaining in candidates[len(results) :]
            )
            break
        progress(translate("deletion", "Deleting {path}").format(path=candidate.path))
        try:
            if candidate.problem or candidate.signature is None:
                raise ValueError(
                    candidate.problem or translate("deletion", "No reviewed file information")
                )
            if candidate.path in seen:
                raise ValueError(translate("deletion", "Duplicate path; not deleted again"))
            seen.add(candidate.path)
            with catalogue.connection() as database:
                database.execute("BEGIN IMMEDIATE")
                current = database.execute(
                    "SELECT source_path, triage FROM clips WHERE clip_id=?",
                    (candidate.clip_id,),
                ).fetchone()
                if not current or (require_discard and current["triage"] != "discard"):
                    raise ValueError(
                        translate("deletion", "Clip is no longer marked for deletion")
                        if lite
                        else translate("deletion", "Clip is no longer discarded")
                    )
                if current["source_path"] != candidate.path:
                    raise ValueError(translate("deletion", "Source path changed; review again"))
                if signature(source_stat(candidate.path)) != candidate.signature:
                    raise ValueError(
                        translate("deletion", "File changed since preview; review again")
                    )
                remove(candidate.path, candidate.signature)
                database.execute(
                    "INSERT OR IGNORE INTO deleted_sources VALUES (?)", (candidate.clip_id,)
                )
            results.append((candidate.path, "Deleted"))
        except (OSError, ValueError) as error:
            results.append(
                (
                    candidate.path,
                    translate("deletion", "Skipped / failed: {error}").format(error=error),
                )
            )
    return results
