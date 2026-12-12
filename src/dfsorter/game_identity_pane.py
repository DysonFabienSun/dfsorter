import sqlite3

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QSizePolicy,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .game_identity import identity_error, normalize_label
from .theme import role
from .widgets import button

GAME_SOURCES = {"config": "Fields", "nvidia": "NVIDIA", "folder": "Folder"}


def add_identity_rows(form, name, code, aliases, *, example=None, source=None, clip_count=None):
    rows = (
        ("Canonical name", name, False),
        ("Display code", code, False),
        ("Command example", example, False),
        ("Game aliases", aliases, False),
        ("Source", source, True),
        ("Clips", clip_count, True),
    )
    labels = []
    for text, field, muted in rows:
        label = QLabel(text, form.parentWidget())
        if muted:
            role(label, "muted")
        label.ensurePolished()
        labels.append((label, field))

    # Include the labels specific to either pane when sizing the shared column.
    width = max(label.fontMetrics().horizontalAdvance(label.text()) for label, _ in labels)
    for label, field in labels:
        if field is None:
            label.hide()
            label.deleteLater()
        else:
            label.setMinimumWidth(width)
            label.setBuddy(field)
            form.addRow(label, field)


class GameIdentityPane(QWidget):
    def __init__(self, window, changed=None, add_fields=None, *, read_only=False):
        super().__init__()
        self.window = window
        self.changed = changed
        self.add_fields = add_fields
        self.read_only = read_only
        self.identity = None
        self.loading = False

        body = QVBoxLayout(self)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(8)
        description = QLabel(
            "Game fields are edited in Full mode." if read_only
            else "Game identity stored in the catalogue."
        )
        description.setWordWrap(read_only)
        role(description, "secondary")
        body.addWidget(description)
        self.tabs = QTabWidget()
        body.addWidget(self.tabs, 1)

        identity = QWidget()
        identity_layout = QVBoxLayout(identity)
        form = QFormLayout()
        form.setVerticalSpacing(8)
        identity_layout.addLayout(form)
        identity_layout.addStretch(1)
        self.tabs.addTab(identity, "Identity")
        self.name = QLineEdit()
        self.name.setReadOnly(read_only or window.lite)
        self.code = QLineEdit()
        self.code.setReadOnly(read_only)
        self.aliases = QListWidget()
        self.aliases.setProperty("contentSurface", "secondary")
        self.source = None if read_only else QLabel()
        self.clip_count = None if read_only else QLabel()
        for value in (self.source, self.clip_count):
            if value is not None:
                role(value, "muted")
                value.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        add_identity_rows(
            form, self.name, self.code, self.aliases, source=self.source, clip_count=self.clip_count,
        )
        if read_only:
            return
        self.error = QLabel()
        self.error.setWordWrap(True)
        self.error.setTextFormat(Qt.TextFormat.PlainText)
        role(self.error, "error")
        form.addRow(self.error)
        actions = QHBoxLayout()
        actions.addStretch()
        self.merge_button = button("Merge into…", self.merge)
        actions.addWidget(self.merge_button)
        form.addRow(actions)

        if add_fields is not None:
            fields = QWidget()
            layout = QVBoxLayout(fields)
            description = QLabel("Fields add structured metadata such as maps, agents and weapons.")
            description.setWordWrap(True)
            role(description, "muted")
            layout.addWidget(description)
            self.fields_button = button("Add fields…", self.add_game_fields)
            layout.addWidget(self.fields_button, alignment=Qt.AlignmentFlag.AlignLeft)
            layout.addStretch()
            self.tabs.addTab(fields, "Fields")

        for control in (self.name, self.code):
            control.textChanged.connect(self.validate)
            control.editingFinished.connect(self.save)

    def load_identity(self, identity, *, preserve_inputs=False):
        keep = (
            preserve_inputs and self.identity
            and all(self.identity[key] == identity[key] for key in ("game_id", "name", "code"))
        )
        self.loading = True
        if self.identity is None or self.identity["game_id"] != identity["game_id"]:
            self.tabs.setCurrentIndex(0)
        self.identity = identity
        if not keep:
            self.name.setText(identity["name"])
            self.code.setText(identity["code"])
        if not self.read_only:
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
        if self.read_only or self.loading or self.identity is None:
            return False
        name, code = self.editable_identity()
        registry = self.window.registry
        error = identity_error(name, code, registry, own_id=self.identity["game_id"])
        self.show_error(error)
        if self.add_fields is not None:
            self.fields_button.setEnabled(not error)
        self.merge_button.setEnabled(not error and len(registry.games) > 1)
        return not error

    def editable_identity(self):
        name = self.identity["name"] if self.name.isReadOnly() else normalize_label(self.name.text())
        return name, self.code.text()

    def save(self):
        if not self.validate():
            return False
        name, code = self.editable_identity()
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
