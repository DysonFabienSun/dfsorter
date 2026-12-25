from pathlib import Path

import pytest
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from dfsorter.agent_edit import NO_REQUEST, AgentEditDialog, build_agent_prompt


def prompt(tmp_path, request="shorter aliases", **selected):
    root = tmp_path / "DF Sorter 中文"
    return root, build_agent_prompt(root, "2.0.5", root / "guide/SKILL.md", request, **selected)


def test_prompt_lists_absolute_paths_and_rules(tmp_path):
    root, text = prompt(tmp_path, name="VALORANT", path=tmp_path / "VALORANT.yaml")
    root = root.resolve()
    lines = dict(line.split(": ", 1) for line in text.splitlines() if ": " in line)
    for label, expected in (
        ("DFSorter folder", root),
        ("Guide (read first)", root / "guide/SKILL.md"),
        ("Editable game files", root / "configs/games"),
        ("Validation report", root / "configs/validation-report.txt"),
        ("Backups", root / "configs/agent-backups"),
    ):
        assert Path(lines[label]).is_absolute()
        assert lines[label] == str(expected)
    assert lines["DFSorter version"] == "2.0.5"
    assert lines["Selected game"] == f"VALORANT ({(tmp_path / 'VALORANT.yaml').resolve()})"
    assert text.startswith("Update DFSorter game configurations.\n\n")
    assert "- Edit only YAML files in the editable folder." in text
    assert text.endswith("\n\nRequested change:\nshorter aliases")


@pytest.mark.parametrize(
    ("selected", "line"),
    [
        ({"name": "Delta Force", "code": "DF"}, "Selected game: Delta Force (code DF), no YAML file yet"),
        ({"name": "Draft Game"}, "Selected game: Draft Game, not saved yet"),
    ],
)
def test_prompt_describes_games_without_a_file(tmp_path, selected, line):
    assert line in prompt(tmp_path, **selected)[1].splitlines()


def test_prompt_omits_the_game_and_defaults_an_empty_request(tmp_path):
    _, text = prompt(tmp_path, "  \n ")
    assert "Selected game" not in text
    assert text.endswith(f"Requested change:\n{NO_REQUEST}")


@pytest.fixture
def panel(tmp_path):
    application = QApplication.instance() or QApplication([])
    guide = tmp_path / "SKILL.md"
    guide.write_text("guide", encoding="utf-8")
    dialogs = []

    def create(**options):
        options.setdefault("guide", guide)
        dialog = AgentEditDialog(None, build_prompt=lambda request: f"prompt:{request}", **options)
        dialog.show()
        application.processEvents()
        dialogs.append(dialog)
        return dialog

    yield create
    for dialog in dialogs:
        dialog.close()
        dialog.deleteLater()


def test_panel_copies_and_resets_the_button_when_the_request_changes(panel):
    kept, copies = [], []
    dialog = panel(request="earlier request")
    dialog.request_changed.connect(kept.append)
    dialog.prompt_copied.connect(lambda: copies.append(None))
    assert dialog.windowModality() == Qt.WindowModality.WindowModal
    assert dialog.request.toPlainText() == "earlier request"
    dialog.copy_button.click()
    assert QApplication.clipboard().text() == "prompt:earlier request"
    assert dialog.isVisible()
    assert dialog.copy_button.text() == "Copied"
    assert len(copies) == 1
    dialog.request.setPlainText("new request")
    assert dialog.copy_button.text() == "Copy prompt"
    assert kept == ["new request"]


@pytest.mark.parametrize("dirty", [False, True])
def test_panel_warns_about_an_unsaved_draft_and_closes_on_escape(panel, dirty):
    dialog = panel(dirty=dirty)
    assert dialog.warning.isVisible() == dirty
    stack = [dialog.layout().itemAt(index) for index in range(dialog.layout().count())]
    boxes = [item.geometry() for item in stack if not item.isEmpty() and not item.spacerItem()]
    assert all(above.bottom() < below.top() for above, below in zip(boxes, boxes[1:]))
    QTest.keyClick(dialog.request, Qt.Key.Key_Escape)
    assert not dialog.isVisible()


def test_panel_guide_link_follows_the_guide_file(panel, monkeypatch, tmp_path):
    opened = []
    monkeypatch.setattr(QDesktopServices, "openUrl", opened.append)
    dialog = panel()
    dialog.guide_button.click()
    assert opened == [QUrl.fromLocalFile(str(dialog.guide))]
    missing = panel(guide=tmp_path / "missing.md")
    assert not missing.guide_button.isEnabled()
    assert missing.guide_button.toolTip() == "Agent guide not found"
