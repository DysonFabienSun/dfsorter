"""Resolve the interface mode at application startup."""

import os
import sys

LITE_PAGES = ("Home", "Browse", "Config")


def valid_mode(value):
    return value if value in ("full", "lite") else None


def source_override():
    if not getattr(sys, "frozen", False):
        return valid_mode(os.environ.get("DFSORTER_INTERFACE"))
    return None


def is_lite(settings):
    return (source_override() or valid_mode(settings.get("interface_mode"))) == "lite"
