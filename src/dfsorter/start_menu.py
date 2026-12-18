"""Windows Start menu shortcut support."""
from __future__ import annotations
import ctypes, os
from ctypes import wintypes
from pathlib import Path
from uuid import UUID

class _GUID(ctypes.Structure):
    _fields_=[("data1",ctypes.c_uint32),("data2",ctypes.c_uint16),("data3",ctypes.c_uint16),("data4",ctypes.c_ubyte*8)]
def _guid(value): return _GUID.from_buffer_copy(value.bytes_le)
def _check(hr):
    if ctypes.c_long(hr).value < 0: raise ctypes.WinError(hr & 0xffffffff)
def _method(ptr, slot, result, *args):
    table=ctypes.cast(ptr,ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
    return ctypes.WINFUNCTYPE(result,ctypes.c_void_p,*args)(table[slot])
def _release(ptr):
    if ptr: _method(ptr,2,wintypes.ULONG)(ptr)

_CLSID_SHELLLINK=_guid(UUID("00021401-0000-0000-C000-000000000046"))
_IID_ISHELLLINKW=_guid(UUID("000214F9-0000-0000-C000-000000000046"))
_IID_IPERSISTFILE=_guid(UUID("0000010b-0000-0000-C000-000000000046"))
_IID_IPROPERTYSTORE=_guid(UUID("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99"))
_PROGRAMS=_guid(UUID("625B53C3-AB48-4EC1-BA1F-A1EF4146FC19"))
_APPKEY=_guid(UUID("9F4C2855-79B0-4B39-A8D0-E1D42DE1D5F3"))


def shortcut_path() -> Path:
    if os.name != "nt": raise OSError("Start menu shortcuts require Windows")
    shell=ctypes.WinDLL("shell32", use_last_error=True)
    shell.SHGetKnownFolderPath.argtypes=[ctypes.POINTER(_GUID),wintypes.DWORD,wintypes.HANDLE,ctypes.POINTER(ctypes.c_wchar_p)]
    shell.SHGetKnownFolderPath.restype=ctypes.c_long
    value=ctypes.c_wchar_p()
    _check(shell.SHGetKnownFolderPath(ctypes.byref(_PROGRAMS),0,None,ctypes.byref(value)))
    path=Path(value.value)/"DFSuite/DFSorter.lnk"
    ctypes.WinDLL("ole32").CoTaskMemFree(value)
    return path

def _create(iid):
    ole=ctypes.WinDLL("ole32", use_last_error=True); out=ctypes.c_void_p()
    ole.CoCreateInstance.argtypes=[ctypes.POINTER(_GUID),ctypes.c_void_p,wintypes.DWORD,ctypes.POINTER(_GUID),ctypes.POINTER(ctypes.c_void_p)]
    ole.CoCreateInstance.restype=ctypes.c_long
    _check(ole.CoCreateInstance(ctypes.byref(_CLSID_SHELLLINK),None,1,ctypes.byref(iid),ctypes.byref(out))); return out

def read_target(path: Path) -> Path|None:
    if os.name != "nt" or not Path(path).is_file(): return None
    ole=ctypes.WinDLL("ole32"); _check(ole.CoInitializeEx(None,2))
    link=persist=None
    try:
        link=_create(_IID_ISHELLLINKW)
        _check(_method(link,0,ctypes.c_long,ctypes.POINTER(_GUID),ctypes.POINTER(ctypes.c_void_p))(link,ctypes.byref(_IID_IPERSISTFILE),ctypes.byref(ctypes.c_void_p())))
        persist=ctypes.c_void_p(); _check(_method(link,0,ctypes.c_long,ctypes.POINTER(_GUID),ctypes.POINTER(ctypes.c_void_p))(link,ctypes.byref(_IID_IPERSISTFILE),ctypes.byref(persist)))
        _check(_method(persist,5,ctypes.c_long,ctypes.c_wchar_p,wintypes.DWORD)(persist,str(path),0))
        buffer=ctypes.create_unicode_buffer(32768); _check(_method(link,3,ctypes.c_long,ctypes.c_wchar_p,wintypes.INT,ctypes.c_void_p, wintypes.DWORD)(link,buffer,len(buffer),None,0))
        return Path(buffer.value) if buffer.value else None
    except Exception: return None
    finally:
        _release(persist); _release(link); ole.CoUninitialize()

class _PROPVARIANT(ctypes.Structure): _fields_=[("vt",ctypes.c_ushort),("r1",ctypes.c_ushort*3),("ptr",ctypes.c_void_p),("r2",ctypes.c_ulonglong)]
class _PROPERTYKEY(ctypes.Structure): _fields_=[("fmtid",_GUID),("pid",ctypes.c_uint32)]

def write_shortcut(path: Path, target: Path, working_directory: Path, icon: Path, app_id: str):
    if os.name != "nt": raise OSError("Start menu shortcuts require Windows")
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True); temporary=path.with_name(f".{path.name}.{os.getpid()}.tmp")
    ole=ctypes.WinDLL("ole32"); _check(ole.CoInitializeEx(None,2)); link=persist=store=None
    try:
        link=_create(_IID_ISHELLLINKW)
        _check(_method(link,20,ctypes.c_long,ctypes.c_wchar_p)(link,str(target))); _check(_method(link,9,ctypes.c_long,ctypes.c_wchar_p)(link,str(working_directory))); _check(_method(link,17,ctypes.c_long,ctypes.c_wchar_p,ctypes.c_int)(link,str(icon),0))
        store=ctypes.c_void_p(); _check(_method(link,0,ctypes.c_long,ctypes.POINTER(_GUID),ctypes.POINTER(ctypes.c_void_p))(link,ctypes.byref(_IID_IPROPERTYSTORE),ctypes.byref(store)))
        value=_PROPVARIANT(); value.vt=31; value.ptr=ctypes.cast(ctypes.c_wchar_p(app_id),ctypes.c_void_p); key=_PROPERTYKEY(_APPKEY,5)
        _check(_method(store,6,ctypes.c_long,ctypes.POINTER(_PROPERTYKEY),ctypes.POINTER(_PROPVARIANT))(store,ctypes.byref(key),ctypes.byref(value))); _check(_method(store,7,ctypes.c_long)(store))
        persist=ctypes.c_void_p(); _check(_method(link,0,ctypes.c_long,ctypes.POINTER(_GUID),ctypes.POINTER(ctypes.c_void_p))(link,ctypes.byref(_IID_IPERSISTFILE),ctypes.byref(persist))); _check(_method(persist,6,ctypes.c_long,ctypes.c_wchar_p,wintypes.BOOL)(persist,str(temporary),True)); os.replace(temporary,path)
    finally:
        temporary.unlink(missing_ok=True); _release(store); _release(persist); _release(link); ole.CoUninitialize()
