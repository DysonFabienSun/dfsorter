from functools import lru_cache

from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap, qRgb

# Match the proportions of the reference working area at a 1600 × 1000 window.
_SEED_SIZE = QSize(27, 32)


def build_glass_seed(thumbnail, colors):
    seed = _desaturated_seed(thumbnail, _SEED_SIZE, colors)
    _tone_seed(seed, colors)
    return seed


def glass_field(seed, size, colors):
    veil = QColor(colors["work_glass_veil"])
    if seed is None:
        field = QImage(size, QImage.Format.Format_RGB32)
        field.fill(veil)
    else:
        field = seed.scaled(size, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    painter = QPainter(field)
    if seed is not None:
        veil.setAlphaF(colors["work_glass_veil_opacity"])
        painter.fillRect(field.rect(), veil)
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Overlay)
    painter.setOpacity(colors["work_glass_grain"])
    painter.drawTiledPixmap(field.rect(), _grain_tile())
    painter.end()
    return field


def _desaturated_seed(thumbnail, size, colors):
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
            seed.setPixelColor(x, y, QColor.fromHslF(hue, saturation * colors["work_glass_saturation"], lightness))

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
