from functools import lru_cache
from math import atan2, cos, sin, tau

from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap, qRgb

# Match the proportions of the reference working area at a 1600 × 1000 window.
_SEED_SIZE = QSize(16, 18)


def build_glass_seed(thumbnail, colors):
    seed = _thumbnail_seed(thumbnail)
    hue_x = hue_y = chroma_sum = lightness_sum = 0.0
    for y in range(seed.height()):
        for x in range(seed.width()):
            hue, saturation, lightness, _ = seed.pixelColor(x, y).getHslF()
            lightness_sum += lightness
            if hue >= 0:
                chroma = saturation * (1 - abs(2 * lightness - 1))
                hue_x += chroma * cos(tau * hue)
                hue_y += chroma * sin(tau * hue)
                chroma_sum += chroma

    base = QColor(colors["work_surface"])
    if chroma_sum == 0:
        return base

    count = seed.width() * seed.height()
    mean_chroma = chroma_sum / count
    mean_lightness = lightness_sum / count
    weight = min(1.0, mean_chroma / colors["work_glass_full_chroma"])

    base_hue, base_saturation, base_lightness, _ = base.getHslF()
    clip_hue = atan2(hue_y, hue_x) / tau
    # Measure the shortest signed distance in turns, with a positive half-turn.
    hue_distance = 0.5 - (base_hue - clip_hue + 0.5) % 1.0
    hue_cap = colors["work_glass_hue_cap"] / 360
    hue = (base_hue + max(-hue_cap, min(hue_cap, hue_distance)) * weight) % 1.0
    saturation = min(1.0, base_saturation + colors["work_glass_saturation_gain"] * weight)
    lightness = base_lightness + colors["work_glass_lightness_gain"] * (
        mean_lightness - colors["work_glass_lightness_pivot"]
    )
    lightness = max(colors["work_glass_lightness_min"], min(colors["work_glass_lightness_max"], lightness))
    return QColor.fromHslF(hue, saturation, lightness)


def _thumbnail_seed(thumbnail):
    width, height = thumbnail.width(), thumbnail.height()
    aspect = _SEED_SIZE.width() / _SEED_SIZE.height()
    crop_width = max(1, min(width, round(height * aspect)))
    crop_height = max(1, min(height, round(width / aspect)))
    origin = QPoint((width - crop_width) // 2, (height - crop_height) // 2)
    crop = thumbnail.copy(QRect(origin, QSize(crop_width, crop_height))).convertToFormat(QImage.Format.Format_RGB32)
    return crop.scaled(_SEED_SIZE, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)


def glass_field(seed, size, colors):
    field = QImage(size, QImage.Format.Format_RGB32)
    field.fill(seed if seed is not None else QColor(colors["work_surface"]))
    if seed is not None and colors["work_glass_grain"]:
        painter = QPainter(field)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Overlay)
        painter.setOpacity(colors["work_glass_grain"])
        painter.drawTiledPixmap(field.rect(), _grain_tile())
        painter.end()
    return field


@lru_cache(maxsize=1)
def _grain_tile():
    tile = QImage(128, 128, QImage.Format.Format_RGB32)
    seed = 7
    for y in range(tile.height()):
        for x in range(tile.width()):
            seed = (seed * 16807) % 2147483647
            shade = seed % 256
            tile.setPixel(x, y, qRgb(shade, shade, shade))
    return QPixmap.fromImage(tile)
