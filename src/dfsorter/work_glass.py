from functools import lru_cache

from PySide6.QtCore import QPoint, QPointF, QRect, QSize, Qt
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPixmap, qRgb

# Match the proportions of the reference working area at a 1600 × 1000 window.
_SEED_SIZE = QSize(16, 18)


def build_glass_seed(thumbnail, colors):
    seed = _toned_seed(thumbnail, colors)
    half_width, half_height = seed.width() // 2, seed.height() // 2
    text_luminance = _relative_luminance(QColor(colors["text_secondary"]))
    luminance_limit = (text_luminance + 0.05) / 4.5 - 0.05
    return tuple(
        _clamp_corner(
            _corner_color(seed, QRect(x, y, half_width, half_height), colors["work_glass_corner_boost"]),
            luminance_limit,
        )
        for y in (0, half_height)
        for x in (0, half_width)
    )


def _toned_seed(thumbnail, colors):
    seed = _saturation_adjusted_seed(thumbnail, _SEED_SIZE, colors)
    _tone_seed(seed, colors)
    return seed


def glass_field(seed, size, colors):
    veil = QColor(colors["work_glass_veil"])
    field = QImage(size, QImage.Format.Format_RGB32)
    if seed is None:
        field.fill(veil)
    painter = QPainter(field)
    if seed is not None:
        _draw_corner_gradient(painter, size, seed)
        veil.setAlphaF(colors["work_glass_veil_opacity"])
        painter.fillRect(field.rect(), veil)
    if colors["work_glass_grain"]:
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Overlay)
        painter.setOpacity(colors["work_glass_grain"])
        painter.drawTiledPixmap(field.rect(), _grain_tile())
    painter.end()
    return field


def _corner_color(seed, quarter, boost):
    pixels = [
        seed.pixelColor(x, y).getRgb()[:3]
        for y in range(quarter.top(), quarter.bottom() + 1)
        for x in range(quarter.left(), quarter.right() + 1)
    ]
    average = QColor(*(round(sum(channel) / len(pixels)) for channel in zip(*pixels)))
    hue, saturation, lightness, _ = average.getHslF()
    return QColor.fromHslF(hue, min(1, saturation * boost), lightness)


def _relative_luminance(color):
    # Measure the 8-bit RGB channels used by the field renderer.
    red, green, blue = (
        channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4
        for channel in (value / 255 for value in color.getRgb()[:3])
    )
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def _clamp_corner(color, luminance_limit):
    if _relative_luminance(color) <= luminance_limit:
        return color
    hue, saturation, upper, _ = color.getHslF()
    lower = 0.0
    for _ in range(12):
        midpoint = (lower + upper) / 2
        if _relative_luminance(QColor.fromHslF(hue, saturation, midpoint)) <= luminance_limit:
            lower = midpoint
        else:
            upper = midpoint
    return QColor.fromHslF(hue, saturation, lower)


def _draw_corner_gradient(painter, size, corners):
    top_left, top_right, bottom_left, bottom_right = (color.getRgb()[:3] for color in corners)
    gradient = QLinearGradient(QPointF(0.5, 0), QPointF(max(1.5, size.width() - 0.5), 0))
    last_row = max(1, size.height() - 1)
    for y in range(size.height()):
        fraction = y / last_row
        gradient.setColorAt(0, _interpolate_color(top_left, bottom_left, fraction))
        gradient.setColorAt(1, _interpolate_color(top_right, bottom_right, fraction))
        painter.fillRect(0, y, size.width(), 1, gradient)


def _interpolate_color(top, bottom, fraction):
    return QColor(*(round(start + (end - start) * fraction) for start, end in zip(top, bottom)))


def _saturation_adjusted_seed(thumbnail, size, colors):
    width, height = thumbnail.width(), thumbnail.height()
    aspect = size.width() / size.height()
    crop_width, crop_height = min(width, round(height * aspect)), min(height, round(width / aspect))
    crop_width, crop_height = max(1, crop_width), max(1, crop_height)
    crop = thumbnail.copy(QRect(QPoint((width - crop_width) // 2, (height - crop_height) // 2),
                                QSize(crop_width, crop_height))).convertToFormat(QImage.Format.Format_RGB32)
    seed = crop.scaled(size, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    width, height = size.width(), size.height()
    for y in range(height):
        for x in range(width):
            hue, saturation, lightness, _ = seed.pixelColor(x, y).getHslF()
            saturation = min(1, saturation * colors["work_glass_saturation"])
            seed.setPixelColor(x, y, QColor.fromHslF(hue, saturation, lightness))

    return seed


def _tone_seed(seed, colors):
    width = seed.width()
    count = width * seed.height()
    sampled = (
        seed.pixelColor(index % width, index // width).getRgbF() for index in range(0, count, 4)
    )
    mean = sum(0.2126 * r + 0.7152 * g + 0.0722 * b for r, g, b, _ in sampled) / len(range(0, count, 4))
    target = colors["work_glass_luma"]
    if mean > target:
        scale, offset = max(0.08, target / mean), 0
    else:
        offset = min(0.5, (target - mean) / (1 - mean))
        scale = 1 - offset

    hue = QColor(colors["work_glass_hue"]).getRgbF()[:3]
    hue_lum = _luminosity(*hue)
    mix = colors["work_glass_hue_mix"]
    for y in range(seed.height()):
        for x in range(width):
            adjusted = tuple(scale * channel + offset for channel in seed.pixelColor(x, y).getRgbF()[:3])
            lum = _luminosity(*adjusted)
            tinted = _set_luminosity(hue, lum, hue_lum)
            pixel = (round(255 * (channel + mix * (tint - channel))) for channel, tint in zip(adjusted, tinted))
            seed.setPixel(x, y, qRgb(*pixel))


def _luminosity(red, green, blue):
    # W3C Lum for nonseparable blending, distinct from Rec. 709 normalization.
    return 0.30 * red + 0.59 * green + 0.11 * blue


def _set_luminosity(color, lum, original_lum):
    shifted = tuple(channel + lum - original_lum for channel in color)
    low, high = min(shifted), max(shifted)
    if low < 0:
        shifted = tuple(lum + (channel - lum) * lum / (lum - low) for channel in shifted)
    if high > 1:
        shifted = tuple(lum + (channel - lum) * (1 - lum) / (high - lum) for channel in shifted)
    return shifted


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
