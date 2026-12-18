import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtGui import QColor
from PySide6.QtMultimedia import QMediaPlayer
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
from dfsorter.recorder_sources import MEDAL, NVIDIA
from dfsorter.ui import ROOT, Window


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


@pytest.mark.parametrize("detected", [True, False])
def test_welcome_folder_actions(host, detected):
    folder = Path("Recordings")
    calls = []
    host.catalogue = SimpleNamespace(folders=lambda: [])

    def choose_folder(*, dialog_parent, on_added):
        calls.append(dialog_parent)
        on_added(folder)

    host.folder_controller = SimpleNamespace(
        suggested_roots=lambda folders: [(NVIDIA, folder)] if detected else [],
        add_source_folder=lambda kind: folder,
        add_folder=choose_folder,
    )
    welcome = WelcomeOverlay(host, lambda: None)
    row, = welcome.folder_rows.values()
    assert row.add.text() == ("Add folder" if detected else "Choose folder…")
    assert row.badge.isVisible() == detected
    row.add.click()
    assert row.add.text() == "Added" and not row.add.isEnabled()
    assert row.path.text() == str(folder)
    assert len(calls) == (0 if detected else 1)
    welcome.other.click()
    assert calls[-1] is welcome.card
    assert len(calls) == (1 if detected else 2)
    welcome.skip_setup()


@pytest.mark.parametrize("detected", [True, False], ids=["detected", "added"])
def test_welcome_folder_path_stays_on_one_line(host, application, detected):
    directory = r"E:\2. Library\Game Recordings With Spaces\Other Capture Folders"
    host.catalogue = SimpleNamespace(folders=lambda: [])
    roots = {"nvidia": directory + r"\NVIDIA", "medal": directory + r"\Medal"}
    calls = []

    def add_source(kind):
        calls.append(kind)
        return roots[kind]

    host.folder_controller = SimpleNamespace(
        suggested_roots=lambda folders: [(NVIDIA, roots["nvidia"]), (MEDAL, roots["medal"])]
        if detected else [],
        add_source_folder=add_source,
    )
    welcome = WelcomeOverlay(host, lambda: None)
    if not detected:
        welcome.folder_added(roots["nvidia"])
    application.processEvents()

    for kind, row in welcome.folder_rows.items():
        root = roots[kind or "nvidia"]
        path = row.path
        assert path.height() == path.fontMetrics().height()
        assert path.text().endswith(root.rsplit("\\", 1)[-1])
        assert "…" in path.text()
        assert path.toolTip() == root
        if detected:
            assert row.badge.x() == path.geometry().right() + 1 + 8
            assert row.badge.geometry().center().y() == path.geometry().center().y()

    if detected:
        assert list(welcome.folder_rows) == ["nvidia", "medal"]
        nvidia, medal = welcome.folder_rows.values()
        assert nvidia.y() < medal.y()
        assert nvidia.badge.text() == "NVIDIA"
        assert medal.badge.text() == "Medal"
        assert nvidia.folder_hint.text() == "Found automatically from NVIDIA App settings"
        assert medal.folder_hint.text() == "Found automatically from Medal settings"
        host.activateWindow()
        application.processEvents()
        welcome.setFocus()
        QTest.keyClick(welcome, Qt.Key.Key_Tab)
        assert nvidia.add.hasFocus()
        QTest.keyClick(nvidia.add, Qt.Key.Key_Tab)
        assert medal.add.hasFocus()
        medal.add.click()
        assert medal.add.text() == "Added" and not medal.add.isEnabled()
        assert nvidia.add.text() == "Add folder" and nvidia.add.isEnabled()
        nvidia.add.click()
        assert nvidia.add.text() == "Added" and not nvidia.add.isEnabled()
        assert calls == ["medal", "nvidia"]
    welcome.skip_setup()


@pytest.mark.parametrize("action", ["escape", "skip", "start"])
def test_welcome_exit(host, application, action):
    host.catalogue = SimpleNamespace(folders=lambda: [])
    host.folder_controller = SimpleNamespace(suggested_roots=lambda folders: [])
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
    shutil.copytree(ROOT / "configs/shipped", tmp_path / "configs/games")
    windows = []

    def open_window(mode=None, *, populated=False, review=False, settings=None):
        if populated:
            catalogue = Catalogue(tmp_path / "data/dfsorter.db")
            folder = catalogue.add_folder(tmp_path)
            catalogue.ingest(folder, [{"path": str(tmp_path / "clip.mp4"), "game": "VALORANT"}])
            if review:
                catalogue.create_session([clip["clip_id"] for clip in catalogue.clips()])
        if mode is not None:
            settings_state = ({"interface_mode": mode, "theme": "dark", **(settings or {})}, None)
        else:
            settings_state = None
        window = Window(tmp_path, choose_first_run=True, settings_state=settings_state)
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
        ("Home", window.settings_button),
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
    index = labels.index("Guided tour")
    assert labels[index + 1] == "Reset window and panes"
    actions[index].trigger()
    application.processEvents()
    tour = window.findChild(TourOverlay)
    assert tour.isVisible() and tour.index == 0 and tour.mode == mode
    assert window.findChild(WelcomeOverlay) is None
    tour.finish()


@pytest.mark.parametrize("review", [True, False], ids=["active", "no-review"])
def test_full_tour_walks_real_pages(open_app, review):
    window = open_app("full", populated=review, review=review, settings={"tour_editing_seen": False})
    tour = window.start_full_tour()
    expected = [
        (0, "Session", window.content_panel),
        (1, "Session", window.session_page.end_button if review else window.session_create_button),
        (2, "Editing" if review else "Session",
         [window.command, window.field_reminder] if review else window.nav["Editing"]),
    ]
    if review:
        expected.append((3, "Editing", list(window.triage_buttons.values())))
    expected += [
        (4, "Export", [window.workspace.selector, window.workspace.export_button]),
        (5, "Config", None),
        (6, "Home", window.settings_button),
    ]
    for index, page, target in expected:
        for _ in range(150):
            if tour.index == index and tour.target is not None:
                break
            QTest.qWait(10)
        QTest.qWait(50)
        assert tour.index == index and window.current_panel == page
        if page == "Config":
            editor = window.config_editor
            tab_bar = editor.tabs.tabBar()
            tab = tab_bar.tabRect(editor.fields_tab)
            rect = tab.translated(tour.widget_rect(tab_bar).topLeft())
        else:
            assert tour.target == target
            rect = QRect()
            for widget in target if isinstance(target, list) else [target]:
                rect = rect.united(tour.widget_rect(widget))
        if index == 2 and not review:
            assert tour.body.text().startswith("Editing opens once a review starts.")
            assert not target.isEnabled()
        assert tour.step_note.isVisible() == (index in {2, 3})
        if index in {2, 3}:
            assert tour.step_note.text() == "A detailed Editing tour opens the first time Editing is used."
        assert not window._editing_tour_pending
        assert tour.hole == rect.adjusted(-4, -4, 4, 4)
        assert tour.rect().contains(tour.card.geometry())
        tour.next.click()
    assert not tour.isVisible() and window.current_panel == "Home"
    assert window.settings["tour_editing_seen"] is False
    assert yaml.safe_load(window.settings_path.read_text(encoding="utf-8"))["tour_full_seen"] is True


@pytest.mark.parametrize("seen", [{}, {"tour_full_seen": True}])
def test_full_tour_does_not_start_for_existing_install(open_app, seen):
    window = open_app("full", settings=seen)
    assert window.findChild(TourOverlay) is None
    assert window.settings["tour_full_seen"] is True


def test_full_tour_does_not_start_with_source_override(open_app, monkeypatch, tmp_path):
    monkeypatch.setenv("DFSORTER_INTERFACE", "full")
    window = open_app("lite", settings={"tour_full_seen": False})
    assert not window.lite and window.findChild(TourOverlay) is None
    assert window.settings["tour_full_seen"] is False


def test_full_tour_starts_once_after_first_run_switch(open_app, application, monkeypatch):
    lite = open_app()
    assert lite.lite and lite.findChild(TourOverlay) is None
    welcome = lite.findChild(WelcomeOverlay)
    assert welcome.isVisible() and lite.settings["tour_full_seen"] is False
    welcome.skip.click()
    monkeypatch.setattr(lite, "prompt_restart", lambda *args: None)
    lite.set_interface_mode("full", lite)
    lite.close()

    full = open_app()
    assert not full.lite and full.findChild(WelcomeOverlay) is None
    tour = full.findChild(TourOverlay)
    assert tour.isVisible() and tour.index == 0 and tour.mode == "full"
    assert full.start_full_tour() is None
    tour.skip.click()
    assert yaml.safe_load(full.settings_path.read_text(encoding="utf-8"))["tour_full_seen"] is True
    full.hide()
    full.show()
    application.processEvents()
    assert not any(overlay.isVisible() for overlay in full.findChildren(TourOverlay))
    full.close()
    assert open_app().findChild(TourOverlay) is None


@pytest.mark.parametrize("single_clip", [False, True], ids=["review", "single-clip"])
def test_editing_tour_waits_for_clip_then_runs_once(open_app, application, monkeypatch, single_clip):
    window = open_app(
        "full", populated=True, review=not single_clip, settings={"tour_editing_seen": False}
    )
    if not single_clip:
        # A Full tour visit leaves the flag available for the next user visit.
        full = window.start_full_tour()
        full.advance(1)
        full.advance(1)
        QTest.qWait(100)
        assert window.current_panel == "Editing"
        assert window.findChildren(TourOverlay) == [full]
        assert window.settings["tour_editing_seen"] is False
        full.finish()

    player = window.player
    monkeypatch.setattr(player.media, "mediaStatus", lambda: QMediaPlayer.MediaStatus.LoadingMedia)
    if single_clip:
        window.context_clip_id = window.catalogue.clips()[0]["clip_id"]
        window.edit_clip_action.trigger()
        assert window.atomic_edit
    else:
        window.nav["Editing"].click()
    application.processEvents()
    assert window.current_panel == "Editing"
    assert not any(tour.isVisible() for tour in window.findChildren(TourOverlay))

    monkeypatch.setattr(player.media, "mediaStatus", lambda: QMediaPlayer.MediaStatus.LoadedMedia)
    player.loading_finished.emit()
    for _ in range(100):
        QTest.qWait(10)
        if any(overlay.target is player for overlay in window.findChildren(TourOverlay)):
            break
    tour, = [overlay for overlay in window.findChildren(TourOverlay) if overlay.isVisible()]
    assert tour.mode == "editing" and tour.index == 0 and tour.target is player
    assert len(tour.steps) == (6 if single_clip else 7)
    assert tour.steps[2].body.endswith(
        "returns to the original page." if single_clip else "moves to the next pending clip."
    )
    assert tour.steps[4].body.endswith(
        "Membership changes are saved with the clip." if single_clip else "into it automatically."
    )
    expected_titles = ["Player", "Command bar", "Verdicts", "Rating", "Projects"]
    if not single_clip:
        expected_titles.append("Review queue")
    assert [step.title for step in tour.steps] == [*expected_titles, "Revisit any time"]
    for _ in tour.steps[1:]:
        tour.next.click()
        QTest.qWait(25)
    assert tour.target is window.settings_button and tour.next.text() == "Done"
    (tour.skip if single_clip else tour.next).click()
    assert window.current_panel == "Editing"
    assert yaml.safe_load(window.settings_path.read_text(encoding="utf-8"))["tour_editing_seen"] is True
    if single_clip:
        window.revert_atomic_edit()
        window.context_clip_id = window.catalogue.clips()[0]["clip_id"]
        window.edit_clip_action.trigger()
    else:
        window.panel("Home")
        window.panel("Editing")
    application.processEvents()
    assert not any(overlay.isVisible() for overlay in window.findChildren(TourOverlay))


def test_guided_tour_settings_replays_editing_when_open(open_app):
    window = open_app("full", populated=True, review=True, settings={"tour_editing_seen": True})
    window.panel("Editing")
    QTest.qWait(50)
    assert window.findChild(TourOverlay) is None
    action = next(action for action in window.settings_menu.actions() if action.text() == "Guided tour")
    action.trigger()
    QTest.qWait(50)
    tour = window.findChild(TourOverlay)
    assert tour.mode == "editing" and tour.target is window.player
    tour.skip.click()
    assert window.current_panel == "Editing"
