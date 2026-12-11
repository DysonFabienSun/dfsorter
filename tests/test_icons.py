import os
import subprocess
import sys
from textwrap import dedent

import pytest
from PySide6.QtCore import QSize
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from dfsorter import widgets
from dfsorter.theme import COLORS, apply_theme
from dfsorter.widgets import ICONS, _render_icon_pixmap


def eager_icon(name, color=None, fill=False, size=24, y_offset=0, right_padding=0, dpr=None):
    result = QIcon()
    source = (ICONS / f"{name}.svg").read_bytes()
    for mode, state, tint in [
        (QIcon.Mode.Normal, QIcon.State.Off, color or COLORS["text_secondary"]),
        (QIcon.Mode.Active, QIcon.State.Off, color or COLORS["text_primary"]),
        (QIcon.Mode.Normal, QIcon.State.On, color or COLORS["accent_default"]),
        (QIcon.Mode.Active, QIcon.State.On, color or COLORS["accent_hover"]),
        (QIcon.Mode.Disabled, QIcon.State.Off, COLORS["text_disabled"]),
        (QIcon.Mode.Disabled, QIcon.State.On, COLORS["text_disabled"]),
    ]:
        for scale in (dpr,) if dpr is not None else (1, 2, 3):
            pixmap = _render_icon_pixmap(source, tint, fill, size, y_offset, right_padding, scale)
            result.addPixmap(pixmap, mode, state)
    return result


@pytest.fixture
def application():
    application = QApplication.instance() or QApplication([])
    original_mode = application.property("appearanceMode")
    widgets.icon.cache_clear()
    apply_theme(application, "dark")
    yield application
    widgets.icon.cache_clear()
    apply_theme(application, original_mode or "light")


@pytest.mark.parametrize("name", ["play", "settings", "triangle-alert", "undo-2", "grip-vertical"])
@pytest.mark.parametrize(
    "options",
    [
        {},
        {"color": "#386caf"},
        {"fill": True},
        {"y_offset": -2},
        {"right_padding": 4},
        {"dpr": 1.25},
    ],
    ids=["default", "color", "fill", "y-offset", "right-padding", "fractional-dpr"],
)
def test_lazy_icon_matches_eager_icon(application, name, options):
    lazy = widgets.icon(name, **options)
    eager = eager_icon(name, **options)
    for mode in (QIcon.Mode.Selected, QIcon.Mode.Normal, QIcon.Mode.Active, QIcon.Mode.Disabled):
        for state in (QIcon.State.Off, QIcon.State.On):
            assert lazy.availableSizes(mode, state) == eager.availableSizes(mode, state)
            for edge in (12, 16, 24, 32):
                size = QSize(edge, edge)
                for ratio in (1.0, 1.25, 2.0):
                    actual = lazy.pixmap(size, ratio, mode, state)
                    expected = eager.pixmap(size, ratio, mode, state)
                    assert actual.toImage() == expected.toImage(), (mode, state, edge, ratio)
                    assert actual.devicePixelRatio() == expected.devicePixelRatio()


def test_icon_renders_only_requested_pair(application, monkeypatch):
    scales = []

    def count_render(source, tint, fill, size, y_offset, right_padding, scale):
        scales.append(scale)
        return _render_icon_pixmap(source, tint, fill, size, y_offset, right_padding, scale)

    monkeypatch.setattr(widgets, "_render_icon_pixmap", count_render)
    lazy = widgets.icon("settings")
    assert scales == []
    assert not lazy.pixmap(24, 24, QIcon.Mode.Normal, QIcon.State.Off).isNull()
    assert scales == [1, 2, 3]
    assert not lazy.pixmap(16, 16, QIcon.Mode.Normal, QIcon.State.Off).isNull()
    assert scales == [1, 2, 3]


def test_icon_copies_detach_and_release_their_engines(tmp_path):
    script = dedent("""
        import gc
        import sys
        import weakref

        from PySide6.QtCore import QSize, Qt
        from PySide6.QtGui import QIcon, QPixmap
        from PySide6.QtWidgets import QApplication

        from dfsorter import widgets

        app = QApplication([])
        extra = QPixmap(8, 8)
        extra.fill(Qt.GlobalColor.red)
        filename = sys.argv[1]
        assert extra.save(filename)
        clone_refs = []
        clone = widgets.LazySvgIconEngine.clone

        def track_clone(engine):
            copy = clone(engine)
            clone_refs.append(weakref.ref(copy))
            return copy

        widgets.LazySvgIconEngine.clone = track_clone
        selected, active, disabled = QIcon.Mode.Selected, QIcon.Mode.Active, QIcon.Mode.Disabled
        off, on = QIcon.State.Off, QIcon.State.On
        size = QSize(8, 8)

        for _ in range(20):
            base = widgets.icon("settings")
            copy = QIcon(base)
            copy.addPixmap(extra, selected, off)
            assert base.availableSizes(selected, off) == []
            assert copy.availableSizes(selected, off) == [size]
            del base
            widgets.icon.cache_clear()
            gc.collect()

            second_copy = QIcon(copy)
            second_copy.addFile(filename, size, active, on)
            del copy
            gc.collect()
            assert second_copy.pixmap(size, selected, off).toImage() == extra.toImage()
            assert second_copy.pixmap(size, active, on).toImage() == extra.toImage()
            assert not second_copy.pixmap(24, 24, disabled, on).isNull()
            del second_copy
            gc.collect()

        assert len(clone_refs) == 40
        assert all(ref() is None for ref in clone_refs)
        """)
    result = subprocess.run(
        [sys.executable, "-X", "faulthandler", "-c", script, str(tmp_path / "extra.png")],
        env={**os.environ, "QT_QPA_PLATFORM": "offscreen"},
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, (result.returncode, result.stdout, result.stderr)
