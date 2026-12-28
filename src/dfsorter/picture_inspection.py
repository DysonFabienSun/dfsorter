"""Cancellable inspection of the picture used for Share."""

import logging
import math
import re
import sqlite3
from dataclasses import asdict
from fractions import Fraction
from pathlib import Path

from .app_paths import tool
from .share_picture import Crop, Picture
from .sharing import probe, run_process

RULE_VERSION = 2
SAMPLE_POINTS = (0.1, 0.3, 0.5, 0.7, 0.9)
CROP_METADATA = re.compile(rb"^lavfi\.cropdetect\.(w|h|x|y)=(-?\d+)\s*$", re.MULTILINE)


def file_identity(path):
    stat = path.stat()
    return stat.st_size, stat.st_mtime_ns


def _sample_picture(executable, path, stream_index, time, cancelled):
    metadata = run_process([
        executable, "-hide_banner", "-loglevel", "error", "-nostdin",
        "-threads", "2", "-ss", str(time), "-i", str(path), "-map", f"0:{stream_index}",
        "-frames:v", "3", "-vf", "cropdetect=0.0941176:2:0:0,metadata=mode=print:file=-",
        "-an", "-f", "null", "-",
    ], cancelled)
    fields = {key: int(value) for key, value in CROP_METADATA.findall(metadata)}
    if fields and fields[b"w"] > 0 and fields[b"h"] > 0:
        return Crop(fields[b"w"], fields[b"h"], fields[b"x"], fields[b"y"])
    return None


def inspect_picture(path, catalogue=None, cancelled=lambda: False, *, info=None, expected_identity=None):
    """Return a valid picture or None on failure. Cancellation propagates."""
    try:
        if cancelled():
            raise InterruptedError()
        path = Path(path).resolve()
        identity = file_identity(path)
        if expected_identity is not None and identity != expected_identity:
            raise OSError("Source changed before picture inspection")
        if catalogue:
            cached = catalogue.cached_picture(path, identity, RULE_VERSION)
            if cached is not None:
                return Picture(
                    Crop(**cached["frame"]), Fraction(cached["x_scale"]), Fraction(cached["y_scale"]),
                    Crop(**cached["crop"]) if cached["crop"] else None,
                )
        executable = tool("ffmpeg")
        if not executable:
            raise OSError("FFmpeg is unavailable")
        if info is None:
            info = probe(path, cancelled)
        video = next(stream for stream in info["streams"] if stream["codec_type"] == "video")
        duration = float(info["format"]["duration"])
        if not math.isfinite(duration) or duration <= 0:
            raise ValueError("Invalid video duration")
        samples = [
            _sample_picture(executable, path, video["index"], duration * point, cancelled)
            for point in SAMPLE_POINTS
        ]
        picture = Picture.from_video(video, samples)
        if cancelled():
            raise InterruptedError()
        if file_identity(path) != identity:
            raise OSError("Source changed during picture inspection")
        if catalogue:
            result = asdict(picture)
            result.update(x_scale=str(picture.x_scale), y_scale=str(picture.y_scale))
            catalogue.cache_picture(path, identity, RULE_VERSION, result)
        return picture
    except InterruptedError:
        raise
    except (OSError, ValueError, TypeError, KeyError, StopIteration, sqlite3.Error):
        logging.warning("Share picture inspection failed for %s", path, exc_info=True)
        return None
