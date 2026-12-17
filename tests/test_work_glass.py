from statistics import median
from time import perf_counter

from PySide6.QtCore import QSize
from PySide6.QtGui import QColor, QImage
from test_interface_mode import application as application

from dfsorter.theme import THEMES
from dfsorter.work_glass import build_glass_seed, glass_field


def test_glass_field_scales_warm_seed_within_frame_budget(application):
    colors = THEMES["dark"]
    thumbnail = QImage(320, 180, QImage.Format.Format_RGB32)
    thumbnail.fill(QColor("#3060c0"))
    size = QSize(1600, 1000)
    seed = build_glass_seed(thumbnail, colors)
    assert max(seed.width(), seed.height()) == 160
    glass_field(seed, size, colors)

    timings = []
    for _ in range(5):
        start = perf_counter()
        field = glass_field(seed, size, colors)
        timings.append((perf_counter() - start) * 1000)

    assert field.size() == size
    elapsed = median(timings)
    print(f"1600×1000 glass field median: {elapsed:.2f} ms")
    assert elapsed < 15
