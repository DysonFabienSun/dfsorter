import math
from pathlib import Path

import pytest
from PySide6.QtGui import QImageReader

MASCOT = Path(__file__).resolve().parents[1] / "resources/mascot"


def read_frames(name):
    reader = QImageReader(str(MASCOT / name))
    frames = {}
    for index in range(reader.imageCount()):
        assert reader.jumpToImage(index)
        frame = reader.read()
        assert not frame.isNull(), reader.errorString()
        assert frame.width() == frame.height()
        assert frame.width() not in frames
        frames[frame.width()] = frame
    return frames


@pytest.fixture(scope="module")
def icons():
    return read_frames("dfsorter.ico"), read_frames("dfsorter-dev.ico")


def srgb_to_linear(value):
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def srgb_to_oklab(red, green, blue):
    # The same sRGB-to-OKLab coefficients used in the DFDesign icon passes.
    r, g, b = map(srgb_to_linear, (red, green, blue))
    long = math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b)
    medium = math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b)
    short = math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)
    return (
        0.2104542553 * long + 0.7936177850 * medium - 0.0040720468 * short,
        1.9779984951 * long - 2.4285922050 * medium + 0.4505937099 * short,
        0.0259040371 * long + 0.7827717662 * medium - 0.8086757660 * short,
    )


def mean_color(frame):
    total_alpha = total_l = total_a = total_b = 0.0
    for y in range(frame.height()):
        for x in range(frame.width()):
            red, green, blue, alpha = frame.pixelColor(x, y).getRgbF()
            lightness, a, b = srgb_to_oklab(red, green, blue)
            total_alpha += alpha
            total_l += alpha * lightness
            total_a += alpha * a
            total_b += alpha * b
    # Summing a and b gives the chroma-weighted circular mean of hue.
    return math.degrees(math.atan2(total_b, total_a)) % 360, 100 * total_l / total_alpha


def test_release_and_dev_icon_frames(icons):
    for frames in icons:
        assert set(frames) == {16, 20, 24, 32, 48, 256}


@pytest.mark.parametrize("size", [16, 32])
def test_dev_icon_preserves_hue_and_changes_lightness(icons, size):
    release, dev = icons
    release_hue, release_lightness = mean_color(release[size])
    dev_hue, dev_lightness = mean_color(dev[size])
    assert abs(math.remainder(dev_hue - release_hue, 360)) <= 10
    assert abs(dev_lightness - release_lightness) >= 25
