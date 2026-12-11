"""Report startup failures before Qt is initialized."""

import ctypes
import sys

MB_OK = 0x0000
MB_ICONERROR = 0x0010


class LiveBuildError(Exception):
    """The frozen live build cannot use its checkout."""


def show_startup_error(message: str) -> None:
    if sys.platform == "win32":
        ctypes.windll.user32.MessageBoxW(None, message, "DFSorter", MB_OK | MB_ICONERROR)
    else:
        print(message, file=sys.stderr)
