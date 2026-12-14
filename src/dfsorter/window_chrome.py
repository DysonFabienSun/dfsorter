"""Native Windows caption colors for the main window."""

import ctypes
import logging
import sys

from PySide6.QtGui import QGuiApplication


logger = logging.getLogger(__name__)

DWMWA_BORDER_COLOR = 34
DWMWA_CAPTION_COLOR = 35
DWMWA_TEXT_COLOR = 36


def colorref(color):
    red, green, blue = bytes.fromhex(color.removeprefix("#"))
    return red | green << 8 | blue << 16


def apply_caption_colors(window, colors):
    if sys.platform != "win32" or QGuiApplication.platformName() != "windows":
        logger.debug("DWM caption colors require a native Windows window")
        return

    try:
        set_attribute = ctypes.windll.dwmapi.DwmSetWindowAttribute
        set_attribute.argtypes = (ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32)
        set_attribute.restype = ctypes.c_int32
        handle = int(window.winId())
        ground = ctypes.c_uint32(colorref(colors["surface_ground"]))
        text = ctypes.c_uint32(colorref(colors.get("caption_text", colors["text_primary"])))
        for attribute, value in ((DWMWA_CAPTION_COLOR, ground), (DWMWA_TEXT_COLOR, text),
                                 (DWMWA_BORDER_COLOR, ground)):
            result = set_attribute(handle, attribute, ctypes.byref(value), ctypes.sizeof(value))
            if result:
                logger.debug("DwmSetWindowAttribute(%d) returned %#010x", attribute,
                             result & 0xFFFFFFFF)
    except (AttributeError, OSError, ValueError):
        logger.debug("DWM caption colors are unavailable", exc_info=True)
