import shutil
import time
from pathlib import Path

import PySide6
import pytest
import yaml
from PySide6.QtCore import QAbstractAnimation, QCoreApplication, QPoint, QSize, Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication, QComboBox, QDialog, QMessageBox, QToolButton

from dfsorter import agent_edit, config_editor
from dfsorter.app_paths import agent_guide_path
from dfsorter.config import Registry
from dfsorter.config_editor import (
    GAME_SIZE_ROLE,
    GAME_SUMMARY_ROLE,
    AddFieldDialog,
    NewGameDialog,
    Rows,
    yaml_size_text,
)
from dfsorter.config_store import GameFile, yaml_parser
from dfsorter.i18n import install_translators
from dfsorter.parsing import parse_command
from dfsorter.theme import SIZES
from dfsorter.ui import ROOT, Window, style_application


def test_round_trip_save_preserves_comments_extras_and_reloads(tmp_path):
    target = tmp_path / "Example.yaml"
    target.write_text(
        "# Editorial note\nname: Example\ncode: EXM\ncustom_key: retained\n"
        "fields:\n  kill: {}\n  weapon:\n    type: enum\n    values: [Pistol]\n    custom_field: retained\n"
        "display_order: [kill, weapon, mainline]\n",
        encoding="utf-8",
    )
    source = GameFile(target)
    draft = source.draft()
    draft["fields"]["weapon"]["values"].append("Rifle")
    source.save(draft, tmp_path)
    saved = target.read_text(encoding="utf-8")
    assert "# Editorial note" in saved
    assert "custom_key: retained" in saved
    assert "custom_field: retained" in saved
    assert "Rifle" in Registry(tmp_path).game("Example").fields["weapon"]["values"]


def test_external_change_blocks_save(tmp_path):
    target = tmp_path / "Example.yaml"
    target.write_text(
        "name: Example\ncode: EXM\nfields: {kill: {}}\ndisplay_order: [kill, mainline]\n",
        encoding="utf-8",
    )
    source = GameFile(target)
    target.write_text(target.read_text(encoding="utf-8") + "# external edit\n", encoding="utf-8")
    with pytest.raises(ValueError, match="changed outside"):
        source.save(source.draft(), tmp_path)
    assert "# external edit" in target.read_text(encoding="utf-8")


@pytest.fixture
def zh_cn(tmp_path):
    shutil.copytree(ROOT / "i18n", tmp_path / "i18n")
    application = QApplication.instance() or QApplication([])
    install_translators(application, tmp_path, "zh_CN")
    translators = getattr(application, "dfsorter_translators", ())
    try:
        assert translators
        yield
    finally:
        for translator in translators:
            application.removeTranslator(translator)
        if translators:
            del application.dfsorter_translators


@pytest.fixture
def editor_window(tmp_path, close_window):
    QCoreApplication.addLibraryPath(str(Path(PySide6.__file__).parent / "plugins"))
    application = QApplication.instance() or QApplication([])
    style_application(application)
    shutil.copytree(ROOT / "configs/shipped", tmp_path / "configs/games")
    shutil.copytree(ROOT / "configs/tips", tmp_path / "configs/tips")
    window = Window(tmp_path)
    window.set_theme("dark")
    window.show()
    application.processEvents()
    yield window
    window.config_editor.dirty = False
    close_window(window, application)


@pytest.mark.parametrize("count,visible", [(0, 3), (3, 3), (8, 8), (20, 12)])
def test_rows_height_tracks_row_count(editor_window, count, visible):
    rows = Rows(["Value"], lambda: None)
    rows.show()
    try:
        rows.set_values([[f"value-{index}"] for index in range(count)])
        QApplication.processEvents()
        table = rows.table
        assert table.viewport().height() == visible * table.verticalHeader().defaultSectionSize()
        assert table.verticalScrollBar().isVisible() == (count > visible)
        if count == 3:
            table.setCurrentCell(1, 0)
            rows.add()
            QApplication.processEvents()
            assert table.viewport().height() == 4 * table.verticalHeader().defaultSectionSize()
            rows.remove()
            QApplication.processEvents()
            assert table.viewport().height() == 3 * table.verticalHeader().defaultSectionSize()
    finally:
        rows.close()


def test_alias_columns_fit_content(editor_window):
    rows = Rows(["Alias", "Canonical value"], lambda: None)
    table = rows.table
    header = table.horizontalHeader()
    rows.resize(500, 150)
    rows.show()
    try:
        rows.set_values([["x", "Target"]])
        QApplication.processEvents()
        short_width = table.columnWidth(0)
        assert short_width >= header.sectionSizeHint(0)
        rows.set_values([["a substantially longer alias", "Target"]])
        QApplication.processEvents()
        assert table.columnWidth(0) > short_width
        assert table.columnWidth(0) >= table.sizeHintForColumn(0)
        assert table.columnWidth(1) == table.viewport().width() - table.columnWidth(0)
    finally:
        rows.close()


@pytest.mark.parametrize("start", ["add", "type", "resume"])
def test_active_table_row_is_visible_in_table_and_fields_scroll_area(editor_window, start):
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QLineEdit, QPushButton, QScrollArea, QVBoxLayout, QWidget

    application = QApplication.instance()
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    body = QWidget()
    layout = QVBoxLayout(body)
    layout.addSpacing(220)
    rows = Rows(["Alias", "Canonical value"], lambda: None)
    layout.addWidget(rows)
    layout.addSpacing(220)
    scroll.setWidget(body)
    scroll.resize(420, 220)
    rows.set_values([[f"alias-{index}", f"value-{index}"] for index in range(20)])
    scroll.show()
    scroll.activateWindow()
    application.processEvents()
    try:
        table = rows.table
        if start == "add":
            add = next(button for button in rows.findChildren(QPushButton) if button.text() == "Add row")
            scroll.ensureWidgetVisible(add)
            QTest.mouseClick(add, Qt.MouseButton.LeftButton)
        else:
            table.setCurrentCell(19, 0)
            table.setFocus()
            if start == "resume":
                table.editItem(table.item(19, 0))
            application.processEvents()
            rect = table.visualItemRect(table.currentItem())
            center = table.viewport().mapTo(body, rect.center())
            # Leave the active row clipped by the enclosing Fields scroll area.
            scroll.verticalScrollBar().setValue(center.y() - scroll.viewport().height() + 2)
            target = application.focusWidget() if start == "resume" else table
            QTest.keyClicks(target, "x")
        application.processEvents()
        editor = application.focusWidget()
        assert isinstance(editor, QLineEdit)
        assert table.isAncestorOf(editor)
        rect = table.visualItemRect(table.currentItem())
        assert table.viewport().rect().contains(rect)
        top = table.viewport().mapTo(scroll.viewport(), rect.topLeft()).y()
        bottom = table.viewport().mapTo(scroll.viewport(), rect.bottomLeft()).y()
        assert 0 <= top <= bottom < scroll.viewport().height()
        if start != "add":
            assert "x" in editor.text()
    finally:
        scroll.close()
        scroll.deleteLater()
        application.processEvents()


def test_table_add_row_starts_typing_and_tab_edits_next_cell(editor_window):
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QLineEdit, QPushButton

    application = QApplication.instance()
    rows = Rows(["Alias", "Canonical value"], lambda: None)
    rows.show()
    rows.activateWindow()
    application.processEvents()
    try:
        add = next(button for button in rows.findChildren(QPushButton) if button.text() == "Add row")
        QTest.mouseClick(add, Qt.MouseButton.LeftButton)
        assert isinstance(application.focusWidget(), QLineEdit)
        QTest.keyClicks(application.focusWidget(), "mp5navy")
        QTest.keyClick(application.focusWidget(), Qt.Key.Key_Tab)
        application.processEvents()
        assert isinstance(application.focusWidget(), QLineEdit)
        QTest.keyClicks(application.focusWidget(), "mp5")
        QTest.keyClick(application.focusWidget(), Qt.Key.Key_Return)
        application.processEvents()
        assert rows.values() == [["mp5navy", "mp5"], ["", ""]]
        rect = rows.table.visualItemRect(rows.table.item(0, 1))
        QTest.mouseClick(rows.table.viewport(), Qt.MouseButton.LeftButton, pos=rect.center())
        QTest.mouseDClick(rows.table.viewport(), Qt.MouseButton.LeftButton, pos=rect.center())
        application.processEvents()
        assert isinstance(application.focusWidget(), QLineEdit)
        QTest.keyClick(application.focusWidget(), Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
        QTest.keyClicks(application.focusWidget(), "mp5k")
        QTest.keyClick(application.focusWidget(), Qt.Key.Key_Return)
        application.processEvents()
        assert rows.values() == [["mp5navy", "mp5k"], ["", ""]]
    finally:
        rows.close()


@pytest.mark.parametrize("headings,column", [
    (["Value"], 0),
    (["Alias", "Canonical value"], 0),
    (["Alias", "Canonical value"], 1),
])
def test_enter_in_last_row_creates_next_row(editor_window, headings, column):
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QLineEdit

    application = QApplication.instance()
    rows = Rows(headings, lambda: None)
    rows.set_values([["first"] + [""] * (len(headings) - 1),
                     ["last"] + [""] * (len(headings) - 1)])
    rows.show()
    rows.activateWindow()
    application.processEvents()
    try:
        rows.table.setCurrentCell(0, 0)
        rows.table.editItem(rows.table.item(0, 0))
        application.processEvents()
        QTest.keyClick(application.focusWidget(), Qt.Key.Key_Return)
        application.processEvents()
        assert rows.table.rowCount() == 2

        rows.table.setCurrentCell(1, column)
        rows.table.editItem(rows.table.item(1, column))
        application.processEvents()
        QTest.keyClick(application.focusWidget(), Qt.Key.Key_Return)
        application.processEvents()
        assert rows.table.rowCount() == 3
        assert rows.table.currentRow() == 2
        assert rows.table.currentColumn() == 0
        assert isinstance(application.focusWidget(), QLineEdit)
        assert rows.values()[:2] == [["first"] + [""] * (len(headings) - 1),
                                     ["last"] + [""] * (len(headings) - 1)]
    finally:
        rows.close()


def test_enter_on_selected_last_row_creates_next_row(editor_window):
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QLineEdit

    application = QApplication.instance()
    rows = Rows(["Value"], lambda: None)
    rows.set_values([["existing"]])
    rows.show()
    rows.activateWindow()
    application.processEvents()
    try:
        rows.table.setCurrentCell(0, 0)
        rows.table.setFocus()
        QTest.keyClick(rows.table, Qt.Key.Key_Return)
        application.processEvents()
        assert rows.values() == [["existing"], [""]]
        assert isinstance(application.focusWidget(), QLineEdit)
    finally:
        rows.close()


def test_row_actions_use_selected_cell(editor_window):
    from PySide6.QtCore import QItemSelectionModel
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QLineEdit, QPushButton

    application = QApplication.instance()
    rows = Rows(["Alias", "Canonical value"], lambda: None)
    rows.set_values([["first", "one"], ["second", "two"], ["third", "three"]])
    rows.show()
    rows.activateWindow()
    application.processEvents()
    try:
        buttons = {button.text(): button for button in rows.findChildren(QPushButton)}
        add, remove = buttons["Add row"], buttons["Remove row"]
        assert not remove.isEnabled()
        rows.table.setCurrentCell(0, 1)
        assert remove.isEnabled()
        QTest.mouseClick(add, Qt.MouseButton.LeftButton)
        application.processEvents()
        assert rows.values() == [
            ["first", "one"], ["", ""], ["second", "two"], ["third", "three"]
        ]
        assert rows.table.currentRow() == 1
        assert isinstance(application.focusWidget(), QLineEdit)

        rows.table.itemDelegate().commitData.emit(application.focusWidget())
        rows.table.itemDelegate().closeEditor.emit(application.focusWidget())
        rows.clear_selection()
        rows.table.setCurrentCell(2, 0, QItemSelectionModel.SelectionFlag.NoUpdate)
        assert not rows.table.selectedItems()
        assert not remove.isEnabled()
        rows.remove()
        assert rows.table.rowCount() == 4
        QTest.mouseClick(add, Qt.MouseButton.LeftButton)
        application.processEvents()
        assert rows.values()[-1] == ["", ""]
        rows.table.itemDelegate().commitData.emit(application.focusWidget())
        rows.table.itemDelegate().closeEditor.emit(application.focusWidget())
        rows.table.setCurrentCell(2, 1)
        QTest.mouseClick(remove, Qt.MouseButton.LeftButton)
        assert rows.values() == [["first", "one"], ["", ""], ["third", "three"], ["", ""]]
    finally:
        rows.close()


def test_table_search_highlights_and_wraps_matches(editor_window):
    from PySide6.QtWidgets import QStyleOptionViewItem

    rows = Rows(["Alias", "Canonical value"], lambda: None)
    rows.set_values([["MP5", "Pistol"], ["Rifle", "mp5sd"], ["mp5k", "Shotgun"]])
    rows.search.setText("Mp5")
    assert rows.matches() == [(0, 0), (1, 1), (2, 0)]
    assert rows.next_match.isEnabled() and rows.previous_match.isEnabled()

    option = QStyleOptionViewItem()
    delegate = rows.table.itemDelegate()
    delegate.initStyleOption(option, rows.table.model().index(1, 1))
    assert option.backgroundBrush.color().isValid()
    rows.move_match(1)
    assert (rows.table.currentRow(), rows.table.currentColumn()) == (0, 0)
    rows.move_match(-1)
    assert (rows.table.currentRow(), rows.table.currentColumn()) == (2, 0)
    rows.search.setText("missing")
    assert not rows.next_match.isEnabled() and not rows.previous_match.isEnabled()
    rows.search.clear()
    assert rows.matches() == []


def open_weapon_field(window, filename="VALORANT.yaml"):
    window.panel("Config")
    editor = window.config_editor
    select_game(editor, filename)
    editor.tabs.setCurrentIndex(1)
    editor.fields.setCurrentRow(next(
        index for index in range(editor.fields.count()) if editor.fields.item(index).text() == "weapon"
    ))
    QApplication.processEvents()
    return editor


def wait_for_config_change(predicate):
    from PySide6.QtTest import QTest

    deadline = time.monotonic() + 2
    while not predicate():
        assert time.monotonic() < deadline, "Game configuration did not update within two seconds"
        QTest.qWait(20)


def add_external_weapon(path, weapon, atomic=False):
    config = GameFile(path)
    draft = config.draft()
    draft["fields"]["weapon"].setdefault("values", []).append(weapon)
    if atomic:
        config.save(draft, path.parent)
    else:
        with path.open("w", encoding="utf-8") as output:
            yaml_parser().dump(draft, output)


def test_external_edit_reloads_and_keeps_game_tab_and_field(editor_window):
    window = editor_window
    editor = open_weapon_field(window)
    selected = editor.games.currentItem().data(Qt.ItemDataRole.UserRole)
    report = window.root / "configs/validation-report.txt"
    assert "Result: no problems" in report.read_text(encoding="utf-8")
    path = editor.source.path
    for weapon, atomic in (("Spectre2", True), ("Spectre3", False)):
        add_external_weapon(path, weapon, atomic)
        wait_for_config_change(lambda: weapon.casefold() in window.registry.game("VALORANT").values)
        assert editor.games.currentItem().data(Qt.ItemDataRole.UserRole) == selected
        assert editor.tabs.currentIndex() == 1
        assert editor.field_key == "weapon"
        assert [weapon, ""] in editor.values.values()
        assert editor.status.text() == "Updated from disk: VALORANT"
    editor.tabs.setCurrentIndex(0)
    assert not editor.status.text()


@pytest.mark.parametrize("clear", ["edit", "game", "leave"])
def test_disk_update_notice_names_games_and_clears(editor_window, clear):
    window = editor_window
    editor = open_weapon_field(window)
    window.panel("Home")
    for index in range(5):
        (editor.directory / f"Added {index}.yaml").write_text(
            f"name: Added {index}\ncode: AD{index}\nfields: {{}}\ndisplay_order: [mainline]\n",
            encoding="utf-8",
        )
    (editor.directory / "Broken.yaml").write_text("name: [", encoding="utf-8")
    assert window.check_external_game_configs()
    window.panel("Config")
    assert editor.status.text() == "Updated from disk: Added 0, Added 1, Added 2 and 2 more"
    if clear == "edit":
        editor.example.setText("Changed command example")
    elif clear == "game":
        select_game(editor, "Escape from Tarkov.yaml")
    else:
        window.panel("Home")
        window.panel("Config")
    assert not editor.status.text()


@pytest.mark.parametrize("reload_path", ["watcher", "manual", "hidden"])
def test_external_edit_resets_only_changed_game_undo_history(editor_window, reload_path):
    window = editor_window
    editor = open_weapon_field(window, "Escape from Tarkov.yaml")
    editor.example.setText("Other game's saved example")
    assert editor.save(), editor.status.text()
    editor = open_weapon_field(window)
    initial_example = editor.example.text()
    editor.example.setText("Saved VALORANT example")
    assert editor.save(), editor.status.text()
    editor.example.setText("Unsaved VALORANT example")
    window.undo()
    assert window.undo_button.isEnabled() and window.redo_button.isEnabled()
    assert not editor.dirty

    if reload_path == "hidden":
        window.panel("Home")
    add_external_weapon(editor.source.path, "AgentRifle", atomic=True)
    if reload_path == "manual":
        editor.reload()
    wait_for_config_change(lambda: "agentrifle" in window.registry.game("VALORANT").values)
    if reload_path == "hidden":
        window.panel("Config")

    assert not window.undo_button.isEnabled()
    assert not window.redo_button.isEnabled()
    window.undo()
    assert not editor.dirty
    assert "AgentRifle" in editor.collect()["fields"]["weapon"]["values"]
    editor.revert()
    editor.revert()
    assert editor.example.text() == initial_example
    window.undo()
    assert not editor.dirty
    assert "AgentRifle" in editor.collect()["fields"]["weapon"]["values"]
    select_game(editor, "Escape from Tarkov.yaml")
    assert window.undo_button.isEnabled()


def test_external_edit_adds_and_removes_games_while_config_is_hidden(editor_window):
    window = editor_window
    editor = open_weapon_field(window)
    window.panel("Home")
    target = editor.directory / "New Game.yaml"
    target.write_text("name: New Game\ncode: NEW\nfields: {}\ndisplay_order: [mainline]\n", encoding="utf-8")
    wait_for_config_change(lambda: window.registry.game("New Game") is not None)
    window.panel("Config")
    assert editor.games.findItems("New Game", Qt.MatchFlag.MatchExactly)
    assert editor.field_key == "weapon"
    assert editor.tabs.currentIndex() == 1
    select_game(editor, target.name)
    target.unlink()
    wait_for_config_change(lambda: window.registry.game("New Game") is None)
    assert not editor.games.findItems("New Game", Qt.MatchFlag.MatchExactly)
    assert not editor.dirty


def test_own_save_no_reload_from_watcher(editor_window, monkeypatch):
    from PySide6.QtTest import QTest

    window = editor_window
    editor = open_weapon_field(window)
    reload_configs = window.reload_configs
    calls = []

    def record_reload(**kwargs):
        calls.append(None)
        reload_configs(**kwargs)

    monkeypatch.setattr(window, "reload_configs", record_reload)
    editor.values.add(["Practice Rifle"])
    assert editor.save(), editor.status.text()
    assert len(calls) == 1
    QTest.qWait(850)
    assert len(calls) == 1
    assert editor.save_button.text() == "Saved"


@pytest.mark.parametrize("new_draft", [False, True])
def test_dirty_draft_external_edit_waits_for_discard(editor_window, monkeypatch, new_draft):
    window = editor_window
    editor = open_weapon_field(window)
    target = editor.source.path
    if new_draft:
        def create(dialog):
            dialog.name.setText("Draft Game")
            dialog.code.setText("DRFT")
            return QDialog.DialogCode.Accepted

        monkeypatch.setattr(NewGameDialog, "exec", create)
        editor.new_game()
    editor.example.setText("Unsaved command example")
    previous_registry = window.registry
    add_external_weapon(target, "Spectre2")
    wait_for_config_change(lambda: window.external_game_configs_pending)
    assert editor.example.text() == "Unsaved command example"
    assert editor.status.text().startswith("Game configuration files changed on disk.")
    assert window.registry is previous_registry
    if not new_draft:
        assert not editor.save()
        assert "changed outside DFSorter" in editor.status.text()

    monkeypatch.setattr(QMessageBox, "exec", lambda _dialog: QMessageBox.StandardButton.Discard)
    assert editor.confirm_discard()
    assert "spectre2" in window.registry.game("VALORANT").values
    assert not window.external_game_configs_pending
    assert not editor.dirty
    assert editor.example.text() != "Unsaved command example"
    assert not editor.games.findItems("Draft Game", Qt.MatchFlag.MatchExactly)


def test_dirty_draft_external_edit_applies_when_another_game_is_saved(editor_window):
    window = editor_window
    editor = open_weapon_field(window)
    editor.example.setText("Saved VALORANT example")
    assert editor.save(), editor.status.text()
    assert window.undo_button.isEnabled()
    open_weapon_field(window, "Escape from Tarkov.yaml")
    editor.example.setText("Saved command example")
    add_external_weapon(editor.directory / "VALORANT.yaml", "Spectre2", atomic=True)
    wait_for_config_change(lambda: window.external_game_configs_pending)
    assert editor.save(), editor.status.text()
    assert "spectre2" in window.registry.game("VALORANT").values
    assert editor.example.text() == "Saved command example"
    assert editor.tabs.currentIndex() == 1
    assert editor.field_key == "weapon"
    assert not window.external_game_configs_pending
    assert window.undo_button.isEnabled()
    select_game(editor, "VALORANT.yaml")
    assert not window.undo_button.isEnabled()


def test_yaml_menu_opens_folder_guide_and_selected_file(editor_window, monkeypatch):
    editor = open_weapon_field(editor_window)
    button = editor.yaml_button
    assert button.popupMode() == QToolButton.ToolButtonPopupMode.MenuButtonPopup
    show_file, guide = button.menu().actions()
    assert [item.text() for item in (show_file, guide)] == [
        "Show game file in Explorer", "Open agent guide",
    ]
    launched = []
    opened = []
    monkeypatch.setattr(config_editor.subprocess, "Popen", launched.append)
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda url: opened.append(Path(url.toLocalFile())))
    assert show_file.isEnabled()
    assert guide.isEnabled()
    show_file.trigger()
    guide.trigger()
    button.click()
    assert launched == [["explorer.exe", "/select,", str(editor.source.path)]]
    assert opened == [agent_guide_path(), editor.directory]

    monkeypatch.setattr(config_editor, "agent_guide_path", lambda: editor.directory / "missing-guide.md")

    def create(dialog):
        dialog.name.setText("Draft Game")
        dialog.code.setText("DRFT")
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(NewGameDialog, "exec", create)
    editor.new_game()
    assert not show_file.isEnabled()
    assert not guide.isEnabled()
    assert guide.toolTip() == "Agent guide not found"


@pytest.mark.parametrize("clear", ["edit", "tab", "game", "leave"])
def test_disk_update_notice_shows_beside_a_learned_game(editor_window, clear):
    from PySide6.QtTest import QTest

    window = editor_window
    editor = learn_example_game(window)
    pane = editor.learned_identity
    add_external_weapon(editor.directory / "VALORANT.yaml", "Spectre2")
    assert window.check_external_game_configs()
    QApplication.processEvents()
    assert editor.content.currentWidget() is pane
    assert pane.status.isVisible()
    assert pane.status.text() == "Updated from disk: VALORANT"
    if clear == "edit":
        QTest.keyClick(pane.code, Qt.Key.Key_End)
        QTest.keyClick(pane.code, Qt.Key.Key_X, Qt.KeyboardModifier.ShiftModifier)
    elif clear == "tab":
        pane.tabs.setCurrentIndex(1)
    elif clear == "game":
        select_game(editor, "VALORANT.yaml")
    else:
        window.panel("Home")
        window.panel("Config")
    assert not pane.status.text()
    assert not pane.status.isVisible()


def open_agent_panel(editor):
    editor.agent_button.click()
    QApplication.processEvents()
    return editor.agent_dialog


def learn_example_game(window):
    window.catalogue.learn_game("example_game", "Example Game", code="EXG")
    window.load_game_registry()
    window.panel("Config")
    editor = window.config_editor
    editor.refresh_files(game_name="Example Game")
    editor.load_selected(editor.games.currentItem())
    QApplication.processEvents()
    return editor


@pytest.mark.parametrize("game", ["yaml", "learned", "draft"])
def test_agent_button_opens_a_panel_that_copies_the_selected_game(
    editor_window, monkeypatch, game,
):
    window = editor_window
    if game == "learned":
        editor = learn_example_game(window)
        expected = "Selected game: Example Game (code EXG), no YAML file yet"
    else:
        editor = open_weapon_field(window)
        expected = f"Selected game: VALORANT ({editor.source.path})"
    if game == "draft":
        def create(dialog):
            dialog.name.setText("Draft Game")
            dialog.code.setText("DRFT")
            return QDialog.DialogCode.Accepted

        monkeypatch.setattr(NewGameDialog, "exec", create)
        editor.new_game()
        expected = "Selected game: Draft Game, not saved yet"
    assert editor.agent_button.isVisible()
    dialog = open_agent_panel(editor)
    assert dialog.warning.isVisible() == (game == "draft")
    dialog.request.setPlainText("shorter weapon aliases")
    dialog.copy_button.click()
    lines = QApplication.clipboard().text().splitlines()
    assert expected in lines
    assert f"DFSorter folder: {window.root.resolve()}" in lines
    assert "DFSorter version: source" in lines
    assert f"Guide (read first): {agent_guide_path()}" in lines
    assert lines[-1] == "shorter weapon aliases"
    dialog.close_button.click()
    QApplication.processEvents()
    assert editor.agent_dialog is None
    assert open_agent_panel(editor).request.toPlainText() == "shorter weapon aliases"
    editor.agent_dialog.reject()


def test_agent_button_settles_after_the_first_copied_prompt(editor_window, monkeypatch):
    monkeypatch.setattr(agent_edit, "windows_animations_enabled", lambda: True)
    window = editor_window
    editor = open_weapon_field(window)
    button = editor.agent_button
    size = button.size()
    assert size.height() == window.page_strips["Config"].height()
    assert button.y() == 0
    header = window.page_strips["Config"]
    visible_right = button.x() + button.width() - SIZES["agent_glow"]
    assert header.width() - visible_right == SIZES["lite_heading_inset"]
    assert button.animation.state() == QAbstractAnimation.State.Running
    window.panel("Home")
    assert button.animation.state() == QAbstractAnimation.State.Stopped
    window.panel("Config")
    assert button.animation.state() == QAbstractAnimation.State.Running
    dialog = open_agent_panel(editor)
    dialog.copy_button.click()
    dialog.reject()
    assert button.used and button.glow == 0
    assert button.animation.state() == QAbstractAnimation.State.Stopped
    assert button.size() == size
    assert yaml.safe_load(window.settings_path.read_text(encoding="utf-8"))["agent_edit_used"] is True
    window.panel("Home")
    window.panel("Config")
    assert button.animation.state() == QAbstractAnimation.State.Stopped


def test_agent_button_stays_still_without_windows_animation(editor_window, monkeypatch):
    monkeypatch.setattr(agent_edit, "windows_animations_enabled", lambda: False)
    button = open_weapon_field(editor_window).agent_button
    assert button.isVisible()
    assert button.animation.state() == QAbstractAnimation.State.Stopped
    assert button.glow > 0


def test_paste_multiline_inserts_rows(editor_window):
    from PySide6.QtTest import QTest

    editor = open_weapon_field(editor_window)
    table = editor.values.table
    before = editor.values.raw_values()
    table.setCurrentCell(1, 0)
    table.setFocus()
    QApplication.clipboard().setText("Practice Pistol\r\nPractice Rifle\r\n")
    QTest.keyClick(table, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
    assert editor.values.raw_values() == before[:2] + [
        [value] + [""] * (table.columnCount() - 1) for value in ("Practice Pistol", "Practice Rifle")
    ] + before[2:]
    editor.undo()
    assert editor.values.raw_values() == before
    assert editor.edit_history().pending() is None


def test_paste_tab_separated_fills_columns(editor_window):
    from PySide6.QtTest import QTest

    rows = Rows(["Value", "Aliases"], lambda: None)
    rows.set_values([["Rifle", "r"]])
    table = rows.table
    clipboard = QApplication.clipboard()
    clipboard.setText("Sidearm\ts, side\textra\nShotgun\n")
    QTest.keyClick(table, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
    assert rows.raw_values() == [["Rifle", "r"], ["Sidearm", "s, side"], ["Shotgun", ""]]
    table.setCurrentCell(1, 1)
    clipboard.setText("side")
    QTest.keyClick(table, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
    assert rows.raw_values()[1] == ["Sidearm", "side"]


@pytest.mark.parametrize("action", ["delete", "button"])
def test_delete_removes_selected_rows_as_one_undo(editor_window, action):
    from PySide6.QtCore import QItemSelectionModel
    from PySide6.QtTest import QTest

    editor = open_weapon_field(editor_window)
    rows = editor.values
    before = rows.raw_values()
    rows.table.setCurrentCell(0, 0)
    rows.table.selectionModel().select(rows.table.model().index(2, 0), QItemSelectionModel.SelectionFlag.Select)
    rows.table.setFocus()
    flags = Qt.KeyboardModifier.NoModifier
    if action == "delete":
        QTest.keyClick(rows.table, Qt.Key.Key_Delete, flags)
    else:
        QTest.mouseClick(rows.remove_button, Qt.MouseButton.LeftButton)
    assert rows.raw_values() == [before[1], *before[3:]]
    editor.undo()
    assert rows.raw_values() == before
    assert editor.edit_history().pending() is None


def test_field_type_popup_shows_both_options_without_scrolling(editor_window):
    application = QApplication.instance()
    editor_window.panel("Config")
    combo = editor_window.config_editor.field_type
    assert [combo.itemText(index) for index in range(combo.count())] == ["enum", "freeform"]
    closed_height = combo.height()
    combo.showPopup()
    application.processEvents()
    try:
        view = combo.view()
        assert view.sizeHintForRow(0) >= 20
        assert view.viewport().height() >= sum(view.sizeHintForRow(index) for index in range(combo.count()))
        assert not view.verticalScrollBar().isVisible()
        assert combo.height() == closed_height
    finally:
        combo.hidePopup()

    long_combo = QComboBox()
    long_combo.addItems([str(index) for index in range(20)])
    long_combo.show()
    long_combo.showPopup()
    application.processEvents()
    try:
        assert long_combo.view().verticalScrollBar().isVisible()
    finally:
        long_combo.hidePopup()
        long_combo.close()


def test_localized_field_type_labels_save_yaml_tokens(zh_cn, editor_window):
    editor = open_weapon_field(editor_window)
    combo = editor.field_type
    assert [combo.itemText(index) for index in range(combo.count())] == ["预设值", "自由文本"]
    assert combo.currentData() == "enum"

    for field_type in ("freeform", "enum"):
        combo.setCurrentIndex(combo.findData(field_type))
        assert editor.save(), editor.status.text()
        saved = yaml_parser().load(editor.source.path.read_text(encoding="utf-8"))
        assert saved["fields"]["weapon"]["type"] == field_type


def test_reserved_field_details_explain_syntax_and_remain_read_only(editor_window):
    editor_window.panel("Config")
    editor = editor_window.config_editor
    select_game(editor, "Counter-strike 2.yaml")
    editor.tabs.setCurrentIndex(1)

    for field, syntax in (("kill", "3K"), ("clutch", "1v4")):
        editor.fields.setCurrentRow(
            next(index for index in range(editor.fields.count())
                 if editor.fields.item(index).text() == field)
        )
        assert editor.reserved_note.isVisible()
        assert syntax in editor.reserved_note.text()
        assert not editor.field_type.isVisible()
        assert not editor.multiple.isVisible()
        assert not editor.prefixes.isVisible()
        assert not editor.values.isVisible()
        assert not editor.links.isVisible()


def test_matching_help_explains_case_rules(editor_window, monkeypatch):
    editor = open_weapon_field(editor_window)
    messages = []
    monkeypatch.setattr(QMessageBox, "information", lambda _parent, title, text: messages.append((title, text)))
    assert editor.matching_help.accessibleName() == "How matching works"
    for kind in ("enum", "freeform"):
        editor.field_type.setCurrentIndex(editor.field_type.findData(kind))
        assert editor.matching_help.isVisible() and editor.matching_help.isEnabled()
        editor.matching_help.click()
        title, text = messages[-1]
        assert title == "How matching works"
        assert text == editor.matching_help.toolTip()
        assert "ignores case" in text
        assert "Lowercase working titles and generated filenames" in text
    for field in ("kill", "clutch"):
        editor.fields.setCurrentItem(editor.fields.findItems(field, Qt.MatchFlag.MatchExactly)[0])
        assert not editor.matching_help.isVisible()


def test_inference_link_note_has_no_blank_row_below_it(editor_window):
    application = QApplication.instance()
    editor_window.panel("Config")
    editor = editor_window.config_editor
    select_game(editor, "Counter-strike 2.yaml")
    editor.fields.setCurrentRow(
        next(index for index in range(editor.fields.count())
             if editor.fields.item(index).text() == "weapon")
    )
    editor.tabs.setCurrentIndex(1)
    application.processEvents()

    assert editor.links.hint.isVisible()
    assert editor.links.hint.height() == editor.links.hint.heightForWidth(editor.links.hint.width())
    assert editor.links.hint.geometry().bottom() == editor.links.height() - 1


def test_config_sidebar_header_search_and_rows_have_nonoverlapping_vertical_space(editor_window):
    application = QApplication.instance()
    editor_window.panel("Config")
    games = editor_window.config_editor.games
    application.processEvents()
    assert games.count() >= 2
    first = games.visualItemRect(games.item(0))
    second = games.visualItemRect(games.item(1))
    header = editor_window.config_editor.sidebar_header
    search = editor_window.config_editor.game_search
    assert first.height() >= games.fontMetrics().height() + 6
    assert second.top() >= first.bottom() + 1
    assert header.height() == 36
    assert header.label.text() == "Games" and header.label.property("litePanelHeading") is True
    glyph = header.layout().itemAt(0).widget()
    assert glyph.property("headingIcon") == "gamepad-2"
    assert glyph.x() == 15 and header.label.x() - glyph.geometry().right() - 1 == 8
    assert editor_window.config_editor.new_game_button.size() == QSize(22, 22)
    assert editor_window.config_editor.reload_button.size() == QSize(22, 22)
    assert search.geometry().left() == 12
    assert search.geometry().right() == header.width() - 13
    assert search.mapTo(editor_window.left, QPoint()).y() >= 8
    assert games.mapTo(editor_window.left, games.rect().topRight()).x() == search.mapTo(editor_window.left, search.rect().topRight()).x()
    assert games.mapTo(editor_window.left, games.rect().topLeft()).y() == (
        editor_window.config_editor.sidebar_search.geometry().bottom() + 1
    )


def test_config_game_navigator_shows_summary_and_invalid_files(editor_window):
    editor = editor_window.config_editor
    assert editor.games.count() == 0
    assert editor.source is None
    editor_window.panel("Config")
    assert editor.source is not None
    apex = next(editor.games.item(index) for index in range(editor.games.count())
                if editor.games.item(index).data(Qt.ItemDataRole.UserRole) == "Apex Legends.yaml")
    assert apex.text() == "Apex Legends"
    assert apex.data(GAME_SUMMARY_ROLE) == "APX · 5 fields"
    assert apex.data(GAME_SIZE_ROLE) == yaml_size_text(
        (editor.directory / "Apex Legends.yaml").stat().st_size
    )

    invalid = editor.directory / "Invalid.yaml"
    invalid.write_text("name: [", encoding="utf-8")
    editor_window.reload_configs()
    editor.refresh_files(select="Invalid.yaml")
    broken = editor.games.currentItem()
    assert broken.text() == "Invalid"
    assert broken.data(GAME_SUMMARY_ROLE) == "Invalid configuration"
    assert broken.data(GAME_SIZE_ROLE) == "7 B"
    assert not editor.tabs.isTabEnabled(0)


@pytest.mark.parametrize("size, label", [
    (0, "0 B"), (1023, "1023 B"), (1024, "1.0 KB"), (1536, "1.5 KB"),
])
def test_yaml_size_text_uses_binary_kilobytes(size, label):
    assert yaml_size_text(size) == label


def test_config_game_search_filters_without_changing_open_draft(editor_window):
    from PySide6.QtTest import QTest

    window = editor_window
    window.panel("Config")
    editor = window.config_editor
    assert QApplication.focusWidget() is editor.game_search
    editor.game_search.setText("old query")
    window.panel("Home")
    window.panel("Config")
    assert QApplication.focusWidget() is editor.game_search
    assert editor.game_search.selectedText() == "old query"
    QTest.keyClicks(editor.game_search, "val")
    assert editor.game_search.text() == "val"
    editor.game_search.clear()
    select_game(editor, "VALORANT.yaml")
    editor.example.setText("unsaved search draft")
    selected = editor.games.currentItem()
    editor.game_search.setText("apx")
    visible = [editor.games.item(index).text() for index in range(editor.games.count())
               if not editor.games.item(index).isHidden()]
    assert visible == ["Apex Legends"]
    assert editor.games.currentItem() is selected
    assert editor.example.text() == "unsaved search draft"
    editor.game_search.setText("no matching game")
    assert all(editor.games.item(index).isHidden() for index in range(editor.games.count()))
    assert editor.games.currentItem() is selected
    editor.game_search.clear()
    assert all(not editor.games.item(index).isHidden() for index in range(editor.games.count()))


@pytest.mark.parametrize("existing", [False, True])
def test_table_empty_double_click_adds_editable_row(editor_window, existing):
    from PySide6.QtCore import QPoint
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QLineEdit

    application = QApplication.instance()
    window = editor_window
    window.panel("Config")
    editor = window.config_editor
    editor.tabs.setCurrentIndex(0)
    rows = editor.game_aliases
    rows.set_values([["existing"]] if existing else [])
    editor.last_state = editor.history_state()
    editor.edit_history().undo_stack.clear()
    application.processEvents()
    blank = QPoint(10, rows.table.viewport().height() - 5)
    assert not rows.table.indexAt(blank).isValid()
    QTest.mouseClick(rows.table.viewport(), Qt.MouseButton.LeftButton, pos=blank)
    assert rows.table.rowCount() == int(existing)
    QTest.mouseDClick(rows.table.viewport(), Qt.MouseButton.LeftButton, pos=blank)
    application.processEvents()
    assert rows.table.rowCount() == int(existing) + 1
    assert rows.table.currentRow() == int(existing)
    assert rows.table.currentColumn() == 0
    assert isinstance(application.focusWidget(), QLineEdit)
    QTest.keyClicks(application.focusWidget(), "newalias")
    QTest.keyClick(application.focusWidget(), Qt.Key.Key_Return)
    application.processEvents()
    assert rows.values()[-2:] == [["newalias"], [""]]
    editor.undo()  # Enter-created row
    editor.undo()  # typing
    editor.undo()  # row creation
    assert rows.values() == ([["existing"]] if existing else [])


def test_table_selected_click_and_shared_selection(editor_window):
    from PySide6.QtCore import QPoint
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QLineEdit, QPushButton

    application = QApplication.instance()
    window = editor_window
    window.panel("Config")
    editor = window.config_editor
    editor.load_game("Escape from Tarkov.yaml")
    editor.tabs.setCurrentIndex(1)
    editor.fields.setCurrentRow(next(
        index for index in range(editor.fields.count())
        if editor.fields.item(index).text() == "weapon"
    ))
    editor.values.set_values([["mp5", "mp5navy"]])
    editor.prefixes.set_values([["wpn"]])
    application.processEvents()

    def click(rows, column=0):
        rect = rows.table.visualItemRect(rows.table.item(0, column))
        QTest.mouseClick(rows.table.viewport(), Qt.MouseButton.LeftButton, pos=rect.center())
        application.processEvents()

    # Switching columns must highlight exactly the clicked cell, even in the same row.
    for column in (0, 1, 0):
        click(editor.values, column)
        assert editor.values.table.selectedItems() == [editor.values.table.item(0, column)]
        assert editor.values.table.currentColumn() == column
    click(editor.values, 1)
    click(editor.values, 1)
    QTest.qWait(application.doubleClickInterval() + 50)
    assert isinstance(application.focusWidget(), QLineEdit)
    QTest.keyClick(application.focusWidget(), Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    QTest.keyClicks(application.focusWidget(), "mp5k")

    # Crossing tables commits the active editor and removes both selection and current cell.
    click(editor.prefixes)
    assert editor.values.values() == [["mp5", "mp5k"]]
    assert not editor.values.table.selectedItems()
    assert editor.values.table.currentRow() == -1
    assert len(editor.prefixes.table.selectedItems()) == 1
    assert not editor.links.table.selectedItems()

    editor.values.table.setFocus()
    QTest.keyClick(editor.values.table, Qt.Key.Key_Down)
    application.processEvents()
    assert len(editor.values.table.selectedItems()) == 1
    assert not editor.prefixes.table.selectedItems()

    QTest.mouseClick(editor.multiple, Qt.MouseButton.LeftButton)
    assert all(not rows.table.selectedItems() and rows.table.currentRow() == -1
               for rows in editor.findChildren(Rows))

    # Empty viewport space also deselects, while Remove row retains its target.
    click(editor.values)
    QTest.mouseClick(editor.values.table.viewport(), Qt.MouseButton.LeftButton,
                     pos=QPoint(10, editor.values.table.viewport().height() - 5))
    assert not editor.values.table.selectedItems()
    assert editor.values.table.currentRow() == -1
    click(editor.values)
    remove = next(button for button in editor.values.findChildren(QPushButton)
                  if button.text() == "Remove row")
    QTest.mouseClick(remove, Qt.MouseButton.LeftButton)
    assert editor.values.table.rowCount() == 0


def test_config_page_edits_game_and_refreshes_registry(editor_window):
    window = editor_window
    window.panel("Config")
    editor = window.config_editor
    assert editor.sidebar.isVisible()
    assert window.library.isHidden()
    for index in range(editor.games.count()):
        if editor.games.item(index).data(Qt.ItemDataRole.UserRole) == "VALORANT.yaml":
            editor.games.setCurrentRow(index)
            break
    editor.example.setText("jett vandal -- example")
    for index, (key, _, _) in enumerate(editor.presentation.entries()):
        if key == "weapon":
            editor.presentation.setCurrentRow(index)
            editor.move_order(-1)
            break
    for index, (key, _, _) in enumerate(editor.presentation.entries()):
        if key == "map":
            editor.presentation.change_entry(editor.presentation.item(index), review="Suggested")
            break
    assert editor.dirty and editor.save_button.isEnabled()
    assert editor.save(), editor.status.text()
    assert window.registry.game("VALORANT").command_example == "jett vandal -- example"
    assert window.registry.game("VALORANT").display_order.index("weapon") < window.registry.game(
        "VALORANT"
    ).display_order.index("map")
    assert "map" in window.registry.game("VALORANT").suggested_fields
    assert not editor.dirty


def select_game(editor, filename):
    for index in range(editor.games.count()):
        if editor.games.item(index).data(Qt.ItemDataRole.UserRole) == filename:
            editor.games.setCurrentRow(index)
            return
    raise AssertionError(filename)


def test_identity_panes_align_in_dark(editor_window):
    window = editor_window
    window.catalogue.learn_game("example_game", "Example Game", aliases=("Recording label",))
    window.load_game_registry()
    window.panel("Config")
    editor = window.config_editor
    learned = editor.learned_identity
    item, = editor.games.findItems("Example Game", Qt.MatchFlag.MatchExactly)
    editor.games.setCurrentItem(item)
    QApplication.processEvents()
    assert learned.isVisible() and learned.tabs.currentIndex() == 0
    learned_x = learned.name.mapTo(learned, QPoint()).x()
    learned_y = learned.tabs.tabBar().mapTo(learned, QPoint()).y()

    select_game(editor, "VALORANT.yaml")
    editor.tabs.setCurrentIndex(0)
    QApplication.processEvents()
    fields = editor.fields_editor
    assert fields.isVisible()
    assert abs(editor.name.mapTo(fields, QPoint()).x() - learned_x) <= 1
    assert abs(editor.tabs.tabBar().mapTo(fields, QPoint()).y() - learned_y) <= 1


def test_presentation_reorder_visibility_history_and_dialog(editor_window):
    window = editor_window
    window.panel("Config")
    editor = window.config_editor
    select_game(editor, "VALORANT.yaml")
    original = editor.presentation.entries()
    model = editor.presentation.model()
    from PySide6.QtCore import QModelIndex

    assert model.moveRows(QModelIndex(), 0, 1, QModelIndex(), 3)
    assert editor.presentation.entries()[2] == original[0]
    assert editor.presentation.itemWidget(editor.presentation.item(2)) is not None
    editor.presentation.change_entry(editor.presentation.item(2), review="Hidden")
    assert editor.save(), editor.status.text()
    game = window.registry.game("VALORANT")
    assert original[0][0] not in game.review_fields
    window.undo()
    assert editor.presentation.entries()[2][2] == original[0][2]
    window.undo()
    assert editor.presentation.entries() == original
    dialog = AddFieldDialog(editor.draft["fields"], editor)
    assert not dialog.kind.model().item(0).isEnabled()
    assert not dialog.kind.model().item(1).isEnabled()
    dialog.key.setText("rating")
    assert not dialog.add_button.isEnabled()
    dialog.key.setText("note")
    assert dialog.add_button.isEnabled()
    assert dialog.field_definition() == ("note", {"type": "freeform"})
    dialog.field_type.setCurrentIndex(dialog.field_type.findData("enum"))
    assert dialog.field_definition() == ("note", {"type": "enum", "values": []})
    dialog.reject()
    assert "note" not in editor.draft["fields"]


def test_optional_kill_remove_and_readd(editor_window, monkeypatch):
    window = editor_window
    window.panel("Config")
    editor = window.config_editor
    select_game(editor, "Wardogs.yaml")
    editor.fields.setCurrentRow(0)
    editor.remove_field()
    assert editor.save(), editor.status.text()
    assert window.registry.game("Wardogs").fields == {}
    assert not editor.field_type.isEnabled()

    def add_kill(dialog):
        assert dialog.kind.model().item(0).isEnabled()
        dialog.kind.setCurrentIndex(0)
        assert not dialog.field_type.isEnabled()
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(AddFieldDialog, "exec", add_kill)
    editor.add_field()
    assert ("kill", False, "Shown") in editor.presentation.entries()
    assert editor.save(), editor.status.text()
    assert parse_command("3k", "Wardogs", window.registry) == {"metadata": {"kill": 3}}


def test_structured_values_aliases_and_new_game(editor_window, monkeypatch):
    window = editor_window
    window.set_theme("dark")
    window.panel("Config")
    editor = window.config_editor
    select_game(editor, "VALORANT.yaml")
    for index in range(editor.fields.count()):
        if editor.fields.item(index).text() == "weapon":
            editor.fields.setCurrentRow(index)
            break
    editor.values.add(["Ion Blade", "ion"])
    assert editor.save(), editor.status.text()
    assert parse_command("ion", "VALORANT", window.registry)["metadata"] == {
        "weapon": ["Ion Blade"]
    }
    def create(dialog):
        dialog.name.setText("New Game")
        dialog.code.setText("NEW")
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(NewGameDialog, "exec", create)
    editor.new_game()
    assert editor.games.currentItem().text() == "New Game"
    assert editor.games.currentItem().data(GAME_SUMMARY_ROLE) == "NEW · 0 fields"
    assert editor.games.currentItem().data(GAME_SIZE_ROLE) == "Unsaved"
    assert not editor.source.path.exists()
    assert editor.save(), editor.status.text()
    assert window.registry.game("New Game").fields == {}


def test_freeform_named_values_and_aliases_round_trip(editor_window):
    window = editor_window
    window.panel("Config")
    editor = window.config_editor
    select_game(editor, "Escape from Tarkov.yaml")
    editor.tabs.setCurrentIndex(1)
    for index in range(editor.fields.count()):
        if editor.fields.item(index).text() == "weapon":
            editor.fields.setCurrentRow(index)
            break
    assert editor.field_type.currentData() == "freeform"
    assert editor.values.isEnabled() and not editor.values.isHidden()
    assert editor.field_form.labelForField(editor.values).text() == "Named values"
    editor.values.set_values([])
    editor.values.add(["MP5", "mp5navy"])
    editor.field_type.setCurrentIndex(editor.field_type.findData("enum"))
    assert editor.field_form.labelForField(editor.values).text() == "Enum values"
    editor.field_type.setCurrentIndex(editor.field_type.findData("freeform"))
    assert editor.values.values() == [["MP5", "mp5navy"]]
    original = editor.source.path.read_bytes()
    alias_cell = editor.values.table.item(0, 1)
    alias_cell.setText("mp5navy, MAP")
    assert not editor.save()
    assert "conflicts with a field name or prefix" in editor.status.text()
    assert editor.source.path.read_bytes() == original
    alias_cell.setText("mp5navy")
    assert editor.save(), editor.status.text()
    assert parse_command("mp5 mp5navy customs", "Escape from Tarkov", window.registry) == {
        "metadata": {"weapon": ["MP5"], "map": "Customs"}
    }
    assert parse_command("wpn:OtherGun", "Escape from Tarkov", window.registry) == {
        "metadata": {"weapon": ["OtherGun"]}
    }
    editor.reload()
    for index in range(editor.fields.count()):
        if editor.fields.item(index).text() == "weapon":
            editor.fields.setCurrentRow(index)
            break
    assert editor.values.values() == [["MP5", "mp5navy"]]
    editor.example.setText("mp5 customs -- example")
    assert editor.save(), editor.status.text()
    assert window.registry.game("Escape from Tarkov").fields["weapon"]["values"] == ["MP5"]


def test_valorant_values_and_aliases_round_trip(editor_window):
    editor = open_weapon_field(editor_window)
    before = GameFile(editor.source.path).draft()["fields"]
    assert editor.save(), editor.status.text()
    after = GameFile(editor.source.path).draft()["fields"]
    for field, definition in before.items():
        assert after[field].get("values") == definition.get("values")
        assert after[field].get("aliases") == definition.get("aliases")


def test_legacy_comma_aliases_split_on_structured_save(editor_window):
    editor = open_weapon_field(editor_window)
    source = GameFile(editor.source.path)
    draft = source.draft()
    draft["fields"]["agent"]["aliases"]["joy,  kjalt"] = "Killjoy"
    source.save(draft, editor.directory)
    editor.reload()
    editor.fields.setCurrentItem(editor.fields.findItems("weapon", Qt.MatchFlag.MatchExactly)[0])
    assert editor.save(), editor.status.text()
    aliases = GameFile(editor.source.path).draft()["fields"]["agent"]["aliases"]
    assert "joy,  kjalt" not in aliases
    assert aliases["joy"] == aliases["kjalt"] == "Killjoy"


def test_invalid_alias_marks_cell_and_disables_save(editor_window, monkeypatch):
    window = editor_window
    window.panel("Config")
    editor = window.config_editor
    select_game(editor, "VALORANT.yaml")
    editor.fields.setCurrentRow(next(
        index for index in range(editor.fields.count())
        if editor.fields.item(index).text() == "weapon"
    ))
    editor.tabs.setCurrentIndex(1)
    editor.values.add(["", "invalid_alias"])
    item = editor.values.table.item(editor.values.table.rowCount() - 1, 0)

    assert item.font().underline()
    assert item.foreground().color().isValid()
    assert "Value is required" in item.toolTip()
    assert not editor.save_button.isEnabled()
    assert "Value is required" in editor.validation_message.text()

    prompts = []

    def respond(dialog):
        prompts.append((dialog.button(QMessageBox.StandardButton.Save).isEnabled(),
                        dialog.informativeText()))
        return QMessageBox.StandardButton.Cancel

    monkeypatch.setattr(QMessageBox, "exec", respond)
    window.panel("Home")
    assert window.current_panel == "Config"
    assert prompts and not prompts[0][0]
    assert "Value is required" in prompts[0][1]

    editor.values.table.setCurrentCell(item.row(), 0)
    item.setText("Practice Rifle")
    assert not item.font().underline()
    assert editor.save_button.isEnabled()
    assert not editor.validation_message.isVisible()


@pytest.mark.parametrize("table_name,entry,column", [
    ("values", ["vandal"], 0),
    ("prefixes", ["WPN"], 0),
    ("values", ["Practice Rifle", "pr, HH"], 1),
    ("values", ["Practice Rifle", "VaNdAl"], 1),
    ("values", ["Practice Rifle", "pr, PR"], 1),
])
def test_duplicate_config_entry_marks_cell_and_blocks_save(
    editor_window, table_name, entry, column
):
    window = editor_window
    window.panel("Config")
    editor = window.config_editor
    select_game(editor, "VALORANT.yaml")
    editor.fields.setCurrentRow(next(
        index for index in range(editor.fields.count())
        if editor.fields.item(index).text() == "weapon"
    ))
    editor.tabs.setCurrentIndex(1)
    rows = getattr(editor, table_name)
    rows.add(entry)
    item = rows.table.item(rows.table.rowCount() - 1, column)

    assert item.font().underline()
    assert "Duplicate" in item.toolTip()
    assert not editor.save_button.isEnabled()
    assert "Duplicate" in editor.validation_message.text()
    assert not editor.save()

    item.setText("uniqueentry")
    assert not item.font().underline()
    assert editor.save_button.isEnabled()
    assert not editor.validation_message.text()


def test_new_weapon_field_starts_with_wpn_prefix(editor_window, monkeypatch):
    window = editor_window
    window.set_theme("dark")
    window.panel("Config")
    editor = window.config_editor
    def create(dialog):
        dialog.name.setText("New Game")
        dialog.code.setText("NEW")
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(NewGameDialog, "exec", create)
    editor.new_game()
    monkeypatch.setattr(AddFieldDialog, "exec", lambda dialog: (dialog.key.setText("weapon"), QDialog.DialogCode.Accepted)[1])
    editor.add_field()
    assert editor.prefixes.values() == [["wpn"]]
    assert editor.games.currentItem().data(GAME_SUMMARY_ROLE) == "NEW · 1 field"
    assert editor.games.currentItem().data(GAME_SIZE_ROLE) == "Unsaved"


@pytest.mark.parametrize("new_draft", [False, True])
def test_config_exit_warns_about_unsaved_changes(editor_window, monkeypatch, new_draft):
    window = editor_window
    window.set_theme("dark")
    window.panel("Config")
    editor = window.config_editor
    if new_draft:
        def create(dialog):
            dialog.name.setText("New Game")
            dialog.code.setText("NEW")
            return QDialog.DialogCode.Accepted

        monkeypatch.setattr(NewGameDialog, "exec", create)
        editor.new_game()
    else:
        select_game(editor, "VALORANT.yaml")
        editor.example.setText("Unsaved change")

    def cancel(dialog):
        warning = dialog.informativeText()
        if new_draft:
            assert "new game draft has not been saved" in warning
            assert "no configuration file will be created" in warning
        else:
            assert "Unsaved changes will be lost" in warning
        assert dialog.standardButtons() & QMessageBox.StandardButton.Save
        return QMessageBox.StandardButton.Cancel

    monkeypatch.setattr(QMessageBox, "exec", cancel)
    window.close()
    assert window.isVisible()
    assert editor.dirty
    editor.code.setText("INVALID")
    assert not editor.confirm_discard()


@pytest.mark.parametrize("code", ["END", "ENDF", "ABC123"])
def test_long_game_code_survives_creation_editing_and_reload(editor_window, monkeypatch, code):
    from dfsorter.config import source_fallback, title
    from dfsorter.output import export_title

    window = editor_window
    window.set_theme("dark")
    window.panel("Config")
    editor = window.config_editor

    def create(dialog):
        dialog.name.setText("Example Game")
        dialog.code.setText(code)
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(NewGameDialog, "exec", create)
    editor.new_game()
    assert editor.code.text() == code
    assert editor.games.currentItem().data(GAME_SUMMARY_ROLE) == f"{code} · 0 fields"
    assert editor.save(), editor.status.text()
    editor.reload()
    assert editor.code.text() == code
    assert editor.games.currentItem().data(GAME_SUMMARY_ROLE) == f"{code} · 0 fields"
    editor.example.setText("Example")
    assert editor.save(), editor.status.text()
    game = window.registry.game("Example Game")
    assert game.code == code
    clip = {"game": game.name, "source_path": f"{code}_recording.mp4",
            "metadata": {}, "mainline": "", "rating": 4}
    assert source_fallback(clip, game) == "recording"
    assert title(clip, window.registry) == f"{code}_recording"
    assert code + "_" in title(clip, window.registry, rich=True)
    assert export_title(clip, window.registry) == f"{code}_r4 recording"


def test_new_game_dialog_validation_and_draft_discard(editor_window, monkeypatch):
    window = editor_window
    window.set_theme("dark")
    window.panel("Config")
    editor = window.config_editor
    dialog = NewGameDialog(editor.directory, editor)
    assert not dialog.create.isEnabled()
    dialog.name.setText("New Game")
    for code in ("", "nEW", "N", "TOOLONG", "N!"):
        dialog.code.setText(code)
        assert not dialog.create.isEnabled()
    dialog.code.setText("VAL")
    assert not dialog.create.isEnabled()
    dialog.code.setText("N3")
    assert dialog.create.isEnabled()
    for code in ("LONG", "SIXLET"):
        dialog.code.setText(code)
        assert dialog.create.isEnabled()
    dialog.name.setText("VALORANT")
    assert not dialog.create.isEnabled()
    dialog.name.setText("Bad/Name")
    assert not dialog.create.isEnabled()
    dialog.deleteLater()

    def create(dialog):
        dialog.name.setText("New Game")
        dialog.code.setText("NEW")
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(NewGameDialog, "exec", create)
    editor.game_search.setText("VALORANT")
    editor.new_game()
    assert editor.game_search.text() == ""
    draft = editor.games.currentItem()
    assert draft.text() == "New Game" and not draft.isHidden()
    path = editor.source.path
    monkeypatch.setattr(QMessageBox, "exec", lambda self: QMessageBox.StandardButton.Cancel)
    window.panel("Home")
    assert window.current_panel == "Config"
    assert editor.games.currentItem() == draft
    monkeypatch.setattr(QMessageBox, "exec", lambda self: QMessageBox.StandardButton.Discard)
    window.panel("Home")
    assert window.current_panel == "Home"
    assert not path.exists()
    assert all(editor.games.item(index).text() != "New Game" for index in range(editor.games.count()))


def test_invalid_link_cells_marked_and_clear_live(editor_window):
    window = editor_window
    window.panel("Config")
    editor = window.config_editor
    select_game(editor, "VALORANT.yaml")
    editor.fields.setCurrentRow(next(
        index for index in range(editor.fields.count())
        if editor.fields.item(index).text() == "weapon"
    ))
    editor.tabs.setCurrentIndex(1)
    editor.links.add(["Missing source", "missing_field", "Missing target"])
    row = editor.links.table.rowCount() - 1
    assert all(editor.links.table.item(row, column).font().underline() for column in (0, 1))
    assert not editor.save_button.isEnabled()

    editor.links.table.item(row, 0).setText(editor.values.values()[0][0])
    editor.links.table.item(row, 1).setText("map")
    assert editor.links.table.item(row, 2).font().underline()
    editor.links.table.item(row, 2).setText("Ascent")
    assert all(not editor.links.table.item(row, column).font().underline() for column in range(3))
    assert editor.save_button.isEnabled()


def test_active_cell_validation_updates_while_typing(editor_window):
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QLineEdit

    window = editor_window
    window.panel("Config")
    editor = window.config_editor
    select_game(editor, "VALORANT.yaml")
    editor.fields.setCurrentRow(next(
        index for index in range(editor.fields.count())
        if editor.fields.item(index).text() == "weapon"
    ))
    editor.tabs.setCurrentIndex(1)
    table = editor.values.table
    table.setCurrentCell(0, 1)
    table.editItem(table.item(0, 1))
    QApplication.instance().processEvents()
    field = QApplication.focusWidget()
    assert isinstance(field, QLineEdit)
    QTest.keyClick(field, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    QTest.keyClicks(field, "Vandal")
    assert "Duplicate value alias: Vandal" in editor.validation_message.text()
    assert not editor.save_button.isEnabled()
    assert field.font().underline()
    editor.commit_table_edit()
    QApplication.instance().processEvents()
    editor.validate_draft()
    assert table.item(0, 1).font().underline()


def test_repair_yaml_validation_disables_save_until_valid(editor_window):
    window = editor_window
    target = window.root / "configs/games/VALORANT.yaml"
    target.write_text("name: [broken\n", encoding="utf-8")
    window.reload_configs()
    window.panel("Config")
    editor = window.config_editor
    editor.refresh_files(select="VALORANT.yaml")
    editor.recovery.setPlainText("name: [still broken\n")
    assert not editor.save_button.isEnabled()
    assert editor.validation_message.text()
    editor.recovery.setPlainText(
        "name: VALORANT\ncode: VAL\nfields: {kill: {}}\ndisplay_order: [kill, mainline]\n"
    )
    assert editor.save_button.isEnabled()
    assert not editor.validation_message.text()


def test_config_save_stays_on_selected_field_and_clears_confirmation(editor_window):
    window = editor_window
    window.panel("Config")
    editor = window.config_editor
    select_game(editor, "VALORANT.yaml")
    editor.tabs.setCurrentIndex(1)
    editor.fields.setCurrentItem(editor.fields.findItems("weapon", Qt.MatchFlag.MatchExactly)[0])

    def add_alias(alias):
        row = next(index for index, values in enumerate(editor.values.values()) if values[0] == "Vandal")
        item = editor.values.table.item(row, 1)
        item.setText(", ".join(filter(None, [item.text(), alias])))

    def save_alias(alias):
        add_alias(alias)
        assert editor.save_button.isEnabled()
        editor.save_button.click()
        assert window.current_panel == "Config"
        assert editor.tabs.currentIndex() == 1
        assert editor.field_key == "weapon"
        assert editor.save_button.text() == "Saved"
        assert not editor.save_button.icon().isNull()
        assert editor.save_button.property("role") == "completed"
        assert not editor.save_button.isEnabled()
        assert window.registry.game("VALORANT").values[alias] == ("weapon", "Vandal")

    save_alias("vandal_alias")
    add_alias("unsaved_alias")
    assert editor.save_button.text() == "Save"
    assert editor.save_button.icon().isNull()
    assert editor.save_button.isEnabled()
    window.undo()
    assert editor.save_button.text() == "Save"
    assert not editor.save_button.isEnabled()

    save_alias("second_alias")
    editor.tabs.setCurrentIndex(2)
    assert editor.save_button.text() == "Save"
    editor.tabs.setCurrentIndex(1)
    save_alias("third_alias")
    window.panel("Home")
    window.panel("Config")
    assert editor.save_button.text() == "Save"


def test_config_undo_crosses_save_without_writing_yaml(editor_window):
    window = editor_window
    window.panel("Config")
    editor = window.config_editor
    original = editor.example.text()
    filename = editor.source.path.name
    editor.example.setText("first change")
    assert window.undo_button.isEnabled()
    assert editor.save(), editor.status.text()
    saved = editor.source.path.read_bytes()
    assert not editor.dirty
    assert editor.revert_button.isEnabled()
    editor.example.setText("second change")
    window.undo()
    assert editor.example.text() == "first change"
    assert not editor.dirty
    window.undo()
    assert editor.example.text() == original
    assert editor.dirty
    assert editor.source.path.read_bytes() == saved
    window.undo(True)
    assert editor.example.text() == "first change"
    assert not editor.dirty
    select_game(editor, "Escape from Tarkov.yaml")
    assert not window.undo_button.isEnabled()
    select_game(editor, filename)
    assert window.undo_button.isEnabled()
    assert window.redo_button.isEnabled()
    assert editor.source.path.read_bytes() == saved


def test_config_revert_confirmation_restores_initial_draft(editor_window):
    from PySide6.QtTest import QTest

    window = editor_window
    window.panel("Config")
    editor = window.config_editor
    original = editor.example.text()
    assert not editor.revert_button.isEnabled()
    editor.example.setText("saved change")
    assert editor.save(), editor.status.text()
    saved = editor.source.path.read_bytes()
    QTest.mouseClick(editor.revert_button, Qt.MouseButton.LeftButton)
    assert editor.revert_armed
    assert editor.revert_button.text() == "Confirm revert"
    assert editor.revert_button.property("role") == "danger"
    QTest.mouseClick(editor.example, Qt.MouseButton.LeftButton)
    assert not editor.revert_armed
    QTest.mouseClick(editor.revert_button, Qt.MouseButton.LeftButton)
    QTest.keyClick(editor.revert_button, Qt.Key.Key_Escape)
    assert not editor.revert_armed
    QTest.mouseClick(editor.revert_button, Qt.MouseButton.LeftButton)
    QTest.mouseClick(editor.revert_button, Qt.MouseButton.LeftButton)
    assert editor.example.text() == original
    assert editor.dirty
    assert not editor.revert_button.isEnabled()
    assert editor.source.path.read_bytes() == saved
    window.undo()
    assert editor.example.text() == "saved change"
    assert not editor.dirty
    assert editor.source.path.read_bytes() == saved


def test_config_undo_retains_incomplete_table_entries(editor_window):
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QPushButton

    window = editor_window
    window.panel("Config")
    editor = window.config_editor
    select_game(editor, "Battlefield 6.yaml")
    editor.tabs.setCurrentIndex(1)
    add = next(button for button in editor.values.findChildren(QPushButton)
               if button.text() == "Add row")
    QTest.mouseClick(add, Qt.MouseButton.LeftButton)
    QTest.keyClicks(QApplication.focusWidget(), "mp5")
    window.undo()
    assert editor.values.values() == [["", ""]]
    window.undo()
    assert editor.values.values() == []
    window.undo(True)
    assert editor.values.values() == [["", ""]]
    window.undo(True)
    assert editor.values.values() == [["mp5", ""]]


def test_config_discard_keeps_saved_history_and_removes_unsaved_branch(editor_window, monkeypatch):
    window = editor_window
    window.panel("Config")
    editor = window.config_editor
    original = editor.example.text()
    editor.example.setText("saved example")
    assert editor.save(), editor.status.text()
    editor.example.setText("discarded example")
    monkeypatch.setattr(QMessageBox, "exec", lambda self: QMessageBox.StandardButton.Discard)
    window.panel("Home")
    window.panel("Config")
    assert editor.example.text() == "saved example"
    window.undo()
    assert editor.example.text() == original
    window.undo(True)
    assert editor.example.text() == "saved example"


def test_config_undo_restores_field_add_remove_and_selection_is_not_an_edit(editor_window, monkeypatch):
    window = editor_window
    window.panel("Config")
    editor = window.config_editor
    assert not window.undo_button.isEnabled()
    editor.fields.setCurrentRow(0)
    assert not window.undo_button.isEnabled()
    monkeypatch.setattr(AddFieldDialog, "exec", lambda dialog: (dialog.key.setText("note"), QDialog.DialogCode.Accepted)[1])
    editor.add_field()
    assert "note" in editor.draft["fields"]
    window.undo()
    assert "note" not in editor.draft["fields"]
    window.undo(True)
    assert "note" in editor.draft["fields"]
    editor.remove_field()
    assert "note" not in editor.draft["fields"]
    window.undo()
    assert "note" in editor.draft["fields"]


def test_config_repair_undo_crosses_save_without_overwriting_saved_file(editor_window):
    window = editor_window
    target = window.root / "configs/games/VALORANT.yaml"
    invalid = "name: VALORANT\ncode: VAL\nfields: [weapon]\ndisplay_order: []\n"
    target.write_text(invalid, encoding="utf-8")
    window.reload_configs()
    window.panel("Config")
    editor = window.config_editor
    editor.refresh_files(select="VALORANT.yaml")
    assert editor.tabs.currentIndex() == 3
    editor.recovery.setPlainText(
        "name: VALORANT\ncode: VAL\nfields: {kill: {}}\ndisplay_order: [kill, mainline]\n"
    )
    assert editor.save(), editor.status.text()
    saved = target.read_bytes()
    assert editor.tabs.currentIndex() == 0
    window.undo()
    assert editor.tabs.currentIndex() == 3
    assert editor.recovery.toPlainText() == invalid
    assert target.read_bytes() == saved
    window.undo(True)
    assert editor.tabs.currentIndex() == 0
    assert not editor.dirty
    assert target.read_bytes() == saved


def test_invalid_yaml_recovery(editor_window):
    window = editor_window
    target = window.root / "configs/games/VALORANT.yaml"
    target.write_text("name: [broken\n", encoding="utf-8")
    window.reload_configs()
    window.panel("Config")
    editor = window.config_editor
    editor.refresh_files(select="VALORANT.yaml")
    assert editor.tabs.currentWidget() is editor.recovery
    editor.recovery.setPlainText(
        "name: VALORANT\ncode: VAL\nfields: {kill: {}}\ndisplay_order: [kill, mainline]\n"
    )
    assert editor.save(), editor.status.text()
    assert editor.tabs.currentIndex() == 0
    assert window.registry.game("VALORANT") is not None


@pytest.mark.parametrize("choice", ["Save", "Discard", "Cancel"])
def test_navigation_prompts_for_active_table_edit(editor_window, monkeypatch, choice):
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QLineEdit

    window = editor_window
    window.panel("Config")
    editor = window.config_editor
    select_game(editor, "Escape from Tarkov.yaml")
    editor.tabs.setCurrentIndex(1)
    for index in range(editor.fields.count()):
        if editor.fields.item(index).text() == "weapon":
            editor.fields.setCurrentRow(index)
            break
    table = editor.prefixes.table
    table.setFocus()
    table.editItem(table.item(0, 0))
    application = QApplication.instance()
    application.processEvents()
    assert isinstance(application.focusWidget(), QLineEdit)
    QTest.keyClick(application.focusWidget(), Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    QTest.keyClicks(application.focusWidget(), "gun")
    prompts = []
    def respond(dialog):
        prompts.append(dialog.standardButtons())
        return getattr(QMessageBox.StandardButton, choice)
    monkeypatch.setattr(QMessageBox, "exec", respond)
    QTest.mouseClick(window.nav["Home"], Qt.MouseButton.LeftButton)
    assert prompts == [
        QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard
        | QMessageBox.StandardButton.Cancel
    ]
    assert window.current_panel == ("Config" if choice == "Cancel" else "Home")
    if choice != "Cancel":
        window.panel("Config")
    game = window.registry.game("Escape from Tarkov")
    assert game.fields["weapon"]["prefixes"] == (["gun"] if choice == "Save" else ["wpn"])
    if choice == "Cancel":
        assert editor.prefixes.values() == [["gun"]]


def test_dirty_config_navigation_cancel_and_discard(editor_window, monkeypatch):
    window = editor_window
    window.panel("Config")
    editor = window.config_editor
    original = editor.example.text()
    editor.example.setText("unsaved example")
    monkeypatch.setattr(QMessageBox, "exec", lambda self: QMessageBox.StandardButton.Cancel)
    window.panel("Home")
    assert window.current_panel == "Config"
    monkeypatch.setattr(QMessageBox, "exec", lambda self: QMessageBox.StandardButton.Discard)
    window.panel("Home")
    assert window.current_panel == "Home"
    window.panel("Config")
    assert editor.example.text() == original
    editor.example.setText("saved on navigation")
    monkeypatch.setattr(QMessageBox, "exec", lambda self: QMessageBox.StandardButton.Save)
    window.panel("Home")
    assert window.current_panel == "Home"
    assert (
        window.registry.game(editor.source.document["name"]).command_example
        == "saved on navigation"
    )


def test_used_field_removal_preserves_clip_metadata(editor_window, monkeypatch, tmp_path):
    window = editor_window
    folder = tmp_path / "captures"
    folder.mkdir()
    clip_path = folder / "clip.mp4"
    clip_path.write_bytes(b"video")
    folder_id = window.catalogue.add_folder(folder)
    window.catalogue.ingest(folder_id, [{"path": str(clip_path), "game": "VALORANT"}])
    clip_id = window.catalogue.clips()[0]["clip_id"]
    window.catalogue.patch(clip_id, {"metadata": {"agent": "Jett"}})
    window.panel("Config")
    editor = window.config_editor
    select_game(editor, "VALORANT.yaml")
    for index in range(editor.fields.count()):
        if editor.fields.item(index).text() == "agent":
            editor.fields.setCurrentRow(index)
            break
    editor.remove_field()
    prompts = []
    monkeypatch.setattr(
        QMessageBox,
        "warning",
        lambda *args: (prompts.append(args[2]), QMessageBox.StandardButton.Save)[1],
    )
    assert editor.save(), editor.status.text()
    assert "agent: 1 clips" in prompts[0]
    assert window.catalogue.clip(clip_id)["metadata"]["agent"] == "Jett"
    assert "agent" not in window.registry.game("VALORANT").fields


def test_removed_enum_value_removes_aliases_and_requires_link_cleanup(editor_window):
    window = editor_window
    window.panel("Config")
    editor = window.config_editor
    select_game(editor, "VALORANT.yaml")
    for index in range(editor.fields.count()):
        if editor.fields.item(index).text() == "weapon":
            editor.fields.setCurrentRow(index)
            break
    for index, values in enumerate(editor.values.values()):
        if values[0] == "Headhunter":
            editor.values.table.setCurrentCell(index, 0)
            editor.values.remove()
            break
    assert not editor.save_button.isEnabled()
    assert "Headhunter" in editor.validation_message.text()
    assert not any("hh" in aliases.split(", ") for _, aliases in editor.values.values())
    for index, values in enumerate(editor.links.values()):
        if values[0] == "Headhunter":
            editor.links.table.setCurrentCell(index, 0)
            editor.links.remove()
            break
    assert editor.save(), editor.status.text()
    game = window.registry.game("VALORANT")
    assert "Headhunter" not in game.fields["weapon"]["values"]
    assert "hh" not in game.fields["weapon"].get("aliases", {})
    assert "headhunter" not in game.links["weapon"]
