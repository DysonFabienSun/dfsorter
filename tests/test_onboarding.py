from types import SimpleNamespace

import pytest
from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton, QWidget

from dfsorter.onboarding import TourOverlay, TourStep, WelcomeOverlay, callout_placement
from dfsorter.theme import apply_theme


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


@pytest.mark.parametrize("nvidia", [True, False])
def test_welcome_folder_actions(host, tmp_path, nvidia):
    folder = tmp_path / "Recordings"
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
