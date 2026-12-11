from copy import copy
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import QSignalBlocker, Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .folder_mapping import effective_game, folder_decision, game_folder_rows, rule_key
from .game_identity import generate_code, identity_error, normalize_label, slug
from .theme import font, role
from .widgets import button


class NewFolderGameDialog(QDialog):
    def __init__(self, folder_name, registry, pending, parent):
        super().__init__(parent)
        self.registry = registry
        self.pending = pending
        self.setWindowTitle("New game")
        self.setMinimumWidth(440)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(8)
        form = QFormLayout()
        self.name = QLineEdit(normalize_label(folder_name))
        taken = {game.code for game in registry.games.values()} | {
            game["code"] for game in pending
        }
        try:
            code = generate_code(self.name.text(), taken)
        except ValueError:
            code = ""
        self.code = QLineEdit(code)
        form.addRow("&Name", self.name)
        form.addRow("&Code", self.code)
        layout.addLayout(form)
        self.error = QLabel()
        self.error.setWordWrap(True)
        role(self.error, "error")
        layout.addWidget(self.error)
        actions = QHBoxLayout()
        actions.addStretch()
        actions.addWidget(button("Cancel", self.reject))
        self.create = button("Create", self.accept)
        self.create.setDefault(True)
        role(self.create, "primary")
        actions.addWidget(self.create)
        layout.addLayout(actions)
        self.name.textChanged.connect(self.validate)
        self.code.textChanged.connect(self.validate)
        self.validate()

    def validate(self):
        error = identity_error(
            normalize_label(self.name.text()), self.code.text(), self.registry, pending=self.pending,
        )
        self.error.setText(error)
        self.error.setVisible(bool(error))
        self.create.setEnabled(not error)

    def candidate(self):
        name = normalize_label(self.name.text())
        game_id = slug(name)
        used = {game.game_id for game in self.registry.games.values()} | {
            game["game_id"] for game in self.pending
        }
        if game_id in used:
            game_id = uuid4().hex
        return {"game_id": game_id, "name": name, "code": self.code.text()}


class FolderMappingTable(QWidget):
    changed = Signal()

    def __init__(self, root, found, registry, rules, profiles=None):
        super().__init__()
        self.root = Path(root)
        self.found = found
        self.registry = registry
        self.profiles = profiles
        self.rules = dict(rules)
        self.new_games = []
        self.rows = game_folder_rows(found, self.root, registry, rules, profiles)
        self.previous_games = {id(item): row.game for row in self.rows for item in row.items}
        self.combos = []

        layout = QGridLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setHorizontalSpacing(8)
        layout.setVerticalSpacing(4)
        layout.setColumnStretch(0, 1)
        layout.setColumnStretch(2, 1)
        for column, title in enumerate(("Game folder", "Clips", "Game")):
            heading = QLabel(title)
            heading.setFont(font("base", "semibold"))
            layout.addWidget(heading, 0, column)

        for index, row in enumerate(self.rows, 1):
            name = row.relative_path if row.relative_path != "." else self.root.name or str(self.root)
            path = QLabel(name)
            path.setTextFormat(Qt.TextFormat.PlainText)
            path.setToolTip(name)
            path.setWordWrap(True)
            path.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            if row.relative_path == ".":
                label = QWidget()
                group = QVBoxLayout(label)
                group.setContentsMargins(0, 0, 0, 0)
                group.setSpacing(0)
                group.addWidget(path)
                hint = QLabel("(this folder)")
                role(hint, "muted")
                group.addWidget(hint)
            else:
                label = path
            count = QLabel(str(len(row.items)))
            count.setFont(font("md", "semibold"))
            combo = QComboBox()
            combo.setAccessibleName(f"Game for {name}")
            combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(14)
            layout.addWidget(label, index, 0)
            layout.addWidget(count, index, 1, Qt.AlignmentFlag.AlignRight)
            layout.addWidget(combo, index, 2)
            self.combos.append(combo)
            combo.activated.connect(lambda item, row=row, combo=combo: self.choose(row, combo, item))
        self.update_choices()

    def draft_registry(self):
        draft = copy(self.registry)
        draft.aliases = {
            **self.registry.aliases, **{game["name"].casefold(): game["name"] for game in self.new_games},
        }
        return draft

    def update_choices(self):
        draft = self.draft_registry()
        pending = {game["name"] for game in self.new_games}
        names = sorted(self.registry.games.keys() | pending, key=str.casefold)
        for row, combo in zip(self.rows, self.combos):
            key = rule_key(row.relative_path)
            fallback = {path: game for path, game in self.rules.items() if path != key}
            detected = effective_game(row.folder / "_", self.root, draft, fallback, self.profiles)
            with QSignalBlocker(combo):
                combo.clear()
                combo.addItem(f"Detected: {detected or 'no game'}", ("detect", None))
                combo.insertSeparator(combo.count())
                for name in names:
                    combo.addItem(f"{name} (new)" if name in pending else name, ("game", name))
                if key in self.rules and self.rules[key] is not None and self.rules[key] not in names:
                    name = self.rules[key]
                    combo.addItem(f"{name} (configuration unavailable)", ("game", name))
                combo.addItem("New game…", ("new", None))
                combo.addItem("No game", ("game", None))
                if key in self.rules:
                    selected = next(
                        index for index in range(combo.count())
                        if combo.itemData(index) == ("game", self.rules[key])
                    )
                    combo.setCurrentIndex(selected)
            combo.setToolTip(combo.currentText())

    def choose(self, row, combo, index):
        choice, game = combo.itemData(index)
        if choice == "new":
            dialog = NewFolderGameDialog(row.folder.name, self.registry, self.new_games, self)
            accepted = dialog.exec() == QDialog.DialogCode.Accepted
            if accepted:
                candidate = dialog.candidate()
                self.new_games.append(candidate)
                game = candidate["name"]
            dialog.deleteLater()
            if not accepted:
                self.update_choices()
                return
        key = rule_key(row.relative_path)
        if choice == "detect":
            self.rules.pop(key, None)
        else:
            self.rules[key] = game
        self.update_choices()
        self.changed.emit()

    def resolved_items(self, *, editing=False):
        draft = self.draft_registry()
        projected = []
        reassignments = []
        for item in self.found:
            game = item["game"]
            label = None
            if id(item) in self.previous_games:
                path = item.get("path") or item["source_path"]
                _, game, label = folder_decision(
                    Path(path).parent, self.root, draft, self.rules, self.profiles,
                )
                if editing:
                    old = self.previous_games[id(item)]
                    previous = item["game"]
                    if old != game and previous in (old, None) and previous != game:
                        reassignments.append((item["clip_id"], old, game))
                    else:
                        game = previous
            assignment = {**item, "game": game}
            assignment.pop("learned_label", None)
            assignment.pop("profile_name", None)
            if label is not None:
                assignment.update(learned_label=label, profile_name=game)
            projected.append(assignment)
        return projected, reassignments
