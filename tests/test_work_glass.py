from statistics import median
from time import perf_counter

import pytest
from PySide6.QtCore import QPoint, QSize, Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtTest import QTest
from test_interface_mode import app_root as app_root
from test_interface_mode import application as application
from test_interface_mode import open_window as open_window

from dfsorter import widgets
from dfsorter.catalogue import Catalogue
from dfsorter.theme import THEMES
from dfsorter.work_glass import build_glass_seed, glass_field


def test_glass_field_draws_warm_seed_within_frame_budget(application):
    colors = THEMES["dark"]
    thumbnail = QImage(320, 180, QImage.Format.Format_RGB32)
    thumbnail.fill(QColor("#3060c0"))
    size = QSize(1600, 1000)
    seed = build_glass_seed(thumbnail, colors)
    glass_field(seed, size, colors)

    timings = []
    for _ in range(5):
        start = perf_counter()
        field = glass_field(seed, size, colors)
        timings.append((perf_counter() - start) * 1000)

    assert field.size() == size
    elapsed = median(timings)
    print(f"1600×1000 glass field median: {elapsed:.2f} ms")
    assert elapsed <= 15


def test_glass_seed_builds_within_frame_budget():
    thumbnail = QImage(320, 180, QImage.Format.Format_RGB32)
    thumbnail.fill(QColor("#3060c0"))
    timings = []
    for _ in range(5):
        start = perf_counter()
        build_glass_seed(thumbnail, THEMES["dark"])
        timings.append((perf_counter() - start) * 1000)
    elapsed = median(timings)
    print(f"320×180 thumbnail seed median: {elapsed:.2f} ms")
    assert elapsed <= 10


def solid_thumbnail(color):
    thumbnail = QImage(160, 90, QImage.Format.Format_RGB32)
    thumbnail.fill(QColor(color))
    return thumbnail


def test_gray_thumbnail_keeps_base_violet():
    colors = THEMES["dark"]
    tint = build_glass_seed(solid_thumbnail("#808080"), colors)
    assert tint.getRgb()[:3] == pytest.approx(QColor(colors["work_surface"]).getRgb()[:3], abs=1)


def test_orange_thumbnail_caps_hue_turn_and_boosts_saturation():
    colors = THEMES["dark"]
    tint = build_glass_seed(solid_thumbnail("#E07020"), colors)
    assert tint.hslHueF() * 360 == pytest.approx(294, abs=1)
    assert tint.hslSaturationF() == pytest.approx(
        QColor(colors["work_surface"]).hslSaturationF() + 0.16, abs=0.01
    )


def test_blue_thumbnail_reaches_clip_hue():
    blue = "#3050E0"
    tint = build_glass_seed(solid_thumbnail(blue), THEMES["dark"])
    assert (tint.hslHueF() - QColor(blue).hslHueF()) * 360 == pytest.approx(0, abs=1)


def test_nearly_gray_thumbnail_turns_hue_less_than_ten_degrees():
    colors = THEMES["dark"]
    tint = build_glass_seed(solid_thumbnail("#84837F"), colors)
    hue_change = (tint.hslHueF() - QColor(colors["work_surface"]).hslHueF()) * 360
    assert 0 < hue_change < 10


def test_glass_field_is_flat_without_grain():
    colors = {**THEMES["dark"], "work_glass_grain": 0}
    tint = build_glass_seed(solid_thumbnail("#E07020"), colors)
    field = glass_field(tint, QSize(1600, 1000), colors)
    expected = QImage(field.size(), field.format())
    expected.fill(tint)
    assert field == expected


@pytest.fixture
def full_window_with_thumbnail(app_root, open_window, application):
    (app_root / "data/settings.yaml").write_text("theme: dark\ninterface_mode: full\n", encoding="utf-8")
    captures = app_root / "captures"
    captures.mkdir()
    catalogue = Catalogue(app_root / "data/dfsorter.db")
    folder = catalogue.add_folder(captures)
    paths = [captures / f"clip-{index}.mp4" for index in range(3)]
    for path in paths:
        path.touch()
    catalogue.ingest(folder, [{"path": str(path), "game": "VALORANT"} for path in paths])
    window = open_window()
    window.resize(1600, 1000)
    application.processEvents()
    window.library.setCurrentRow(0)
    QTest.qWait(50)
    clip = window.catalogue.clip(window.selected_id(window.library))
    thumbnail = QImage(168, 96, QImage.Format.Format_RGB32)
    thumbnail.fill(QColor("#0000FF"))
    window.thumbnails.ready.emit(clip["clip_id"], window.thumbnails.signature(clip), thumbnail)
    QTest.qWait(50)
    return window, clip


def test_switching_pages_keeps_clip_glass_seed(full_window_with_thumbnail, application, monkeypatch):
    window, clip = full_window_with_thumbnail
    ground = window.panel_ground
    assert ground.glass_seed is None
    window.browse_selected_id = clip["clip_id"]
    project = window.catalogue.save_project("Highlights")
    window.catalogue.batch_membership(project, [clip["clip_id"]], True)
    window.refresh_references()
    window.panel("Browse")
    window.refresh_work_glass()
    window.panel("Home")
    application.processEvents()
    seed = ground.glass_seed
    assert seed is not None
    assert ground.glass_source[0] == clip["clip_id"]

    def unexpected_seed(*args):
        pytest.fail("A page switch rebuilt the clip glass seed")

    monkeypatch.setattr(widgets, "build_glass_seed", unexpected_seed)
    for page in ("Session", "Config", "Home", "Browse", "Home", "Export", "Home", "Session", "Home"):
        previous = window.current_panel
        start = perf_counter()
        if page == "Export":
            # Fixture videos are empty, so enter Export without waiting for a decoded frame.
            window.panel(page, export_entry=True)
        else:
            window.navigate_panel(page)
        application.processEvents()
        QTest.qWait(30)
        print(f"{previous} → {page}: {(perf_counter() - start) * 1000:.0f} ms")
        assert window.current_panel == page
        if page in {"Browse", "Export"}:
            assert window.work_glass_clip_id == clip["clip_id"]
            assert ground.glass_source_available
        assert ground.glass_seed is seed


@pytest.mark.parametrize("page", ["Browse", "Editing", "Export"])
def test_glass_follows_clip_on_screen(full_window_with_thumbnail, page):
    window, clip = full_window_with_thumbnail
    first = clip["clip_id"]
    second = next(row["clip_id"] for row in window.catalogue.clips() if row["clip_id"] != first)
    window.catalogue.set_state("session", {"ids": [first, second], "index": 0})
    project = window.catalogue.save_project("Highlights")
    window.catalogue.batch_membership(project, [first, second], True)
    window.refresh_references()
    window.panel(page)
    ground = window.panel_ground
    for clip_id, color in ((first, "#0000FF"), (second, "#FF0000")):
        row = next(row for row in range(window.library.count())
                   if window.library.item(row).data(Qt.ItemDataRole.UserRole) == clip_id)
        window.library.setCurrentRow(row)
        assert window.work_glass_clip_id == clip_id
        current = window.catalogue.clip(clip_id)
        thumbnail = QImage(168, 96, QImage.Format.Format_RGB32)
        thumbnail.fill(QColor(color))
        window.thumbnails.ready.emit(clip_id, window.thumbnails.signature(current), thumbnail)
        QTest.qWait(30)
        assert ground.glass_source[0] == clip_id
        assert ground.glass_source_available


def test_only_clip_pages_paint_glass(full_window_with_thumbnail, application):
    window, clip = full_window_with_thumbnail
    flat = QColor("#1D1B28")
    for page in ("Home", "Session", "Config"):
        window.panel(page)
        application.processEvents()
        frame = window.content_panel
        pixel = frame.grab().toImage().pixelColor(QPoint(frame.width() - 20, 8))
        assert pixel.getRgb()[:3] == pytest.approx(flat.getRgb()[:3], abs=3)
    window.catalogue.set_state("session", {"ids": [clip["clip_id"]], "index": 0})
    window.panel("Editing")
    application.processEvents()
    frame = window.content_panel
    pixel = frame.grab().toImage().pixelColor(QPoint(frame.width() - 20, 8))
    assert pixel.blue() > flat.blue()


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_clip_covers_match_editing_surface(full_window_with_thumbnail, application, theme):
    window, clip = full_window_with_thumbnail
    if theme == "light":
        window.set_theme(theme, persist=False)
    window.catalogue.set_state("session", {"ids": [clip["clip_id"]], "index": 0})
    window.panel("Editing")
    application.processEvents()
    window.cancel_page_transition()
    frame = window.content_panel
    before = frame.grab().toImage()
    window.begin_page_transition("clip")
    try:
        for cover in (window.transition_cover, window.command_cover):
            assert cover.isVisible()
            point = QPoint(cover.width() - 18, 2)
            frame_point = frame.mapFromGlobal(cover.mapToGlobal(point))
            pixel = cover.grab().toImage().pixelColor(point)
            assert pixel.alpha() == 255
            assert pixel == before.pixelColor(frame_point)
            if theme == "light":
                assert pixel == QColor("#F8F6FF")
    finally:
        window.cancel_page_transition()
