import shutil
from pathlib import Path

import pytest
import yaml
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QFontMetrics, QImage, QPainter, QPalette
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QLabel,
    QLineEdit,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QStyle,
    QStyleOptionViewItem,
    QTabWidget,
    QToolButton,
    QWidget,
)

from dfsorter.agent_edit import AgentEditButton
from dfsorter.app_paths import ROOT
from dfsorter.catalogue import Catalogue
from dfsorter.config_editor import GAME_SOURCE_ROLE
from dfsorter.i18n import install_translators
from dfsorter.interface_mode import is_lite
from dfsorter.onboarding import WelcomeOverlay
from dfsorter.theme import GEIST_FONT, THEMES, lite_heading_font, stylesheet, widget_colors
from dfsorter.ui import Window
from dfsorter.unavailable_dialog import UnavailableClipsDialog


@pytest.fixture
def application():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def app_root(tmp_path, monkeypatch):
    monkeypatch.delenv("DFSORTER_INTERFACE", raising=False)
    monkeypatch.setattr(Window, "rescan", lambda self: None)
    shutil.copytree(ROOT / "configs/shipped", tmp_path / "configs/games")
    (tmp_path / "data").mkdir()
    (tmp_path / "data/settings.yaml").write_text("theme: dark\n", encoding="utf-8")
    return tmp_path


@pytest.fixture
def open_window(application, app_root, close_window):
    windows = []

    def open_app(**kwargs):
        window = Window(app_root, **kwargs)
        window.show()
        application.processEvents()
        windows.append(window)
        return window

    yield open_app
    for window in reversed(windows):
        close_window(window, application)


def test_unavailable_summary_uses_lite_verdicts(open_window, app_root):
    settings_path = app_root / "data/settings.yaml"
    settings_path.write_text("theme: dark\ninterface_mode: lite\n", encoding="utf-8")
    window = open_window()
    captures = app_root / "captures"
    captures.mkdir()
    folder_id = window.catalogue.add_folder(captures)
    window.catalogue.ingest(folder_id, [
        {"path": str(captures / f"{name}.mp4"), "game": "VALORANT"}
        for name in ("keep", "delete-later", "unsorted")
    ])
    clips = {Path(clip["source_path"]).name: clip["clip_id"] for clip in window.catalogue.clips()}
    window.catalogue.patch(clips["keep.mp4"], {"triage": "keep"})
    window.catalogue.patch(clips["delete-later.mp4"], {"triage": "discard"})

    dialog = UnavailableClipsDialog(window)
    assert any(
        label.text().startswith("3 videos · 1 Keep · 1 Delete later · 1 Unsorted\n")
        for label in dialog.findChildren(QLabel)
    )
    dialog.close()


def test_mode_override(monkeypatch):
    settings = {"interface_mode": "full"}
    monkeypatch.setenv("DFSORTER_INTERFACE", "lite")
    assert is_lite(settings)
    monkeypatch.setattr("sys.frozen", True, raising=False)
    assert not is_lite(settings)
    monkeypatch.delattr("sys.frozen")
    monkeypatch.setenv("DFSORTER_INTERFACE", "full")
    assert not is_lite({"interface_mode": "lite"})
    monkeypatch.setenv("DFSORTER_INTERFACE", "invalid")
    assert is_lite({"interface_mode": "lite"})
    assert not is_lite({"interface_mode": ["lite"]})


def test_mode_setting_applies_on_restart(open_window, app_root, monkeypatch):
    settings_path = app_root / "data/settings.yaml"
    settings_path.write_text("theme: dark\ninterface_mode: invalid\n", encoding="utf-8")
    window = open_window()
    assert not window.lite
    window.open_settings()
    dialog = window.settings_dialog
    assert dialog.interface_mode.currentData() == "full"
    prompts = []
    monkeypatch.setattr(QMessageBox, "exec", lambda prompt: prompts.append(prompt.windowTitle()))
    dialog.interface_mode.setCurrentIndex(dialog.interface_mode.findData("lite"))
    assert prompts == ["Restart DFSorter"]
    assert yaml.safe_load(settings_path.read_text(encoding="utf-8"))["interface_mode"] == "lite"
    assert not window.lite
    dialog.reject()
    assert window.interface_mode_buttons["lite"].isChecked()
    assert window.interface_mode_pending_dot.isVisible()
    assert open_window(choose_first_run=True).lite


@pytest.mark.parametrize("mode", ["lite", "full"])
def test_language_setting_saves_and_offers_restart(open_window, app_root, monkeypatch, mode):
    settings_path = app_root / "data/settings.yaml"
    settings_path.write_text(f"theme: dark\ninterface_mode: {mode}\nlanguage: invalid\n", encoding="utf-8")
    window = open_window()
    window.open_settings()
    language = window.settings_dialog.language
    assert language.currentData() == "system"
    assert [language.itemText(index) for index in range(language.count())] == [
        "System", "English", "简体中文",
    ]

    def dismiss_prompt(prompt):
        assert yaml.safe_load(settings_path.read_text(encoding="utf-8"))["language"] == language.currentData()
        assert prompt.windowTitle() == "Restart DFSorter"
        assert prompt.text() == "The language will change after DFSorter restarts."
        assert {button.text() for button in prompt.buttons()} == {"Restart now", "Later"}
        assert prompt.defaultButton().text() == "Later"
        prompts.append(language.currentData())

    prompts = []
    monkeypatch.setattr(QMessageBox, "exec", dismiss_prompt)
    for value in ("en", "zh_CN", "system"):
        language.setCurrentIndex(language.findData(value))
    assert prompts == ["en", "zh_CN", "system"]
    assert not window.restart_requested
    window.settings_dialog.reject()


def test_toolbar_interface_mode_saves_pending_choice(open_window, application, app_root, monkeypatch):
    window = open_window()
    full = window.interface_mode_buttons["full"]
    lite = window.interface_mode_buttons["lite"]
    dot = window.interface_mode_pending_dot
    settings_path = app_root / "data/settings.yaml"
    prompts = []

    def choose_later(prompt):
        prompts.append(prompt.windowTitle())
        assert prompt.parent() is window
        assert prompt.defaultButton().text() == "Later"
        prompt.defaultButton().click()

    monkeypatch.setattr(QMessageBox, "exec", choose_later)
    assert full.isChecked() and not lite.isChecked()
    full.click()
    assert full.isChecked()
    assert "interface_mode" not in yaml.safe_load(settings_path.read_text(encoding="utf-8"))

    QTest.mouseClick(lite, Qt.MouseButton.LeftButton)
    assert yaml.safe_load(settings_path.read_text(encoding="utf-8"))["interface_mode"] == "lite"
    assert prompts == ["Restart DFSorter"]
    assert lite.isChecked() and not full.isChecked() and not window.lite
    assert dot.isVisible()
    assert lite.toolTip() == "Lite after restart · Lite shows Home, Browse and Games only."

    window.open_settings()
    assert window.settings_dialog.interface_mode.currentData() == "lite"
    window.settings_dialog.reject()
    window.activateWindow()
    application.processEvents()
    full.setFocus()
    assert full.hasFocus()
    QTest.keyClick(full, Qt.Key.Key_Tab)
    assert lite.hasFocus()
    QTest.keyClick(lite, Qt.Key.Key_Tab, Qt.KeyboardModifier.ShiftModifier)
    assert full.hasFocus()
    QTest.keyClick(full, Qt.Key.Key_Space)
    assert yaml.safe_load(settings_path.read_text(encoding="utf-8"))["interface_mode"] == "full"
    assert prompts == ["Restart DFSorter"]
    assert full.isChecked() and not lite.isChecked()
    assert not dot.isVisible()


def test_toolbar_interface_mode_is_disabled_under_source_override(open_window, monkeypatch):
    monkeypatch.setenv("DFSORTER_INTERFACE", "lite")
    window = open_window()
    switch = window.interface_mode_switch
    assert switch.isVisible() and not switch.isEnabled()
    assert window.interface_mode_buttons["lite"].isChecked()
    assert not window.interface_mode_pending_dot.isVisible()
    assert switch.toolTip() == "Set by DFSORTER_INTERFACE for this source run."


def test_toolbar_interface_mode_sits_immediately_left_of_undo(open_window, application):
    window = open_window()
    switch = window.interface_mode_switch
    toolbar = window.navigation_strip.layout()
    switch_index = toolbar.indexOf(switch.parentWidget())
    assert switch.objectName() == "interfaceModeSwitch"
    assert switch.height() == 28
    for segment in window.interface_mode_buttons.values():
        assert segment.isVisible() and segment.width() >= 52
        assert switch.rect().contains(segment.geometry())
    assert toolbar.itemAt(switch_index + 1).spacerItem() is not None
    assert toolbar.itemAt(switch_index + 2).widget() is window.undo_button
    switch_left = switch.mapTo(window.navigation_strip, QPoint()).x()
    assert window.undo_button.x() - (switch_left + switch.width()) == 12
    initial_width = switch.width()
    window.resize(1, window.height())
    application.processEvents()
    switch_left = switch.mapTo(window.navigation_strip, QPoint()).x()
    assert switch.width() == initial_width
    assert window.nav["Config"].geometry().right() < switch_left


@pytest.mark.parametrize("saved_theme", [None, "system"])
def test_first_run_defaults(application, app_root, close_window, saved_theme):
    settings_path = app_root / "data/settings.yaml"
    settings_path.write_text(f"theme: {saved_theme}\n" if saved_theme else "", encoding="utf-8")
    window = Window(app_root, choose_first_run=True)
    requested = []
    window.welcome_requested.connect(lambda: requested.append(window.isVisible()))
    try:
        assert not requested
        window.show()
        application.processEvents()
        assert requested == [True]
        welcome = window.findChild(WelcomeOverlay)
        assert welcome.isVisible()
        assert yaml.safe_load(settings_path.read_text(encoding="utf-8")) == {
            "interface_mode": "lite", "theme": saved_theme or "dark",
            "tour_lite_seen": False, "tour_full_seen": False, "tour_editing_seen": False,
        }
        welcome.skip.click()
        window.hide()
        window.show()
        application.processEvents()
        assert requested == [True]
        assert window.lite
    finally:
        close_window(window, application)


@pytest.mark.parametrize("reason", ["populated", "valid_mode", "source_override"])
def test_existing_startup_migrates_tour_flags(
    application, app_root, close_window, monkeypatch, reason,
):
    settings_path = app_root / "data/settings.yaml"
    if reason == "populated":
        catalogue = Catalogue(app_root / "data/dfsorter.db")
        folder = catalogue.add_folder(app_root)
        catalogue.ingest(folder, [{"path": str(app_root / "sample.mp4"), "game": None}])
    elif reason == "valid_mode":
        settings_path.write_text("theme: dark\ninterface_mode: lite\n", encoding="utf-8")
    else:
        monkeypatch.setenv("DFSORTER_INTERFACE", "lite")
    window = Window(app_root, choose_first_run=True)
    requested = []
    window.welcome_requested.connect(lambda: requested.append(True))
    try:
        window.show()
        application.processEvents()
        assert not requested
        assert window.lite == (reason != "populated")
        saved = yaml.safe_load(settings_path.read_text(encoding="utf-8"))
        assert saved["tour_lite_seen"] is saved["tour_full_seen"] is True
        assert saved["tour_editing_seen"] is True
        assert saved.get("interface_mode") == ("lite" if reason == "valid_mode" else None)
    finally:
        close_window(window, application)


def test_source_override_is_not_saved(open_window, app_root, monkeypatch):
    monkeypatch.setenv("DFSORTER_INTERFACE", "lite")
    window = open_window(choose_first_run=True)
    assert window.lite
    window.save_settings()
    assert "interface_mode" not in yaml.safe_load(
        (app_root / "data/settings.yaml").read_text(encoding="utf-8")
    )


@pytest.mark.parametrize("active_tab", ["Home", "Editing"], ids=["unchecked", "checked"])
def test_full_navigation_label_rows_dark(open_window, application, active_tab):
    window = open_window()
    window.update_review_navigation(0, 50)
    for name, tab in window.nav.items():
        tab.setChecked(name == active_tab)
    application.processEvents()

    image = window.navigation_strip.grab().toImage()
    scale = image.devicePixelRatio()
    background = QColor(widget_colors(window)["surface_ground"]).lightness()

    def first_ink_row(name, tab):
        bounds = tab.geometry()
        right = bounds.x() + bounds.width()
        if name == "Editing":
            right -= tab.count_width() + tab.count_gap
        # Exclude the active underline and the Review Queue progress rail.
        bottom = bounds.y() + bounds.height() - 2
        for y in range(round(bounds.y() * scale), round(bottom * scale)):
            if any(
                image.pixelColor(x, y).lightness() > background + 60
                for x in range(round(bounds.x() * scale), round(right * scale))
            ):
                return y
        pytest.fail(f"No text ink found for {tab.text()}")

    rows = {tab.text(): first_ink_row(name, tab) for name, tab in window.nav.items()}
    assert rows == dict.fromkeys(rows, rows["Home"]), rows


def test_full_review_navigation_tracks_queue_progress(open_window, app_root):
    window = open_window()
    queue = window.nav["Session"]
    editing = window.nav["Editing"]
    separator = window.review_nav_separator
    colors = widget_colors(window)

    def rail_colors():
        image = queue.grab().toImage()
        return tuple(image.pixelColor(round((image.width() - 1) * fraction), image.height() - 1)
                     for fraction in (0.25, 0.75))

    track = QColor(colors["border_subtle"])
    fill = QColor(colors["nav_review_progress"])
    selected = QColor(colors["accent_default"])
    assert separator.text() == "›"
    assert queue.geometry().right() < separator.geometry().left() < editing.geometry().left()
    assert not separator.isEnabled() and not editing.isEnabled()
    assert editing.count == "—"
    assert editing.accessibleDescription() == "No review in progress"
    assert editing.toolTip() == "Create a review queue first"
    assert queue.toolTip() == ""
    assert rail_colors() == (track, track)

    window.panel("Session")
    assert rail_colors() == (selected, selected)

    captures = app_root / "captures"
    captures.mkdir()
    folder_id = window.catalogue.add_folder(captures)
    window.catalogue.ingest(folder_id, [
        {"path": str(captures / name), "game": "VALORANT"} for name in ("one.mp4", "two.mp4")
    ])
    first, second = (clip["clip_id"] for clip in window.catalogue.clips())
    window.catalogue.create_session([first, second])
    window.catalogue.patch(first, {"triage": "discard"})
    window.panel("Home")
    assert separator.isEnabled() and editing.isEnabled()
    assert editing.toolTip() == ""
    assert editing.count == "1/2"
    assert queue.toolTip() == "1 of 2 reviewed"
    assert rail_colors() == (fill, track)

    window.panel("Session")
    assert editing.count == "1/2"
    assert rail_colors() == (selected, selected)

    window.panel("Editing")
    window.switch_editing_clip(second)
    window.edit({"triage": "keep"})
    assert editing.isChecked() and editing.count == "2/2"
    assert queue.toolTip() == "2 of 2 reviewed"
    assert rail_colors() == (fill, fill)

    window.end_session()
    assert editing.count == "—" and not editing.isEnabled()
    assert queue.toolTip() == ""
    assert rail_colors() == (selected, selected)


@pytest.mark.parametrize("mode", ["lite", "full"])
def test_navigation_and_settings(open_window, application, app_root, mode):
    (app_root / "data/settings.yaml").write_text(
        f"theme: dark\ninterface_mode: {mode}\nstart_near_end_separate: true\n",
        encoding="utf-8",
    )
    window = open_window()
    lite = mode == "lite"
    tabs = ["Home", "Browse", "Games"] if lite else [
        "Home", "Browse", "Review Queue", "Editing", "Export", "Games",
    ]
    assert [button.text() for button in window.nav.values() if button.isVisible()] == tabs
    assert window.center.count() == len(tabs)
    assert window.windowTitle() == ("DFSorter Lite dev source" if lite else "DFSorter dev source")
    if lite:
        window.navigate_panel("Editing")
        window.panel("Export")
        assert window.current_panel == "Home"
        assert not window.start_atomic_edit("irrelevant")
    assert window.command_area.isHidden()
    actions = {action.text() for action in window.settings_menu.actions()}
    assert ("Reset clip metadata…" in actions) is not lite
    assert ("Edit tag…" in actions) is not lite
    assert ("Delete marked clips…" in actions) is lite
    assert ("Delete discarded originals…" in actions) is not lite
    assert "Manage unavailable clips…" in actions
    assert ("Edit clip…" in {action.text() for action in window.clip_context_menu.actions()}) is not lite
    window.panel("Browse")
    assert window.browse.edit_button.isVisible() is not lite
    window.open_settings()
    application.processEvents()
    dialog = window.settings_dialog
    for control in (dialog.separate_start, dialog.paused_typing, dialog.ghost_autocomplete,
                    dialog.editing_tips, dialog.pane_start_controls["Editing"][0],
                    dialog.pane_start_controls["Export"][0]):
        assert control.isVisible() is not lite
    assert dialog.pane_start_controls["Browse"][0].isVisible()
    dialog.reject()


@pytest.mark.parametrize("mode", ["lite", "full"])
def test_home_opens_selected_clip_in_browse(open_window, application, app_root, mode):
    (app_root / "data/settings.yaml").write_text(
        f"theme: dark\ninterface_mode: {mode}\n", encoding="utf-8",
    )
    catalogue = Catalogue(app_root / "data/dfsorter.db")
    captures = app_root / "captures"
    captures.mkdir()
    folder_id = catalogue.add_folder(captures)
    sources = [captures / name for name in ("first.mp4", "second.mp4")]
    for source in sources:
        source.touch()
    catalogue.ingest(folder_id, [{"path": str(source), "game": None} for source in sources])
    window = open_window()
    assert window.folders.count() == 1
    assert window.library.count() == 2
    for name in ("session_queue_stack", "session_create_button"):
        session_control = getattr(window, name, None)
        if mode == "lite":
            assert session_control is None
        else:
            assert not session_control.isVisible()
    item = window.library.item(0)
    clip_id = item.data(Qt.ItemDataRole.UserRole)
    QTest.mouseDClick(window.library.viewport(), Qt.MouseButton.LeftButton,
                      pos=window.library.visualItemRect(item).center())
    application.processEvents()
    assert window.current_panel == "Browse"
    assert window.browse_id == clip_id
    assert window.selected_id(window.library) == clip_id


def test_lite_game_identities(open_window, application, app_root):
    (app_root / "data/settings.yaml").write_text("theme: dark\ninterface_mode: lite\n", encoding="utf-8")
    catalogue = Catalogue(app_root / "data/dfsorter.db")
    catalogue.learn_game("example", "Example Game", aliases=("Recording label",), code="EG")
    path = app_root / "configs/games/VALORANT.yaml"
    original = path.read_bytes()
    configured_aliases = yaml.safe_load(original).get("aliases", [])
    window = open_window()
    window.game_configs_button.click()
    application.processEvents()
    editor = window.config_editor
    assert not window.findChildren(AgentEditButton)

    learned_item, = editor.games.findItems("Example Game", Qt.MatchFlag.MatchExactly)
    editor.games.setCurrentItem(learned_item)
    learned = editor.learned_identity
    assert learned.isVisible()
    application.processEvents()
    assert learned.findChild(QTabWidget) is None
    assert learned.game_heading.text() == "Example Game"
    assert isinstance(learned.name, QLabel)
    assert learned.name.textInteractionFlags() & Qt.TextInteractionFlag.TextSelectableByKeyboard
    assert learned.name.accessibleName() == "Canonical name"
    assert learned.aliases.text() == "Recording label"
    assert learned.source.text() == "NVIDIA"
    assert learned.clip_count.text() == "0"
    assert learned.code.accessibleName() == "Display code"
    assert learned.name.x() == learned.code.x() == learned.aliases.x()
    learned_column = learned.name.x()
    assert not learned.code.isReadOnly()
    assert learned.merge_button.isVisible() and learned.merge_button.isEnabled()
    learned.code.setFocus()
    learned.code.selectAll()
    QTest.keyClicks(learned.code, "EX")
    QTest.keyClick(learned.code, Qt.Key.Key_Return)
    assert catalogue.games()[0]["name"] == "Example Game"
    assert catalogue.games()[0]["code"] == "EX"

    yaml_item, = editor.games.findItems("VALORANT", Qt.MatchFlag.MatchExactly)
    editor.games.setCurrentItem(yaml_item)
    application.processEvents()
    yaml_view = editor.fields_editor
    assert yaml_view.isVisible()
    assert yaml_view.findChild(QTabWidget) is None
    assert yaml_view.game_heading.text() == "VALORANT"
    assert yaml_view.name.text() == "VALORANT"
    assert yaml_view.code.text() == "VAL"
    assert yaml_view.source.text() == yaml_item.data(GAME_SOURCE_ROLE) == "Built in"
    assert window.nav["Config"].toolTip() == (
        "Every game DFSorter recognizes. Built-in games are edited in Full mode."
    )
    assert yaml_view.findChild(QLineEdit) is None
    for label, accessible in ((yaml_view.name, "Canonical name"), (yaml_view.code, "Display code"),
                              (yaml_view.aliases, "Game aliases")):
        assert label.textInteractionFlags() & Qt.TextInteractionFlag.TextSelectableByKeyboard
        assert label.accessibleName() == accessible
        assert label.x() == learned_column
    assert yaml_view.aliases.text() == ("\n".join(configured_aliases) or "\N{EM DASH}")
    assert any(
        label.isVisible()
        and label.text() == "Built-in games include title fields, which are edited in Full mode."
        for label in yaml_view.findChildren(QLabel)
    )
    assert not {"Save", "Revert"} & {button.text() for button in editor.findChildren(QPushButton)}
    assert not any(button.text() == "Open YAML folder" for button in editor.findChildren(QToolButton))
    assert not any(button.toolTip() == "New game" for button in editor.sidebar_header.findChildren(QToolButton))
    assert not editor.save()
    assert path.read_bytes() == original


def test_full_game_config_source(open_window):
    window = open_window()
    window.navigate_panel("Config")
    item, = window.config_editor.games.findItems("VALORANT", Qt.MatchFlag.MatchExactly)
    assert item.data(GAME_SOURCE_ROLE) == "Config file"


@pytest.mark.parametrize(
    ("frozen", "orig_argv", "expected"),
    [
        (False, ["pythonw.exe", r"E:\app\launch.pyw"], ["PY", r"E:\app\launch.pyw"]),
        (False, ["python.exe", "-m", "dfsorter.ui"], ["PY", "-m", "dfsorter.ui"]),
        (True, [r"D:\DFSorter\DFSorter.exe"], ["PY"]),
    ],
)
def test_restart_command_repeats_the_original_launch(monkeypatch, frozen, orig_argv, expected):
    from dfsorter import ui

    monkeypatch.setattr(ui.sys, "executable", "PY")
    monkeypatch.setattr(ui.sys, "orig_argv", orig_argv)
    if frozen:
        monkeypatch.setattr(ui.sys, "frozen", True, raising=False)
    else:
        monkeypatch.delattr(ui.sys, "frozen", raising=False)
    assert ui.restart_command() == expected


def test_dark_ground_shared_by_full_and_lite(open_window, application, monkeypatch):
    full = open_window()
    monkeypatch.setenv("DFSORTER_INTERFACE", "lite")
    lite = open_window()
    assert widget_colors(full)["game_palette_2"] == "#E2A64E"
    assert widget_colors(lite)["game_palette_7"] == "#9C82E6"
    ground = QColor("#0E131A")
    assert full.panel_ground.grab().toImage().pixelColor(0, 0) == ground
    assert lite.panel_ground.grab().toImage().pixelColor(0, 0) == ground
    assert application.palette().color(QPalette.ColorRole.Window) == ground
    assert widget_colors(full)["surface_control"] == "#0E1318"
    assert widget_colors(lite)["surface_control"] == "#1E2832"

    class StyleHints:
        scheme = Qt.ColorScheme.Dark

        def colorScheme(self):
            return self.scheme

    hints = StyleHints()
    monkeypatch.setattr(application, "styleHints", lambda: hints)
    lite.set_theme("system", persist=False)
    assert widget_colors(lite)["text_primary"] == "#DCE5ED"
    hints.scheme = Qt.ColorScheme.Light
    lite.system_theme_changed(hints.scheme)
    assert widget_colors(lite) == THEMES["light"]
    assert widget_colors(full) == THEMES["dark"]
    hints.scheme = Qt.ColorScheme.Dark
    lite.system_theme_changed(hints.scheme)
    assert widget_colors(lite)["text_primary"] == "#DCE5ED"
    monkeypatch.delattr(application, "styleHints")


@pytest.mark.parametrize("mode", ["full", "lite"])
def test_working_area_painter_palette(mode, open_window, monkeypatch):
    monkeypatch.setenv("DFSORTER_INTERFACE", mode)
    window = open_window()
    child = QWidget(window.content_panel)
    for scheme in ("dark", "light"):
        window.set_theme(scheme, persist=False)
        colors = widget_colors(window)
        assert widget_colors(window.content_panel)["surface_raised"] == colors["work_raised"]
        assert widget_colors(child)["surface_raised"] == colors["work_raised"]
        assert widget_colors(window.library)["surface_raised"] == colors["surface_raised"]


@pytest.mark.parametrize("mode", ["full", "lite"])
def test_working_area_styles_reapply_to_frames_and_inputs(mode, open_window, monkeypatch, application):
    monkeypatch.setenv("DFSORTER_INTERFACE", mode)
    window = open_window()
    frame = window.browse.clip_panel
    assert all(not panel.styleSheet() for panel in window.work_area_frames)
    probe = QWidget(frame)
    probe.resize(40, 40)
    probe.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
    entry = QLineEdit(probe)
    entry.resize(20, 20)
    window.panel("Browse")
    probe.show()
    entry.show()
    for scheme in ("dark", "light", "dark"):
        window.set_theme(scheme, persist=False)
        application.processEvents()
        colors = widget_colors(window)
        assert all(panel.property("workArea") for panel in window.work_area_frames)
        assert not window.library_panel.property("workArea")
        background = frame.grab().toImage().pixelColor(30, 30)
        assert background.getRgb()[:3] == pytest.approx(
            QColor(colors["work_surface"]).getRgb()[:3], abs=3 if scheme == "dark" else 0,
        )
        assert window.library_panel.grab().toImage().pixelColor(5, 5) == QColor(colors["surface_panel"])
        fill = entry.grab().toImage().pixelColor(8, 10)
        control = QColor(colors["work_control"])
        assert fill.name() == control.name()
        # Qt draws the input background and then the line-edit panel over it.
        assert fill.alphaF() == pytest.approx(1 - (1 - control.alphaF()) ** 2, abs=0.01)
        if window.lite:
            verdict = window.browse.verdict_switch
            assert verdict.grab().toImage().pixelColor(2, verdict.height() // 2) == QColor(colors["work_track"])
            for state, fill in ((None, "work_active"), ("keep", "status_success_soft"), ("discard", "status_danger_soft")):
                button = window.browse.verdict_buttons[state]
                button.setEnabled(True)
                button.setChecked(True)
                assert button.grab().toImage().pixelColor(7, 5) == QColor(colors[fill])


def test_dark_working_area_volume_colors():
    colors = THEMES["dark"]
    rules = stylesheet(colors)
    for part, token in (
        ("groove:horizontal", "work_volume_track"),
        ("sub-page:horizontal", "work_volume_fill"),
        ("handle:horizontal", "text_secondary"),
        ("handle:horizontal:hover", "text_primary"),
    ):
        assert f"WorkAreaFrame QSlider#volume::{part} {{ background: {colors[token]}; }}" in rules


@pytest.mark.parametrize("mode", ["full", "lite"])
def test_working_area_home_neutral_controls(mode, open_window, monkeypatch, application):
    monkeypatch.setenv("DFSORTER_INTERFACE", mode)
    window = open_window()
    window.panel("Home")
    window.cancel_page_transition()

    def controls(parent):
        widgets = [kind(parent) for kind in (QPushButton, QLineEdit, QComboBox)]
        for index, widget in enumerate(widgets):
            widget.setGeometry(16, 60 + index * 40, 90, 30)
            widget.show()
            widget.raise_()
        return widgets

    working = controls(window.content_panel)
    library = controls(window.library_panel)
    window.setFocus()
    application.processEvents()
    image = window.grab().toImage()
    colors = widget_colors(window)

    def pixel(widget):
        return image.pixelColor(widget.mapTo(window, QPoint(10, 14)))

    for stage, (work, slate) in enumerate(zip(working, library)):
        base = QColor(colors["work_surface"])
        role = "surface_control" if stage or window.lite else "surface_subtle"
        assert pixel(slate) == QColor(colors[role])
        assert pixel(work) != pixel(slate)
        if stage and not window.lite:
            assert pixel(work).lightness() < base.lightness()
        else:
            assert base.lightness() < pixel(work).lightness() < 255

    window.set_theme("light", persist=False)
    application.processEvents()
    image = window.grab().toImage()
    assert pixel(working[1]) == QColor("#FFFFFF")
    assert pixel(library[1]) == QColor(THEMES["light"]["surface_control"])


def test_lite_heading_font_registers_bundled_font_once(application, monkeypatch):
    from dfsorter import theme

    application.setProperty("liteHeadingFamily", None)
    original = QFontDatabase.addApplicationFont
    font_ids = []
    paths = []

    def register(path):
        paths.append(path)
        font_ids.append(original(path))
        return font_ids[-1]

    monkeypatch.setattr(QFontDatabase, "addApplicationFont", register)
    try:
        heading = lite_heading_font(application)
        assert heading.family() == "Geist"
        assert font_ids[0] >= 0
        assert paths == [str(theme.resource_path(GEIST_FONT))]
        assert heading.pixelSize() == 14
        assert heading.weight() == QFont.Weight.DemiBold
        assert lite_heading_font(application) == heading
        assert len(font_ids) == 1
    finally:
        application.setProperty("liteHeadingFamily", None)
        for font_id in font_ids:
            QFontDatabase.removeApplicationFont(font_id)


def test_lite_heading_font_falls_back_when_asset_is_missing(application, tmp_path, monkeypatch):
    from dfsorter import theme

    application.setProperty("liteHeadingFamily", None)
    monkeypatch.setattr(theme, "resource_path", lambda _path: tmp_path / "missing.ttf")
    try:
        heading = lite_heading_font(application)
        assert heading.families() == application.font().families()
        assert heading.pixelSize() == 14
        assert heading.weight() == QFont.Weight.DemiBold
    finally:
        application.setProperty("liteHeadingFamily", None)


@pytest.mark.parametrize(("width", "height"), [(1402, 950), (1100, 760)])
def test_lite_workspace_layout(open_window, application, monkeypatch, width, height):
    monkeypatch.setenv("DFSORTER_INTERFACE", "lite")
    window = open_window()
    window.resize(width, height)
    window.reset_layout()
    window.resize(width, height)
    application.processEvents()
    library, content = window.splitter.sizes()
    assert abs(library / (library + content) - 0.37) < 0.01
    assert window.navigation_strip.height() == 42
    assert window.nav["Home"].mapTo(window, QPoint()).x() == 10
    assert window.library_panel.mapTo(window, QPoint()).x() == 10
    header = window.library_strip
    assert header.height() == 36
    assert header.label.font().pixelSize() == 14
    assert header.label.font().capitalization() == QFont.Capitalization.MixedCase
    glyph = header.findChild(QLabel)
    assert glyph.property("headingIcon") == "library"
    assert header.label.x() - glyph.geometry().right() - 1 == 8

    handle = window.splitter.handle(1)
    center = handle.rect().center()
    QTest.mousePress(handle, Qt.MouseButton.LeftButton, pos=center)
    QTest.mouseMove(handle, center + QPoint(36, 0))
    QTest.mouseRelease(handle, Qt.MouseButton.LeftButton, pos=center + QPoint(36, 0))
    dragged = window.splitter.sizes()[0]
    assert dragged > library
    window.resize(width + 25, height)
    application.processEvents()
    assert window.splitter.sizes()[0] == dragged
    for page in ("Config", "Browse"):
        window.panel(page)
        application.processEvents()
        assert window.splitter.sizes()[0] == dragged
    window.browse.set_fullscreen(True)
    window.browse.set_fullscreen(False)
    assert window.splitter.sizes()[0] == dragged
    window.reset_layout()
    application.processEvents()
    library, content = window.splitter.sizes()
    assert abs(library / (library + content) - 0.37) < 0.01


@pytest.mark.parametrize("mode", ["full", "lite"])
@pytest.mark.parametrize("narrow_pane", [0, 1], ids=["library", "content"])
def test_library_splitter_stays_in_place_across_pages(open_window, application, monkeypatch, mode, narrow_pane):
    monkeypatch.setenv("DFSORTER_INTERFACE", mode)
    window = open_window()
    window.resize(1600, 1000)
    application.processEvents()
    splitter = window.splitter
    width = sum(splitter.sizes())
    splitter.setSizes([1, width - 1] if narrow_pane == 0 else [width - 1, 1])
    application.processEvents()
    sizes = splitter.sizes()
    assert sizes[1] >= max(window.center.widget(index).minimumSizeHint().width()
                           for index in range(window.center.count()))
    pages = ("Browse", "Home") if mode == "lite" else (
        "Session", "Home", "Browse", "Export", "Config", "Session",
    )
    for page in pages:
        window.navigate_panel(page)
        assert window.current_panel == page
        assert splitter.sizes() == sizes
        application.processEvents()
        assert splitter.sizes() == sizes


def test_library_minimum_tracks_hidden_captured_filter(open_window, application, monkeypatch):
    monkeypatch.setenv("DFSORTER_INTERFACE", "full")
    window = open_window()
    minimum = window.library_panel.minimumWidth()
    action = next(action for action in window.captured_filter.choices.actions()
                  if action.data() == "6 months")
    action.trigger()
    assert window.library_panel.minimumWidth() > minimum
    window.splitter.setSizes([1, window.width()])
    application.processEvents()
    sizes = window.splitter.sizes()
    window.navigate_panel("Session")
    application.processEvents()
    assert window.splitter.sizes() == sizes


def test_full_library_filters_wrap_per_page(open_window, application, monkeypatch):
    monkeypatch.setenv("DFSORTER_INTERFACE", "full")
    window = open_window()
    assert window.library_panel.minimumWidth() <= 400
    window.reset_layout()
    application.processEvents()
    row = window.clip_library.filter_row
    inset = window.library_panel.width() - window.filters.width()
    for page in ("Home", "Browse", "Session"):
        window.navigate_panel(page)
        application.processEvents()
        buttons = window.library_filter_buttons(page)
        if page == "Session":
            buttons += (window.captured_filter,)
        buttons += (window.unavailable_toggle, window.time_sort)
        fit = row.row_width(buttons)
        for width in (fit, fit - 1, fit):
            pane = width + inset
            window.splitter.setSizes([pane, sum(window.splitter.sizes()) - pane])
            application.processEvents()
            assert window.filters.width() == width
            centers = [button.geometry().center().y() for button in buttons]
            assert (centers[2] > centers[0] + 1) == (width < fit)
            for button in buttons:
                assert button.width() >= button.sizeHint().width()
                assert window.filters.rect().contains(button.geometry())
        if page != "Session":
            sizes = window.splitter.sizes()
            window.navigate_panel("Session")
            application.processEvents()
            assert window.splitter.sizes() == sizes
            assert window.project_filter.y() > window.game_filter.y()


@pytest.mark.parametrize("language", ["en", "zh_CN"])
def test_player_controls_at_minimum_window(language, open_window, application, app_root):
    if language == "zh_CN":
        (app_root / "i18n").mkdir()
        shutil.copyfile(ROOT / "i18n/dfsorter_zh_CN.ts", app_root / "i18n/dfsorter_zh_CN.ts")
        install_translators(application, app_root, language)
        assert application.dfsorter_translators
    try:
        shutil.copytree(ROOT / "configs/tips", app_root / "configs/tips")
        captures = app_root / "captures"
        captures.mkdir()
        source = captures / "narrow.mp4"
        source.touch()
        catalogue = Catalogue(app_root / "data/dfsorter.db")
        folder = catalogue.add_folder(captures)
        catalogue.ingest(folder, [{"path": str(source), "game": "VALORANT"}])
        clip_id = catalogue.clips()[0]["clip_id"]
        catalogue.create_session([clip_id])
        project = catalogue.save_project("Narrow layout")
        catalogue.batch_membership(project, [clip_id], True)

        for mode in ("full", "lite"):
            (app_root / "data/settings.yaml").write_text(
                f"theme: dark\ninterface_mode: {mode}\nlanguage: {language}\n", encoding="utf-8"
            )
            window = open_window()
            expected_width = window.minimumSizeHint().width() if mode == "full" else 1000
            assert expected_width <= 1000, (language, mode)
            window.resize(expected_width, 700)
            print(f"{language} {mode}: {expected_width}×700")
            panels = [("Browse", window.browse.player)]
            if mode == "full":
                panels += [("Editing", window.player), ("Export", window.export_player)]
            for panel, player in panels:
                window.panel(panel)
                if panel == "Export":
                    window.workspace.select_project(project)
                    window.workspace.switch_view("Assigned")
                application.processEvents()
                window.cancel_page_transition()
                application.processEvents()
                window.resize(expected_width, 700)
                QTest.qWait(20)
                assert (window.width(), window.height()) == (expected_width, 700), (mode, panel)
                assert player.control_bar.isVisible()
                assert 56 <= player.volume.width() <= 100, (mode, panel)
                mute_gap = player.volume.geometry().left() - player.mute.geometry().right() - 1
                time_gap = player.time.geometry().left() - player.volume.geometry().right() - 1
                assert mute_gap >= 4, (language, mode, panel, mute_gap)
                assert time_gap >= 16, (language, mode, panel, time_gap)
                bar = player.control_bar
                controls = []
                for widget in bar.findChildren(QWidget):
                    if widget.parentWidget() is bar and widget.isVisible():
                        assert bar.rect().contains(widget.geometry()), (mode, panel, widget)
                        assert widget.width() >= widget.minimumWidth(), (mode, panel, widget)
                        if isinstance(widget, QLabel):
                            assert widget.width() >= widget.minimumSizeHint().width(), (
                                mode, panel, widget.text(), widget.width(),
                                bar.width(), bar.minimumSizeHint().width(),
                            )
                        controls.append(widget)
                controls.sort(key=lambda widget: widget.x())
                assert all(
                    left.geometry().right() < right.x() for left, right in zip(controls, controls[1:])
                ), (mode, panel)
                if panel == "Editing":
                    tip = window.editing_tip
                    messages = [entry[3] for entry in window.tips.tips]
                    longest = max(messages, key=tip.required_width)
                    shortest = min(messages, key=tip.required_width)
                    for message in (longest, shortest):
                        tip.set_message(message)
                        QTest.qWait(20)
                        assert tip.isVisible() and window.field_reminder.isVisible()
                        assert tip.geometry().bottom() < window.field_reminder.y(), message
                        assert tip.width() == tip.parentWidget().width()
                        assert tip.required_width(message) <= tip.width()
                    tip.set_message(longest)
                    window.resize(2100, 700)
                    QTest.qWait(20)
                    assert tip.x() > window.field_reminder.geometry().right()
                    assert tip.width() >= tip.required_width(longest)
                    window.resize(expected_width, 700)
                    QTest.qWait(20)
            if mode == "full":
                window.panel("Editing")
                message = (longest + " ") * 4
                tip.set_message(message)
                QTest.qWait(20)
                assert tip.width() == tip.parentWidget().width()
                assert tip.height() >= tip.required_height(tip.width()) > tip.sizeHint().height()
                layout, _ = tip.wrapped_text(tip.width())
                last_line = layout.lineAt(layout.lineCount() - 1)
                assert last_line.textStart() + last_line.textLength() == len(message)
    finally:
        for translator in getattr(application, "dfsorter_translators", ()):
            application.removeTranslator(translator)
        application.dfsorter_translators = ()


def test_full_browse_share_folder_allows_narrow_window(open_window, application, monkeypatch):
    monkeypatch.setenv("DFSORTER_INTERFACE", "full")
    window = open_window()
    assert (window.width(), window.height()) == (1400, 918)
    minimum = window.minimumSizeHint().width()
    assert minimum <= 1199
    window.navigate_panel("Browse")
    application.processEvents()
    destination = window.browse.destination

    window.resize(minimum, 800)
    application.processEvents()
    assert window.width() == minimum
    assert destination.minimumWidth() == 240
    assert 240 <= destination.width() < 480
    assert window.browse.custom_title.geometry().right() == window.browse.mode.geometry().right()
    narrow_folder_width = destination.width()

    window.resize(1400, 918)
    window.splitter.setSizes([420, 980])
    application.processEvents()
    assert destination.width() > narrow_folder_width
    assert destination.maximumWidth() > 480
    assert window.browse.custom_title.geometry().right() == window.browse.mode.geometry().right()

    window.reset_layout()
    application.processEvents()
    assert (window.width(), window.height()) == (1400, 918)


def test_working_area_folder_card_painter(open_window, monkeypatch):
    from dfsorter.widgets import FOLDER_ROLE

    monkeypatch.setenv("DFSORTER_INTERFACE", "full")
    window = open_window()
    view = window.folders
    item = QListWidgetItem("Recordings", view)
    item.setData(FOLDER_ROLE, {"path": "Recordings", "enabled": True})
    option = QStyleOptionViewItem()
    view.initViewItemOption(option)
    image = QImage(450, 180, QImage.Format.Format_RGB32)
    option.rect = image.rect()
    option.state = QStyle.StateFlag.State_Enabled
    image.fill(QColor(widget_colors(window)["work_surface"]))
    delegate = view.itemDelegate()
    painter = QPainter(image)
    delegate.paint(painter, option, view.indexFromItem(item))
    painter.end()
    card = delegate.card_rect(option)
    fill = image.pixelColor(card.center().x(), card.top() + 5)
    assert fill != QColor("#1A232D")
    assert fill.lightness() > QColor(widget_colors(window)["work_surface"]).lightness()
    assert image.pixelColor(card.center().x(), card.top()) != QColor("#27323D")


def test_lite_folder_card_reflow(open_window, application, monkeypatch):
    from dfsorter.theme import font
    from dfsorter.widgets import FOLDER_ROLE

    monkeypatch.setenv("DFSORTER_INTERFACE", "lite")
    window = open_window()
    view = window.folders
    data = {
        "path": "E:/" + "Long intermediate capture directory/" * 8 + "Final recordings",
        "status": "Paused",
        "nvidia": True,
        "summary": "72 clips",
        "enabled": False,
        "game_details": [
            {"text": f"Example recording game {i}: 12", "label": f"Example recording game {i}",
             "name": f"Example recording game {i}", "count": 12, "new": i, "deleted": i % 3,
             "size": "1.25 GB", "color": None} for i in range(12)
        ],
    }
    item = QListWidgetItem(data["path"], view)
    item.setData(FOLDER_ROLE, data)
    item.setToolTip(data["path"])
    index = view.indexFromItem(item)
    delegate = view.itemDelegate()
    option = QStyleOptionViewItem()
    view.initViewItemOption(option)
    option.rect = view.visualRect(index)
    assert len(delegate.visible_games(index)[0]) == 3
    QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=delegate.toggle_rect(option, index).center())
    application.processEvents()
    assert len(delegate.visible_games(index)[0]) == 12
    heights = []
    for width, height in ((1100, 760), (1402, 950), (1100, 760)):
        window.reset_layout()
        window.resize(width, height)
        application.processEvents()
        application.processEvents()
        option = QStyleOptionViewItem()
        option.font = view.font()
        option.rect = view.visualRect(index)
        heights.append(option.rect.height())
        title, shown, marker = delegate.title_layout(option, index)
        assert shown.endswith("Final recordings")
        assert title.left() < marker.left() and not marker.isEmpty()
        assert item.toolTip() == data["path"]
        card = delegate.card_rect(option)
        metrics = QFontMetrics(font("sm", base=option.font))
        top = delegate.toggle_rect(option, index).top() - len(data["game_details"]) * (metrics.height() + 3)
        rows = delegate.game_rows(data["game_details"], metrics, card.left() + 10, top, card.right() - 10)
        assert len(rows) == len(data["game_details"])
        for _, rects in rows:
            assert card.contains(rects["row"])
            assert rects["name"].right() < rects["count"].left() < rects["change"].left() < rects["size"].left()
        for i, (_, rects) in enumerate(rows):
            assert all(not rects["row"].intersects(other["row"]) for _, other in rows[:i])
    assert heights[0] == heights[1] == heights[2]
