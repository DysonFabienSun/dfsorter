from functools import lru_cache
from math import atan2, cos, sin, tau

from PySide6.QtCore import QPoint, QPointF, QRect, QSize, Qt
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPixmap, qRgb

# Match the proportions of the reference working area at a 1600 × 1000 window.
_SEED_SIZE = QSize(32, 36)
_HUE_BIN_COUNT = 12


def build_glass_seed(thumbnail, colors):
    seed = _thumbnail_seed(thumbnail)
    hue_x = hue_y = chroma_sum = 0.0
    lightnesses = []
    hue_bins = [[0.0, 0.0, 0.0, 0] for _ in range(_HUE_BIN_COUNT)]
    for y in range(seed.height()):
        for x in range(seed.width()):
            hue, saturation, lightness, _ = seed.pixelColor(x, y).getHslF()
            lightnesses.append(lightness)
            if hue >= 0:
                chroma = saturation * (1 - abs(2 * lightness - 1))
                weighted_x = chroma * cos(tau * hue)
                weighted_y = chroma * sin(tau * hue)
                hue_x += weighted_x
                hue_y += weighted_y
                chroma_sum += chroma

                hue_bin = hue_bins[int(hue * _HUE_BIN_COUNT) % _HUE_BIN_COUNT]
                hue_bin[0] += chroma
                hue_bin[1] += weighted_x
                hue_bin[2] += weighted_y
                hue_bin[3] += 1

    count = len(lightnesses)
    mean_chroma = chroma_sum / count
    clip_hue = atan2(hue_y, hue_x) / tau
    lightnesses.sort()
    third = count // 3
    bright = sum(lightnesses[-third:]) / third
    dark = sum(lightnesses[:third]) / third

    base = QColor(colors["work_surface"]).getHslF()
    main = _nudge(base, clip_hue, mean_chroma, bright, colors)
    second_hue, second_chroma = _second_tone(hue_bins, count, clip_hue, mean_chroma, colors)
    second = _nudge(base, second_hue, second_chroma, dark, colors)
    if abs(main.lightnessF() - second.lightnessF()) < colors["work_glass_tone_spread"]:
        main.setHslF(
            main.hslHueF(), main.hslSaturationF(),
            min(colors["work_glass_lightness_max"], main.lightnessF() + 0.025),
        )
        second.setHslF(
            second.hslHueF(), second.hslSaturationF(),
            max(colors["work_glass_lightness_min"], second.lightnessF() - 0.02),
        )
    return main, second


def _second_tone(hue_bins, count, clip_hue, mean_chroma, colors):
    # Only the strongest bin and the next eligible bin affect a two-color field.
    strongest, *remaining = sorted(hue_bins, key=lambda hue_bin: hue_bin[0], reverse=True)
    top_weight, top_x, top_y, _ = strongest
    top_hue = atan2(top_y, top_x) / tau
    min_weight = top_weight * colors["work_glass_palette_min_share"]
    separation = colors["work_glass_palette_separation"] / 360
    for weight, hue_x, hue_y, pixels in remaining:
        if weight <= 0 or weight < min_weight:
            break
        hue = atan2(hue_y, hue_x) / tau
        if abs(_hue_distance(top_hue, hue)) >= separation:
            share = pixels / count
            chroma = max(weight / pixels * min(1.0, 4 * share), mean_chroma * 0.5)
            return hue, chroma
    return clip_hue, mean_chroma * 0.4


def _hue_distance(start, end):
    # Measure the shortest signed distance in turns, with a positive half-turn.
    return 0.5 - (start - end + 0.5) % 1.0


def _nudge(base, clip_hue, chroma, light, colors):
    base_hue, base_saturation, base_lightness, _ = base
    weight = min(1.0, chroma / colors["work_glass_full_chroma"])
    hue_distance = _hue_distance(base_hue, clip_hue)
    hue_cap = colors["work_glass_hue_cap"] / 360
    hue = (base_hue + max(-hue_cap, min(hue_cap, hue_distance)) * weight) % 1.0
    saturation = min(1.0, base_saturation + colors["work_glass_saturation_gain"] * weight)
    lightness = base_lightness + colors["work_glass_lightness_gain"] * (light - colors["work_glass_lightness_pivot"])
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
    if seed is None:
        field.fill(QColor(colors["work_surface"]))
        return field

    painter = QPainter(field)
    width, height = size.width(), size.height()
    gradient = QLinearGradient(QPointF(0, 0), QPointF(width, height))
    gradient.setColorAt(0, seed[0])
    gradient.setColorAt(1, seed[1])
    painter.fillRect(field.rect(), gradient)

    streak = QLinearGradient(QPointF(0.2 * width, 0), QPointF(0.75 * width, 0.55 * height))
    transparent_white = QColor(255, 255, 255, 0)
    for stop in (0, 0.38, 0.62, 1):
        streak.setColorAt(stop, transparent_white)
    streak.setColorAt(0.5, QColor(255, 255, 255, colors["work_glass_streak_alpha"]))
    painter.fillRect(field.rect(), streak)

    edge_height = 3
    edge = QLinearGradient(QPointF(0, 0), QPointF(0, edge_height))
    edge.setColorAt(0, QColor(255, 255, 255, colors["work_glass_edge_alpha"]))
    edge.setColorAt(1, transparent_white)
    painter.fillRect(QRect(0, 0, width, edge_height), edge)

    if colors["work_glass_grain"]:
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
