from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton, QWidget

from dfsorter.catalogue import Catalogue
from dfsorter.onboarding import (
    OnboardingCard,
    TourOverlay,
    TourStep,
    WelcomeOverlay,
    callout_placement,
)
from dfsorter.theme import apply_theme, widget_colors
from dfsorter.thumbnails import ThumbnailCache
from dfsorter.ui import Window


class TourHost(QWidget):
    def __init__(self):
        super().__init__()
        self.settings = {}
        self.writes = []
        self.pages = []
        self.resize(1000, 700)
        self.targets = [QPushButton(str(i), self) for i in range(3)]
        for i, target in enumerate(self.targets):
            target.setGeometry(30, 50 + i * 60, 200, 40)

    def navigate_panel(self, name):
        self.pages.append(name)

    def save_settings(self):
        self.writes.append(self.settings.copy())


@pytest.fixture
def application():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def host(application):
    apply_theme(application, "dark")
    widget = TourHost()
    widget.show()
    yield widget
    widget.close()
    widget.deleteLater()


def start_tour(host, application):
    steps = [
        TourStep(str(i), lambda target=target: target, f"Step {i + 1}", "Body text")
        for i, target in enumerate(host.targets)
    ]
    tour = TourOverlay(host, steps, mode="lite", end_page="Home")
    tour.start()
    application.processEvents()
    application.processEvents()
    return tour


@pytest.mark.parametrize("header_height", [0, 32], ids=["welcome", "tour"])
def test_card_has_l_shaped_accent_ticks_at_outer_corners(host, header_height):
    card = OnboardingCard(host, header_height=header_height)
    card.resize(400, 150)
    card.show()
    image = card.grab().toImage()
    accent = QColor(widget_colors(card)["accent_default"])
    width, height = card.width(), card.height()
    dpr = image.devicePixelRatio()

    def pixel(x, y):
        return image.pixelColor(int((x + 0.5) * dpr), int((y + 0.5) * dpr))

    for offset in range(12):
        for thickness in range(2):
            assert pixel(offset, thickness) == accent
            assert pixel(thickness, offset) == accent
            assert pixel(width - 1 - offset, height - 1 - thickness) == accent
            assert pixel(width - 1 - thickness, height - 1 - offset) == accent


def test_tour_buttons_and_completion(host, application):
    tour = start_tour(host, application)
    assert tour.index == 0 and not tour.back.isEnabled()
    assert tour.target is host.targets[0]
    clicks = []
    host.targets[0].clicked.connect(lambda: clicks.append(True))
    QTest.mouseClick(tour, Qt.MouseButton.LeftButton, pos=tour.hole.center())
    assert not clicks
    assert tour.index == 0

    tour.next.click()
    application.processEvents()
    assert tour.index == 1 and tour.back.isEnabled()
    tour.back.click()
    application.processEvents()
    assert tour.index == 0
    for _ in range(2):
        tour.next.click()
        application.processEvents()
    assert tour.index == 2 and tour.next.text() == "Done"
    tour.next.click()
    assert host.pages == ["0", "1", "0", "1", "2", "Home"]
    assert host.writes == [{"tour_lite_seen": True}]
    assert not tour.isVisible()


@pytest.mark.parametrize("skip_with_key", [False, True])
def test_tour_keys_and_hidden_target(host, application, skip_with_key):
    host.targets[1].hide()
    tour = start_tour(host, application)
    QTest.keyClick(tour, Qt.Key.Key_Right)
    application.processEvents()
    application.processEvents()
    assert tour.index == 2 and tour.count.text() == "3 / 3"
    QTest.keyClick(tour, Qt.Key.Key_Left)
    application.processEvents()
    application.processEvents()
    assert tour.index == 0
    QTest.keyClick(tour, Qt.Key.Key_Return)
    application.processEvents()
    application.processEvents()
    assert tour.index == 2
    if skip_with_key:
        QTest.keyClick(tour, Qt.Key.Key_Escape)
    else:
        tour.skip.click()
    assert host.writes == [{"tour_lite_seen": True}]
    assert not tour.isVisible()


@pytest.mark.parametrize(("x", "y", "side"), [
    (50, 300, "right"), (650, 500, "above"), (650, 80, "below"), (650, 310, "left"),
])
def test_callout_placement(x, y, side):
    bounds = QRect(0, 0, 1000, 700)
    hole = QRect(x, y, 200, 140)
    actual_side, card = callout_placement(bounds, hole, QSize(400, 300))
    assert actual_side == side
    assert not hole.intersects(card)
    assert bounds.adjusted(12, 12, -12, -12).contains(card)


def test_tour_hole_tracks_resize_and_move(host, application):
    tour = start_tour(host, application)
    host.resize(900, 600)
    host.targets[0].move(QPoint(90, 125))
    host.targets[0].resize(180, 32)
    application.processEvents()
    assert tour.rect() == host.rect()
    assert tour.hole == QRect(86, 121, 188, 40)
    tour.finish()


def test_tour_hole_unites_target_widgets(host, application):
    targets = host.targets[:2]
    tour = TourOverlay(
        host, [TourStep("0", lambda: targets, "Combined", "Body")], mode="full", end_page="Home"
    )
    tour.start()
    application.processEvents()
    expected = targets[0].geometry().united(targets[1].geometry())
    assert tour.hole == expected.adjusted(-4, -4, 4, 4)
    targets[1].setGeometry(35, 175, 220, 40)
    application.processEvents()
    assert tour.hole == QRect(26, 46, 233, 173)
    tour.finish()


def test_tour_thumbnail_note_tracks_pending_work(host, tmp_path):
    cache = host.thumbnails = ThumbnailCache(tmp_path, host)
    host.library_panel = host.targets[0]
    video = tmp_path / "clip.mp4"
    video.touch()
    cache.pause()
    steps = (
        TourStep("Home", lambda: host.library_panel, "Library", "Body"),
        TourStep("Browse", lambda: host.targets[1], "Preview", "Body"),
        TourStep("Config", lambda: host.targets[2], "Games", "Body"),
    )
    tour = TourOverlay(host, steps, mode="lite", end_page="Home")
    tour.start()
    QTest.qWait(20)
    assert tour.target is host.library_panel
    assert tour.thumbnail_note.isHidden()
    cache.request({"clip_id": "clip", "source_path": str(video)})
    QTest.qWait(20)
    assert tour.thumbnail_note.isVisible()
    tour.next.click()
    QTest.qWait(20)
    assert tour.target is host.targets[1]
    assert tour.thumbnail_note.isVisible()
    cache.retain(set())
    QTest.qWait(20)
    assert tour.thumbnail_note.isHidden()
    cache.pause()
    cache.request({"clip_id": "clip", "source_path": str(video)})
    QTest.qWait(20)
    assert tour.thumbnail_note.isVisible()
    tour.next.click()
    QTest.qWait(20)
    assert tour.target is host.targets[2]
    assert tour.thumbnail_note.isHidden()
    tour.finish()
    cache.close()


@pytest.mark.parametrize("nvidia", [True, False])
def test_welcome_folder_actions(host, nvidia):
    folder = Path("Recordings")
    calls = []
    host.catalogue = SimpleNamespace(folders=lambda: [])

    def choose_folder(*, dialog_parent, on_added):
        calls.append(dialog_parent)
        on_added(folder)

    host.folder_controller = SimpleNamespace(
        suggested_nvidia_root=lambda folders: folder if nvidia else None,
        add_nvidia_folder=lambda: folder,
        add_folder=choose_folder,
    )
    welcome = WelcomeOverlay(host, lambda: None)
    assert welcome.add.text() == ("Add folder" if nvidia else "Choose folder…")
    assert welcome.badge.isVisible() == nvidia
    welcome.add.click()
    assert welcome.add.text() == "Added" and not welcome.add.isEnabled()
    assert welcome.path.text() == str(folder)
    assert len(calls) == (0 if nvidia else 1)
    welcome.other.click()
    assert calls[-1] is welcome.card
    assert len(calls) == (1 if nvidia else 2)
    welcome.skip_setup()


@pytest.mark.parametrize("nvidia", [True, False], ids=["nvidia", "added"])
def test_welcome_folder_path_stays_on_one_line(host, application, nvidia):
    directory = r"E:\2. Library\Game Recordings With Spaces\Other Capture Folders\NVIDIA"
    host.catalogue = SimpleNamespace(folders=lambda: [])
    host.folder_controller = SimpleNamespace(
        suggested_nvidia_root=lambda folders: directory if nvidia else None,
    )
    welcome = WelcomeOverlay(host, lambda: None)
    if not nvidia:
        welcome.folder_added(directory)
    application.processEvents()

    path = welcome.path
    assert path.height() == path.fontMetrics().height()
    assert path.text().endswith("NVIDIA")
    assert "…" in path.text()
    assert path.toolTip() == directory
    if nvidia:
        assert welcome.badge.x() == path.geometry().right() + 1 + 8
        assert welcome.badge.geometry().center().y() == path.geometry().center().y()
    welcome.skip_setup()


@pytest.mark.parametrize("action", ["escape", "skip", "start"])
def test_welcome_exit(host, application, action):
    host.catalogue = SimpleNamespace(folders=lambda: [])
    host.folder_controller = SimpleNamespace(suggested_nvidia_root=lambda folders: None)
    tours = []
    welcome = WelcomeOverlay(host, lambda: tours.append(start_tour(host, application)))
    if action == "escape":
        QTest.keyClick(welcome, Qt.Key.Key_Escape)
    elif action == "skip":
        welcome.skip.click()
    else:
        welcome.start.click()
    assert not welcome.isVisible()
    if action == "start":
        assert not host.writes and len(tours) == 1
        assert tours[0].index == 0 and tours[0].target is host.targets[0]
        tours[0].finish()
    else:
        assert not tours and host.writes == [{"tour_lite_seen": True}]


@pytest.fixture
def open_app(application, tmp_path, monkeypatch, close_window):
    monkeypatch.delenv("DFSORTER_INTERFACE", raising=False)
    monkeypatch.setattr(Window, "rescan", lambda self: None)
    (tmp_path / "data").mkdir()
    windows = []

    def open_window(mode, *, populated=False):
        if populated:
            catalogue = Catalogue(tmp_path / "data/dfsorter.db")
            folder = catalogue.add_folder(tmp_path)
            catalogue.ingest(folder, [{"path": str(tmp_path / "clip.mp4"), "game": None}])
        window = Window(tmp_path, settings_state=({"interface_mode": mode, "theme": "dark"}, None))
        window.show()
        application.processEvents()
        windows.append(window)
        return window

    yield open_window
    for window in windows:
        close_window(window, application)


@pytest.mark.parametrize("populated", [True, False], ids=["populated", "empty"])
def test_lite_tour_walks_real_pages(open_app, application, populated):
    window = open_app("lite", populated=populated)
    tour = window.start_lite_tour()
    expected = [
        ("Home", window.library_panel),
        ("Browse", window.browse.preview_panel),
        ("Browse", window.browse.verdict_switch),
        ("Browse", window.browse.share_panel),
        ("Config", window.nav["Config"]),
        ("Home", window.interface_mode_switch),
    ]
    for index, (page, target) in enumerate(expected):
        for _ in range(150):
            if tour.target is target:
                break
            QTest.qWait(10)
        assert tour.index == index
        assert tour.target is target
        assert window.current_panel == page
        target_rect = QRect(target.mapToGlobal(QPoint()) - tour.mapToGlobal(QPoint()), target.size())
        assert tour.hole == target_rect.adjusted(-4, -4, 4, 4)
        assert tour.rect().contains(tour.card.geometry())
        tour.next.click()
    assert window.current_panel == "Home"
    assert not tour.isVisible()
    assert window.settings["tour_lite_seen"] is True


@pytest.mark.parametrize("mode", ["lite", "full"])
def test_guided_tour_settings_action(open_app, application, mode):
    window = open_app(mode)
    actions = window.settings_menu.actions()
    labels = [action.text() for action in actions]
    if mode == "lite":
        index = labels.index("Guided tour")
        assert labels[index + 1] == "Reset window and panes"
        actions[index].trigger()
        application.processEvents()
        tour = window.findChild(TourOverlay)
        assert tour.isVisible() and tour.index == 0
        assert window.findChild(WelcomeOverlay) is None
        tour.finish()
    else:
        assert "Guided tour" not in labels
