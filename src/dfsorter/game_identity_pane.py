import sqlite3

from PySide6.QtCore import QT_TRANSLATE_NOOP, QCoreApplication, Qt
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
from .recorder_sources import SOURCES
from .theme import role
from .widgets import button

translate = QCoreApplication.translate

GAME_SOURCES = {
    "config": QT_TRANSLATE_NOOP("game_identity_pane", "Config file"),
    **{recorder.kind: recorder.display_name for recorder in SOURCES},
    "folder": QT_TRANSLATE_NOOP("game_identity_pane", "Folder"),
}

def game_source_label(source, *, lite):
    if lite and source == "config":
        return translate("game_identity_pane", "Built in")
    return translate("game_identity_pane", GAME_SOURCES.get(source, ""))


def add_identity_rows(form, name, code, aliases, *, example=None, source=None, clip_count=None, lite=False):
    rows = (
        (translate("game_identity_pane", "Canonical name"), name, False),
        (translate("game_identity_pane", "Display code"), code, False),
        (translate("game_identity_pane", "Command example"), example, False),
        (translate("game_identity_pane", "Game aliases"), aliases, False),
        (translate("game_identity_pane", "Source"), source, True),
        (translate("game_identity_pane", "Clips"), clip_count, True),
    )
    labels = []
    for text, field, muted in rows:
        label = QLabel(text, form.parentWidget())
        if muted or lite:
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
            if lite:
                field.setAccessibleName(label.text())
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
        self.lite = window.lite
        description = QLabel(
            translate("game_identity_pane", "Built-in games include title fields, which are edited in Full mode.")
            if read_only
            else translate("game_identity_pane", "Game identity stored in the catalog.")
        )
        description.setWordWrap(read_only)
        role(description, "secondary")
        if self.lite:
            body.setContentsMargins(14, 12, 14, 12)
            self.game_heading = QLabel()
            self.game_heading.setTextFormat(Qt.TextFormat.PlainText)
            self.game_heading.setWordWrap(True)
            role(self.game_heading, "liteGameHeading")
            body.addWidget(self.game_heading)
            identity_layout = body
        else:
            body.addWidget(description)
            self.tabs = QTabWidget()
            body.addWidget(self.tabs, 1)
            identity = QWidget()
            identity_layout = QVBoxLayout(identity)
            self.tabs.addTab(identity, translate("game_identity_pane", "Identity"))
        if self.lite:
            body.addWidget(description)
        else:
            # The Games status line, shared with the game fields editor.
            self.status = QLabel()
            self.status.setWordWrap(True)
            self.status.hide()
            body.addWidget(self.status)

        self.form = form = QFormLayout()
        form.setVerticalSpacing(8)
        identity_layout.addLayout(form)
        identity_layout.addStretch(1)
        self.name = self.quiet_value() if self.lite else QLineEdit()
        self.code = self.quiet_value() if self.lite and read_only else QLineEdit()
        self.aliases = self.quiet_value() if self.lite else QListWidget()
        self.source = None if read_only and not self.lite else QLabel()
        self.clip_count = None if read_only else QLabel()
        if not self.lite:
            self.aliases.setProperty("contentSurface", "secondary")
            for value in (self.source, self.clip_count):
                if value is not None:
                    role(value, "muted")
                    value.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        else:
            self.source.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            if self.clip_count is not None:
                self.clip_count.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        add_identity_rows(
            form, self.name, self.code, self.aliases, source=self.source, clip_count=self.clip_count,
            lite=self.lite,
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
        self.merge_button = button(translate("game_identity_pane", "Merge into…"), self.merge)
        actions.addWidget(self.merge_button)
        form.addRow(actions)

        if add_fields is not None:
            fields = QWidget()
            layout = QVBoxLayout(fields)
            description = QLabel(
                translate(
                    "game_identity_pane",
                    "Fields add structured metadata such as maps, agents and weapons.",
                )
            )
            description.setWordWrap(True)
            role(description, "muted")
            layout.addWidget(description)
            self.fields_button = button(
                translate("game_identity_pane", "Add fields…"), self.add_game_fields
            )
            layout.addWidget(self.fields_button, alignment=Qt.AlignmentFlag.AlignLeft)
            layout.addStretch()
            self.tabs.addTab(fields, translate("game_identity_pane", "Fields"))

        for control in ((self.code,) if self.lite else (self.name, self.code)):
            control.textChanged.connect(self.validate)
            control.editingFinished.connect(self.save)

    @staticmethod
    def quiet_value():
        label = QLabel()
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse | Qt.TextInteractionFlag.TextSelectableByKeyboard
        )
        label.setWordWrap(True)
        return label

    def load_identity(self, identity, *, preserve_inputs=False):
        keep = (
            preserve_inputs and self.identity
            and all(self.identity[key] == identity[key] for key in ("game_id", "name", "code"))
        )
        self.loading = True
        if self.lite:
            self.game_heading.setText(identity["name"])
            self.game_heading.setVisible(bool(identity["name"]))
        elif self.identity is None or self.identity["game_id"] != identity["game_id"]:
            self.tabs.setCurrentIndex(0)
        self.identity = identity
        if not keep:
            self.name.setText(identity["name"])
            self.code.setText(identity["code"])
        if self.source is not None:
            source = identity.get("source", "config" if identity["game_id"] else None)
            self.source.setText(game_source_label(source, lite=self.lite))
        if self.clip_count is not None:
            self.clip_count.setText(str(self.count_clips()))
        if self.lite:
            self.aliases.setText("\n".join(identity["aliases"]) or "\N{EM DASH}")
        else:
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
        name = self.identity["name"] if self.lite else normalize_label(self.name.text())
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
            self,
            translate("game_identity_pane", "Merge game"),
            translate("game_identity_pane", "Destination game"),
            others,
            editable=False,
        )
        if not accepted:
            return
        confirmation = QMessageBox(self)
        confirmation.setWindowTitle(translate("game_identity_pane", "Merge game"))
        confirmation.setTextFormat(Qt.TextFormat.PlainText)
        confirmation.setText(
            translate("game_identity_pane", "Merge {source} into {target}?").format(
                source=source, target=target
            )
        )
        count = self.count_clips()
        confirmation.setInformativeText(
            (
                translate(
                    "game_identity_pane",
                    "{count} clip will move to {target}. {source}'s names become aliases of {target}.",
                )
                if count == 1
                else translate(
                    "game_identity_pane",
                    "{count} clips will move to {target}. {source}'s names become aliases of {target}.",
                )
            ).format(count=count, target=target, source=source)
        )
        confirmation.setStandardButtons(
            QMessageBox.StandardButton.Cancel | QMessageBox.StandardButton.Yes
        )
        confirmation.button(QMessageBox.StandardButton.Yes).setText(
            translate("game_identity_pane", "Merge")
        )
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
