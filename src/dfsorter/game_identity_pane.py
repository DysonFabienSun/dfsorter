import re
import sqlite3

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFormLayout, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QMessageBox,
    QSizePolicy, QVBoxLayout, QWidget,
)

from .game_identity import GAME_CODE_PATTERN, normalize_label
from .theme import role
from .widgets import button

GAME_SOURCES = {"config": "Fields", "nvidia": "NVIDIA", "folder": "Folder"}


class GameIdentityPane(QWidget):
    def __init__(self, window, changed, add_fields):
        super().__init__()
        self.window = window
        self.changed = changed
        self.add_fields = add_fields
        self.identity = None
        self.loading = False

        body = QVBoxLayout(self)
        body.setContentsMargins(0, 8, 0, 0)
        body.setSpacing(8)
        form = QFormLayout()
        form.setContentsMargins(8, 0, 8, 0)
        form.setVerticalSpacing(8)
        self.name = QLineEdit()
        self.code = QLineEdit()
        self.source = QLabel()
        self.clip_count = QLabel()
        for value in (self.source, self.clip_count):
            value.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.aliases = QListWidget()
        self.aliases.setProperty("contentSurface", "secondary")
        form.addRow("Name", self.name)
        form.addRow("Code", self.code)
        form.addRow("Source", self.source)
        form.addRow("Clips", self.clip_count)
        form.addRow("Aliases", self.aliases)
        body.addLayout(form)
        self.error = QLabel()
        self.error.setWordWrap(True)
        self.error.setTextFormat(Qt.TextFormat.PlainText)
        role(self.error, "error")
        body.addWidget(self.error)
        actions = QHBoxLayout()
        actions.addStretch()
        self.merge_button = button("Merge into…", self.merge)
        self.fields_button = button("Add fields…", self.add_game_fields)
        actions.addWidget(self.merge_button)
        actions.addWidget(self.fields_button)
        body.addLayout(actions)
        body.addStretch(1)
        for control in (self.name, self.code):
            control.textChanged.connect(self.validate)
            control.editingFinished.connect(self.save)

    def load_identity(self, identity, *, preserve_inputs=False):
        keep = (
            preserve_inputs and self.identity
            and all(self.identity[key] == identity[key] for key in ("game_id", "name", "code"))
        )
        self.loading = True
        self.identity = identity
        if not keep:
            self.name.setText(identity["name"])
            self.code.setText(identity["code"])
        self.source.setText(GAME_SOURCES[identity["source"]])
        self.clip_count.setText(str(self.count_clips()))
        self.aliases.clear()
        self.aliases.addItems(identity["aliases"])
        self.aliases.setEnabled(bool(identity["aliases"]))
        lines = max(1, min(4, self.aliases.count()))
        row_height = max(self.aliases.sizeHintForRow(0), self.aliases.fontMetrics().height())
        self.aliases.setFixedHeight(lines * row_height + 2 * self.aliases.frameWidth() + 4)
        self.loading = False
        self.validate()

    def count_clips(self):
        return self.window.catalogue.rows(
            "SELECT COUNT(*) AS amount FROM clips WHERE game=?", (self.identity["name"],),
        )[0]["amount"]

    def show_error(self, message):
        self.error.setText(message)
        self.error.setVisible(bool(message))

    def validate(self):
        if self.loading or self.identity is None:
            return False
        name, code = normalize_label(self.name.text()), self.code.text()
        registry = self.window.registry
        own_id = self.identity["game_id"]
        match = registry.game(name)
        error = ""
        if not name:
            error = "Enter a game name."
        elif match and match.game_id != own_id:
            error = "This game name is already used."
        elif not re.fullmatch(GAME_CODE_PATTERN, code):
            error = "Enter a code with 2–6 uppercase letters or digits."
        elif any(game.code == code and game.game_id != own_id for game in registry.games.values()):
            error = "This game code is already used."
        self.show_error(error)
        self.fields_button.setEnabled(not error)
        self.merge_button.setEnabled(not error and len(registry.games) > 1)
        return not error

    def save(self):
        if not self.validate():
            return False
        name, code = normalize_label(self.name.text()), self.code.text()
        if (name, code) == (self.identity["name"], self.identity["code"]):
            return True
        try:
            self.window.catalogue.rename_game(self.identity["name"], name, code)
            self.changed(name)
        except (sqlite3.Error, ValueError) as error:
            self.show_error(str(error))
            return False
        return True

    def add_game_fields(self):
        if self.save():
            self.add_fields(self.identity)

    def merge(self):
        if not self.save():
            return
        source = self.identity["name"]
        others = sorted(
            (name for name in self.window.registry.games if name != source), key=str.casefold,
        )
        target, accepted = QInputDialog.getItem(
            self, "Merge game", "Destination game", others, editable=False,
        )
        if not accepted:
            return
        confirmation = QMessageBox(self)
        confirmation.setWindowTitle("Merge game")
        confirmation.setTextFormat(Qt.TextFormat.PlainText)
        confirmation.setText(f"Merge {source} into {target}?")
        count = self.count_clips()
        confirmation.setInformativeText(
            f"{count} {'clip' if count == 1 else 'clips'} will move to {target}. "
            f"{source}'s names become aliases of {target}."
        )
        confirmation.setStandardButtons(QMessageBox.StandardButton.Cancel | QMessageBox.StandardButton.Yes)
        confirmation.button(QMessageBox.StandardButton.Yes).setText("Merge")
        confirmation.setDefaultButton(QMessageBox.StandardButton.Cancel)
        if confirmation.exec() != QMessageBox.StandardButton.Yes:
            return
        game = self.window.registry.games[target]
        try:
            self.window.catalogue.merge_game(
                source, target, config_id=game.game_id if game.source == "config" else None,
            )
            self.changed(target)
        except (sqlite3.Error, ValueError) as error:
            self.show_error(str(error))
