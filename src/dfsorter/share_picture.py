"""Geometry and choices for the picture of a shared clip."""

from dataclasses import dataclass
from fractions import Fraction

from .share_profiles import fit_web_size, video_geometry

ORIGINAL = "original"
NO_BARS = "no_bars"
STRETCHED = "stretched"
TARGET_RATIO = Fraction(16, 9)


@dataclass(frozen=True)
class Crop:
    width: int
    height: int
    x: int = 0
    y: int = 0


@dataclass(frozen=True)
class Picture:
    frame: Crop
    x_scale: Fraction
    y_scale: Fraction
    crop: Crop | None

    @classmethod
    def from_video(cls, video, samples):
        width, height, x_scale, y_scale = video_geometry(video)
        return cls(Crop(width, height), x_scale, y_scale, detect_bars(width, height, samples))

    def choices(self):
        choices = [ORIGINAL]
        if self.crop:
            choices.append(NO_BARS)
        picture = self.crop or self.frame
        ratio = (picture.width * self.x_scale) / (picture.height * self.y_scale)
        if 1 < ratio < TARGET_RATIO * Fraction(99, 100):
            choices.append(STRETCHED)
        return tuple(choices)

    def initial_choice(self, remember_stretch):
        if remember_stretch and STRETCHED in self.choices():
            return STRETCHED
        return NO_BARS if self.crop else ORIGINAL

    def output_size(self, choice, quality):
        picture = (self.crop or self.frame) if choice != ORIGINAL else self.frame
        width, height = picture.width * self.x_scale, picture.height * self.y_scale
        if choice == STRETCHED:
            width = height * TARGET_RATIO
        if quality == "web_1080p":
            if choice == ORIGINAL:
                return fit_web_size(width, height, picture.width, picture.height)
            width, height = nearest_even(width), nearest_even(height)
            return fit_web_size(width, height, width, height)
        if choice == ORIGINAL:
            return round(width), round(height)
        return nearest_even(width), nearest_even(height)


def nearest_even(value):
    return max(2, 2 * round(Fraction(value, 2)))


def _cut_axis(start, end, extent):
    trailing = extent - end
    if (
        (start + trailing) * 100 >= 2 * extent
        and min(start, trailing) * 100 >= extent
        and abs(start - trailing) * 100 <= max(400, extent)
    ):
        # Round outwards so the cut never removes detected picture pixels.
        offset = start // 2 * 2
        return offset, min((end + 1) // 2 * 2, extent // 2 * 2) - offset
    return 0, extent // 2 * 2


def detect_bars(width, height, samples):
    visible = [
        sample for sample in samples if sample is not None
        and 0 < sample.width <= width - sample.x and sample.x >= 0
        and 0 < sample.height <= height - sample.y and sample.y >= 0
    ]
    if len(visible) < 3:
        return None
    x, cut_width = _cut_axis(
        min(s.x for s in visible), max(s.x + s.width for s in visible), width,
    )
    y, cut_height = _cut_axis(
        min(s.y for s in visible), max(s.y + s.height for s in visible), height,
    )
    if (x, y, cut_width, cut_height) == (0, 0, width // 2 * 2, height // 2 * 2):
        return None
    return Crop(cut_width, cut_height, x, y)

@dataclass(frozen=True)
class PictureRequest:
    """A resolved choice, or the remembered preference while inspection is pending."""

    choice: str | None = None
    picture: Picture | None = None
    remember_stretch: bool = False
