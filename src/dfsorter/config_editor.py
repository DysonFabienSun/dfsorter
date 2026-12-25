"""Structured editor for game YAML definitions."""

import re
import subprocess
from copy import deepcopy
from types import SimpleNamespace

from PySide6.QtCore import (
    QT_TRANSLATE_NOOP,
    QCoreApplication,
    QEvent,
    QItemSelectionModel,
    QRect,
    QSize,
    Qt,
    QTimer,
    QUrl,
)
from PySide6.QtGui import QBrush, QColor, QDesktopServices, QDrag, QFontMetrics, QIcon, QPalette
from PySide6.QtWidgets import (
    QAbstractItemDelegate,
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QStyle,
    QStyledItemDelegate,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .agent_edit import AgentEditButton, AgentEditDialog, build_agent_prompt
from .app_paths import agent_guide_path
from .config import GAME_CODE_MAX_LENGTH, GAME_CODE_PATTERN, GLOBAL_FIELDS, title
from .config_store import GameFile, new_game_path, validate_candidate, yaml_parser
from .field_presentation import FieldPresentation
from .game_identity import normalize_label
from .game_identity_pane import GameIdentityPane, add_identity_rows, game_source_label
from .history import EditHistory
from .output import safe_stem
from .release_update import installed_release
from .theme import COLORS, SIZES, font, role, symbol_text, title_styles, widget_colors
from .widgets import PanelHeader, add_search_icon, set_icon, success_check_icon, tool

translate = QCoreApplication.translate

GAME_SUMMARY_ROLE = Qt.ItemDataRole.UserRole + 1
GAME_SIZE_ROLE = Qt.ItemDataRole.UserRole + 2
GAME_ADDITIONS_ROLE = Qt.ItemDataRole.UserRole + 3
GAME_SOURCE_ROLE = Qt.ItemDataRole.UserRole + 4
GAME_IDENTITY_ROLE = Qt.ItemDataRole.UserRole + 5
YAML_IDENTITY_ROLE = Qt.ItemDataRole.UserRole + 6
MATCHING_HELP_TITLE = QT_TRANSLATE_NOOP("config_editor", "How matching works")
EXTERNAL_CHANGE_NOTICE = QT_TRANSLATE_NOOP(
    "config_editor",
    "Game configuration files changed on disk. Reload applies them; "
    "unsaved edits must be saved or discarded first.",
)
MATCHING_HELP = QT_TRANSLATE_NOOP(
    "config_editor",
    "Matching ignores case: JETT, jett and Jett all match the value Jett.\n"
    "Values are saved and shown with the spelling in this list.\n"
    "Working titles and generated filenames are lowercased only when Settings → "
    "Lowercase working titles and generated filenames is on.\n"
    "The field name works as a prefix (weapon:vandal); prefix aliases add shorter forms.\n"
    "Aliases are other spellings of a value; they cannot repeat a value, another alias, "
    "a field name or a prefix.",
)


def yaml_size_text(size):
    return f"{size / 1024:.1f} KB" if size >= 1024 else f"{size} B"


def initial_game_draft(name, code):
    return {
        "name": name, "code": code, "aliases": [], "fields": {},
        "display_order": ["mainline"], "suggested_fields": [], "command_example": "",
    }


def split_aliases(text):
    return [alias for part in text.split(",") if (alias := part.strip())]


def value_rows(definition):
    by_value = {}
    for alias, value in definition.get("aliases", {}).items():
        by_value.setdefault(value, []).extend(split_aliases(alias))
    return [[value, ", ".join(by_value.get(value, []))] for value in definition.get("values", [])]


def parse_value_rows(rows):
    values = []
    aliases = {}
    errors = {}
    seen_values = set()
    for row, (value, _) in enumerate(rows):
        if value:
            folded = value.casefold()
            if folded in seen_values:
                errors[row, 0] = translate(
                    "config_editor", "Duplicate named value: {value}"
                ).format(value=value)
            seen_values.add(folded)
            values.append(value)

    seen_aliases = set(seen_values)
    for row, (value, text) in enumerate(rows):
        entries = split_aliases(text)
        if entries and not value:
            errors[row, 0] = translate("config_editor", "Value is required for these aliases")
            continue
        for alias in entries:
            folded = alias.casefold()
            if folded in seen_aliases:
                errors.setdefault((row, 1), f"Duplicate value alias: {alias}")
            seen_aliases.add(folded)
            aliases[alias] = value
    return values, aliases, errors


def field_count_summary(code, count):
    template = (
        translate("config_editor", "{code} · {count} field")
        if count == 1
        else translate("config_editor", "{code} · {count} fields")
    )
    return template.format(code=code, count=count)


class AddFieldDialog(QDialog):
    def __init__(self, fields, parent=None):
        super().__init__(parent)
        self.fields = fields
        self.setWindowTitle(translate("config_editor", "Add field"))
        self.setMinimumWidth(440)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(8)
        form = QFormLayout()
        self.kind = QComboBox()
        self.kind.addItem(translate("config_editor", "Built-in: Kill — 3K"), "kill")
        self.kind.addItem(translate("config_editor", "Built-in: Clutch — 1v4"), "clutch")
        self.kind.addItem(translate("config_editor", "Custom field"), "custom")
        for index, key in enumerate(("kill", "clutch")):
            self.kind.model().item(index).setEnabled(key not in fields)
        self.kind.setCurrentIndex(2)
        self.key = QLineEdit()
        self.field_type = QComboBox()
        self.field_type.addItem(translate("config_editor", "freeform", "field type"), "freeform")
        self.field_type.addItem(translate("config_editor", "enum", "field type"), "enum")
        form.addRow(translate("config_editor", "Field"), self.kind)
        form.addRow(translate("config_editor", "Stable field key"), self.key)
        form.addRow(translate("config_editor", "Type"), self.field_type)
        layout.addLayout(form)
        self.error = QLabel()
        self.error.setWordWrap(True)
        role(self.error, "error")
        layout.addWidget(self.error)
        actions = QHBoxLayout()
        actions.addStretch()
        actions.addWidget(action(translate("config_editor", "Cancel"), self.reject))
        self.add_button = action(translate("config_editor", "Add field"), self.accept)
        role(self.add_button, "primary")
        actions.addWidget(self.add_button)
        layout.addLayout(actions)
        self.kind.currentIndexChanged.connect(self.validate)
        self.key.textChanged.connect(self.validate)
        self.validate()

    def validate(self, *_):
        custom = self.kind.currentData() == "custom"
        self.key.setEnabled(custom)
        self.field_type.setEnabled(custom)
        key = self.key.text().strip() if custom else self.kind.currentData()
        valid = bool(re.fullmatch(r"[a-z][a-z0-9_]*", key)) and key not in self.fields
        if custom:
            valid = valid and key not in GLOBAL_FIELDS | {"kill", "clutch"}
        self.add_button.setEnabled(valid)
        self.error.setText(
            translate(
                "config_editor",
                "Enter a unique lowercase field key; built-in and global names are reserved.",
            )
            if not valid
            else ""
        )

    def field_definition(self):
        key = self.kind.currentData()
        if key != "custom":
            return key, {}
        definition = {"type": self.field_type.currentData()}
        if definition["type"] == "enum":
            definition["values"] = []
        return self.key.text().strip(), definition


class NewGameDialog(QDialog):
    def __init__(self, directory, parent=None, *, identity=None, validate_identity=None):
        super().__init__(parent)
        self.directory = directory
        self.identity = identity
        self.validate_identity = validate_identity
        self.setWindowTitle(translate("config_editor", "New game"))
        self.setMinimumWidth(440)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(8)
        form = QFormLayout()
        self.name = QLineEdit()
        self.code = QLineEdit()
        if identity:
            self.name.setText(identity["name"])
            self.code.setText(identity["code"])
        form.addRow(translate("config_editor", "Canonical game name"), self.name)
        form.addRow(translate("config_editor", "Display code"), self.code)
        layout.addLayout(form)
        requirements = QLabel(
            (
                translate("config_editor", "Name: unique official name.\n")
                if identity
                else translate(
                    "config_editor", "Name: unique official name, suitable for a filename.\n"
                )
            )
            + translate(
                "config_editor", "Code: unique, 2–6 uppercase letters or digits (e.g. VAL, BF6)."
            )
        )
        requirements.setWordWrap(True)
        role(requirements, "muted")
        layout.addWidget(requirements)
        self.error = QLabel()
        self.error.setWordWrap(True)
        role(self.error, "error")
        layout.addWidget(self.error)
        actions = QHBoxLayout()
        actions.addStretch()
        cancel = action(translate("config_editor", "Cancel"), self.reject)
        self.create = action(translate("config_editor", "Create draft"), self.accept)
        role(self.create, "primary")
        actions.addWidget(cancel)
        actions.addWidget(self.create)
        layout.addLayout(actions)
        self.name.textChanged.connect(self.validate)
        self.code.textChanged.connect(self.validate)
        self.validate()

    def candidate(self):
        name, code = self.name.text(), self.code.text()
        if self.identity:
            name = normalize_label(name)
            stem = safe_stem(name)
            paths = {path.stem.casefold() for path in self.directory.glob("*.yaml")}
            basename = stem
            suffix = 2
            while basename.casefold() in paths:
                basename = f"{stem} {suffix}"
                suffix += 1
            path = new_game_path(self.directory, basename)
        else:
            path = new_game_path(self.directory, name)
        if not re.fullmatch(GAME_CODE_PATTERN, code):
            raise ValueError(
                translate("config_editor", "Display code requires 2–6 uppercase letters or digits.")
            )
        draft = initial_game_draft(name, code)
        validate_candidate(self.directory, path.name, draft)
        if self.validate_identity:
            self.validate_identity(name, code, self.identity["game_id"] if self.identity else None)
        return path, draft

    def validate(self):
        try:
            self.candidate()
        except ValueError as error:
            self.error.setText(str(error) if self.name.text() or self.code.text() else "")
            self.create.setEnabled(False)
        else:
            self.error.setText("")
            self.create.setEnabled(True)


def action(label, callback):
    button = QPushButton(label)
    button.clicked.connect(callback)
    return button


def row(*widgets):
    layout = QHBoxLayout()
    layout.setContentsMargins(0, 0, 0, 0)
    for widget in widgets:
        layout.addWidget(widget)
    layout.addStretch()
    return layout


class TableEditDelegate(QStyledItemDelegate):
    def __init__(self, changed, add_row, search_text, parent):
        super().__init__(parent)
        self.changed = changed
        self.add_row = add_row
        self.search_text = search_text

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        query = self.search_text().casefold()
        if query and query in str(index.data() or "").casefold():
            option.backgroundBrush = QBrush(QColor(COLORS["status_warning_soft"]))

    def createEditor(self, parent, option, index):
        editor = super().createEditor(parent, option, index)
        if isinstance(editor, QLineEdit):
            editor.textEdited.connect(lambda _text: self.changed())
        return editor

    def eventFilter(self, watched, event):
        if isinstance(watched, QLineEdit) and event.type() == QEvent.Type.KeyPress:
            self.parent().ensure_row_visible(self.parent().currentIndex())
        add_after_commit = (
            isinstance(watched, QLineEdit)
            and event.type() == QEvent.Type.KeyPress
            and event.key() in {Qt.Key.Key_Return, Qt.Key.Key_Enter}
            and event.modifiers() == Qt.KeyboardModifier.NoModifier
            and self.parent().currentRow() == self.parent().rowCount() - 1
        )
        if add_after_commit:
            self.commitData.emit(watched)
            self.closeEditor.emit(watched, QAbstractItemDelegate.EndEditHint.NoHint)
            self.add_row()
            return True
        return super().eventFilter(watched, event)


class ConfigTable(QTableWidget):
    def __init__(self, columns, changed, parent=None):
        super().__init__(0, columns, parent)
        self.changed = changed
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)

    def fit_height(self):
        visible_rows = min(self.rowCount(), 12)
        rows_height = sum(self.rowHeight(row) for row in range(visible_rows))
        rows_height += max(0, 3 - visible_rows) * self.verticalHeader().defaultSectionSize()
        header_height = self.horizontalHeader().sizeHint().height()
        self.setFixedHeight(rows_height + header_height + 2 * self.frameWidth())

    def fit_columns(self):
        header = self.horizontalHeader()
        for column in range(self.columnCount() - 1):
            self.resizeColumnToContents(column)
            header.resizeSection(column, max(header.sectionSize(column), header.sectionSizeHint(column)))

    def ensure_row_visible(self, index):
        if not index.isValid():
            return
        self.scrollTo(index, QAbstractItemView.ScrollHint.EnsureVisible)
        ancestor = self.parentWidget()
        while ancestor is not None:
            if isinstance(ancestor, QScrollArea) and ancestor.widget() is not None:
                rect = self.visualRect(index)
                center = self.viewport().mapTo(ancestor.widget(), rect.center())
                ancestor.ensureVisible(
                    center.x(), center.y(), (rect.width() + 1) // 2, (rect.height() + 1) // 2
                )
            ancestor = ancestor.parentWidget()

    def edit(self, index, trigger=QAbstractItemView.EditTrigger.AllEditTriggers, event=None):
        started = super().edit(index, trigger, event)
        if started:
            self.ensure_row_visible(index)
            # Table growth and editor focus can adjust the enclosing scroll area again.
            QTimer.singleShot(0, self, self.reveal_active_editor)
        return started

    def reveal_active_editor(self):
        if self.state() == QAbstractItemView.State.EditingState:
            self.ensure_row_visible(self.currentIndex())

    def startDrag(self, supported_actions):
        item = self.currentItem()
        if item is None:
            return
        selection = QItemSelectionModel.SelectionFlag
        self.setCurrentItem(item, selection.ClearAndSelect | selection.Rows)
        # dropEvent moves the row in place, so Qt must not remove source items after the drop.
        drag = QDrag(self)
        drag.setMimeData(self.mimeData(self.selectedItems()))
        drag.exec(Qt.DropAction.MoveAction)

    def dropEvent(self, event):
        if event.source() is not self or self.currentRow() < 0:
            event.ignore()
            return
        source = self.currentRow()
        index = self.indexAt(event.position().toPoint())
        target = index.row() if index.isValid() else self.rowCount()
        if self.dropIndicatorPosition() == QAbstractItemView.DropIndicatorPosition.BelowItem:
            target += 1
        if target > source:
            target -= 1
        self.move_row(source, target)
        event.acceptProposedAction()

    def move_row(self, source, target):
        if source == target:
            return
        column = self.currentColumn()
        blocked = self.blockSignals(True)
        items = [self.takeItem(source, offset) for offset in range(self.columnCount())]
        self.removeRow(source)
        self.insertRow(target)
        for offset, item in enumerate(items):
            self.setItem(target, offset, item)
        self.setCurrentCell(target, column)
        self.blockSignals(blocked)
        self.changed()


class GameListDelegate(QStyledItemDelegate):
    def sizeHint(self, option, index):
        title_height = QFontMetrics(font("md", "medium", base=option.font)).height()
        summary_height = QFontMetrics(font("sm", base=option.font)).height()
        return QSize(100, title_height + summary_height + 18)

    def paint(self, painter, option, index):
        painter.save()
        painter.setClipRect(option.rect)
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)
        focused = bool(option.state & QStyle.StateFlag.State_HasFocus)
        row = option.rect
        if selected or hovered:
            painter.fillRect(row, QColor(widget_colors(self.parent())["accent_soft" if selected else "surface_hover"]))
        if selected:
            painter.fillRect(QRect(row.left(), row.top(), 3, row.height()), QColor(widget_colors(self.parent())["accent_default"]))
        if focused:
            painter.setPen(QColor(widget_colors(self.parent())["focus"]))
            painter.drawRect(row.adjusted(0, 0, -1, -1))

        left = row.left() + 12
        width = max(0, row.right() - left - 8)
        title_font = font("md", "medium", base=option.font)
        summary_font = font("sm", base=option.font)
        title_metrics = QFontMetrics(title_font)
        summary_metrics = QFontMetrics(summary_font)
        top = row.top() + (row.height() - title_metrics.height() - summary_metrics.height() - 2) // 2 - 1
        painter.setFont(title_font)
        painter.setPen(QColor(widget_colors(self.parent())["text_primary"]))
        painter.drawText(
            QRect(left, top, width, title_metrics.height()),
            Qt.AlignmentFlag.AlignVCenter,
            title_metrics.elidedText(index.data(), Qt.TextElideMode.ElideRight, width),
        )
        painter.setFont(summary_font)
        painter.setPen(QColor(widget_colors(self.parent())["text_secondary"]))
        summary = " · ".join(filter(None, (index.data(GAME_SUMMARY_ROLE), index.data(GAME_SIZE_ROLE))))
        source = index.data(GAME_SOURCE_ROLE) or ""
        source_width = min(width, summary_metrics.horizontalAdvance(source))
        summary_top = top + title_metrics.height() + 2
        if source:
            painter.drawText(
                QRect(left + width - source_width, summary_top, source_width, summary_metrics.height()),
                Qt.AlignmentFlag.AlignVCenter,
                source,
            )
            width = max(0, width - source_width - 8)
        additions = index.data(GAME_ADDITIONS_ROLE) or ""
        additions_width = min(width, summary_metrics.horizontalAdvance(additions)) if additions else 0
        summary_width = max(0, width - additions_width - (4 if additions else 0))
        visible_summary = summary_metrics.elidedText(summary, Qt.TextElideMode.ElideRight, summary_width)
        painter.drawText(
            QRect(left, summary_top, summary_width, summary_metrics.height()),
            Qt.AlignmentFlag.AlignVCenter,
            visible_summary,
        )
        if additions:
            painter.setPen(QColor(widget_colors(self.parent())["accent_default"]))
            painter.drawText(
                QRect(left + summary_metrics.horizontalAdvance(visible_summary) + 4,
                      summary_top, additions_width, summary_metrics.height()),
                Qt.AlignmentFlag.AlignVCenter,
                summary_metrics.elidedText(additions, Qt.TextElideMode.ElideRight, additions_width),
            )
        painter.restore()


class Rows(QWidget):
    def __init__(self, headings, changed, parent=None, hint=""):
        super().__init__(parent)
        body = QVBoxLayout(self)
        body.setContentsMargins(0, 0, 0, 0)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.table = ConfigTable(len(headings), self.rows_changed)
        self.table.setItemDelegate(
            TableEditDelegate(changed, self.add, lambda: self.search.text(), self.table)
        )
        self.table.setHorizontalHeaderLabels(headings)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        header.setStretchLastSection(True)
        header.setHighlightSections(False)
        self.table.verticalHeader().hide()
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectItems)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setDragEnabled(True)
        self.table.setAcceptDrops(True)
        self.table.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.table.setDragDropOverwriteMode(False)
        self.table.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.DoubleClicked
            | QAbstractItemView.EditTrigger.SelectedClicked
            | QAbstractItemView.EditTrigger.EditKeyPressed
            | QAbstractItemView.EditTrigger.AnyKeyPressed
        )
        self.table.fit_height()
        self.table.fit_columns()
        self.table.model().rowsInserted.connect(self.table.fit_height)
        self.table.model().rowsRemoved.connect(self.table.fit_height)
        header.geometriesChanged.connect(self.table.fit_height)
        self.table.setToolTip(
            translate(
                "config_editor",
                "Double-click or type to edit · Enter on the last row adds a row · "
                "Ctrl+V pastes lines as rows · Delete removes selected rows",
            )
        )
        self.table.viewport().installEventFilter(self)
        self.table.installEventFilter(self)
        self.table.itemChanged.connect(lambda _: self.rows_changed())
        body.addWidget(self.table)
        self.remove_button = action(translate("config_editor", "Remove row"), self.remove)
        self.remove_button.setEnabled(False)
        self.table.itemSelectionChanged.connect(self.update_remove_button)
        self.search = QLineEdit()
        self.search.setProperty("configRowSearch", True)
        self.search.setFixedHeight(self.remove_button.sizeHint().height())
        self.search.setPlaceholderText(translate("config_editor", "Search rows"))
        self.search.textChanged.connect(self.update_search)
        self.previous_match = tool(
            "chevron-up", translate("config_editor", "Previous match"), lambda: self.move_match(-1)
        )
        self.next_match = tool(
            "chevron-down", translate("config_editor", "Next match"), lambda: self.move_match(1)
        )
        actions = QHBoxLayout()
        actions.setContentsMargins(0, 0, 0, 0)
        actions.setSpacing(4)
        actions.addWidget(action(translate("config_editor", "Add row"), self.add))
        actions.addWidget(self.remove_button)
        actions.addWidget(self.search, 1)
        actions.addWidget(self.previous_match)
        actions.addWidget(self.next_match)
        body.addLayout(actions)
        self.hint = QLabel(hint, self)
        self.hint.setWordWrap(True)
        role(self.hint, "secondary")
        self.hint.setVisible(bool(hint))
        body.addWidget(self.hint)
        self.changed = changed
        self.update_search()

    def rows_changed(self):
        self.changed()
        self.update_search()

    def matches(self):
        query = self.search.text().casefold()
        if not query:
            return []
        return [
            (row, column)
            for row in range(self.table.rowCount())
            for column in range(self.table.columnCount())
            if query in self.table.item(row, column).text().casefold()
        ]

    def update_search(self):
        matches = self.matches()
        self.previous_match.setEnabled(bool(matches))
        self.next_match.setEnabled(bool(matches))
        self.table.viewport().update()

    def move_match(self, direction):
        matches = self.matches()
        if not matches:
            return
        current = (self.table.currentRow(), self.table.currentColumn())
        position = matches.index(current) if current in matches else (-1 if direction > 0 else 0)
        row, column = matches[(position + direction) % len(matches)]
        self.table.setCurrentCell(row, column)
        self.table.scrollToItem(self.table.item(row, column))

    def eventFilter(self, watched, event):
        if (
            watched is self.table
            and event.type() == QEvent.Type.KeyPress
            and self.table.isEnabled()
            and self.table.state() != QAbstractItemView.State.EditingState
        ):
            if event.key() == Qt.Key.Key_Delete and event.modifiers() == Qt.KeyboardModifier.NoModifier:
                self.remove()
                return True
            if event.key() == Qt.Key.Key_V and event.modifiers() == Qt.KeyboardModifier.ControlModifier:
                self.paste(QApplication.clipboard().text())
                return True
        if (
            watched is self.table
            and event.type() == QEvent.Type.KeyPress
            and event.key() in {Qt.Key.Key_Return, Qt.Key.Key_Enter}
            and event.modifiers() == Qt.KeyboardModifier.NoModifier
            and self.table.currentRow() == self.table.rowCount() - 1
            and self.table.isEnabled()
        ):
            self.add(append=True)
            return True
        if (
            watched is self.table.viewport()
            and event.type() == QEvent.Type.MouseButtonDblClick
            and event.button() == Qt.MouseButton.LeftButton
            and self.table.isEnabled()
            and not self.table.indexAt(event.position().toPoint()).isValid()
        ):
            self.table.setFocus()
            self.add(append=True)
            return True
        return super().eventFilter(watched, event)

    def values(self):
        return [[value.strip() for value in entry] for entry in self.raw_values()]

    def set_invalid_cells(self, errors):
        blocked = self.table.blockSignals(True)
        editor = QApplication.focusWidget()
        active = (
            (self.table.currentRow(), self.table.currentColumn())
            if isinstance(editor, QLineEdit) and self.table.isAncestorOf(editor)
            and editor.isVisible() else None
        )
        for row in range(self.table.rowCount()):
            for column in range(self.table.columnCount()):
                if (row, column) == active:
                    continue
                item = self.table.item(row, column)
                invalid = errors.get((row, column))
                if item.font().underline() != bool(invalid) or item.toolTip() != (invalid or ""):
                    item.setForeground(
                        QBrush(QColor(COLORS["status_danger"])) if invalid else QBrush()
                    )
                    item_font = item.font()
                    item_font.setUnderline(bool(invalid))
                    item.setFont(item_font)
                    item.setToolTip(invalid or "")
        self.table.blockSignals(blocked)
        if active is not None:
            invalid = errors.get(active)
            palette = editor.palette()
            palette.setColor(
                QPalette.ColorRole.Text,
                QColor(COLORS["status_danger" if invalid else "text_primary"]),
            )
            editor.setPalette(palette)
            if editor.font().underline() != bool(invalid):
                cursor = editor.cursorPosition()
                selection_start = editor.selectionStart()
                selection_length = len(editor.selectedText())
                editor_font = editor.font()
                editor_font.setUnderline(bool(invalid))
                editor.setFont(editor_font)
                if selection_start >= 0:
                    editor.setSelection(selection_start, selection_length)
                else:
                    editor.setCursorPosition(cursor)

    def raw_values(self):
        result = [
            [self.table.item(row, column).text() if self.table.item(row, column) else ""
             for column in range(self.table.columnCount())]
            for row in range(self.table.rowCount())
        ]
        editor = QApplication.focusWidget()
        if isinstance(editor, QLineEdit) and self.table.isAncestorOf(editor):
            row, column = self.table.currentRow(), self.table.currentColumn()
            if row >= 0 and column >= 0:
                result[row][column] = editor.text()
        return result

    def set_values(self, values):
        blocked = self.table.blockSignals(True)
        self.table.setRowCount(len(values))
        for row, values_row in enumerate(values):
            self.set_row_items(row, values_row)
        self.table.fit_columns()
        self.table.blockSignals(blocked)
        self.clear_selection()
        self.changed()
        self.update_search()

    def clear_selection(self):
        self.table.clearSelection()
        self.table.setCurrentItem(None)

    def update_remove_button(self):
        self.remove_button.setEnabled(bool(self.table.selectedItems()))

    def add(self, values_row=None, *, append=False):
        begin_edit = not isinstance(values_row, (tuple, list))
        if begin_edit:
            values_row = []
        index = self.insertion_row() if begin_edit and not append else self.table.rowCount()
        blocked = self.table.blockSignals(True)
        self.table.insertRow(index)
        self.set_row_items(index, values_row)
        if begin_edit:
            self.table.setCurrentCell(index, 0)
        self.table.blockSignals(blocked)
        if begin_edit:
            self.update_remove_button()
        self.changed()
        self.update_search()
        if begin_edit:
            self.table.setFocus()
            self.table.editItem(self.table.item(index, 0))

    def set_row_items(self, row, values):
        for column in range(self.table.columnCount()):
            value = str(values[column]) if column < len(values) else ""
            self.table.setItem(row, column, QTableWidgetItem(value))

    def insertion_row(self):
        selected = self.table.selectedItems()
        if not selected:
            return self.table.rowCount()
        current = self.table.currentItem()
        return (current if current is not None and current.isSelected() else selected[0]).row() + 1

    def paste(self, text):
        lines = text.splitlines()
        if not lines:
            return
        current = self.table.currentItem()
        if len(lines) == 1 and "\t" not in lines[0] and current is not None:
            current.setText(lines[0])
            return
        start = self.insertion_row()
        blocked = self.table.blockSignals(True)
        for index, line in enumerate(lines, start):
            self.table.insertRow(index)
            self.set_row_items(index, line.split("\t"))
        self.table.blockSignals(blocked)
        self.rows_changed()

    def remove(self):
        selected = {item.row() for item in self.table.selectedItems()}
        if selected:
            blocked = self.table.blockSignals(True)
            for index in sorted(selected, reverse=True):
                self.table.removeRow(index)
            self.table.blockSignals(blocked)
            self.update_remove_button()
            self.rows_changed()


class ConfigEditor(QWidget):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.directory = window.root / "configs/games"
        self.source = None
        self.draft = None
        self.field_key = None
        self.dirty = False
        self.histories = {}
        self.initial_states = {}
        self.saved_states = {}
        self.saved_histories = {}
        self.last_state = None
        self.revert_armed = False
        self.loading = False
        self.files_loaded = False
        self.promoting_game_id = None
        # Game files changed on disk and not yet named in the status line.
        self.disk_updates = set()
        self.disk_update_text = ""
        self.sidebar_header = PanelHeader(
            translate("config_editor", "Games"), glyph="gamepad-2"
        )
        self.sidebar_header.setObjectName("configSidebarHeader")
        if not window.lite:
            self.new_game_button = tool(
                "plus", translate("config_editor", "New game"), lambda: self.new_game()
            )
            self.sidebar_header.add_action(self.new_game_button)
        self.reload_button = tool(
            "refresh-cw", translate("config_editor", "Reload game configurations"), self.reload
        )
        self.sidebar_header.add_action(self.reload_button)
        self.sidebar_search = QWidget(window.left)
        self.sidebar_search.setObjectName("configSidebarSearch")
        search_layout = QVBoxLayout(self.sidebar_search)
        padding = SIZES["panel_padding"]
        search_layout.setContentsMargins(padding, padding, padding, 8)
        self.game_search = QLineEdit()
        if window.lite:
            add_search_icon(self.game_search)
        self.game_search.setPlaceholderText(translate("config_editor", "Search games"))
        self.game_search.setProperty("librarySearch", True)
        self.game_search.textChanged.connect(self.filter_games)
        search_layout.addWidget(self.game_search)
        self.sidebar = QWidget(window.left)
        role(self.sidebar, "transparent")
        side = QVBoxLayout(self.sidebar)
        side.setContentsMargins(0, 0, 0, 0)
        self.games = QListWidget()
        self.games.setObjectName("configGames")
        self.games.setItemDelegate(GameListDelegate(self.games))
        self.games.setMouseTracking(True)
        self.games.currentItemChanged.connect(self.select_game)
        side.addWidget(self.games, 1)

        body = QVBoxLayout(self)
        body.setContentsMargins(0, 0, 0, 0)
        self.content = QStackedWidget()
        body.addWidget(self.content, 1)
        self.fields_editor = GameIdentityPane(window, read_only=True) if window.lite else QWidget()
        self.content.addWidget(self.fields_editor)
        self.learned_identity = GameIdentityPane(
            window, self.identity_changed, None if window.lite else self.new_game,
        )
        self.content.addWidget(self.learned_identity)
        if window.lite:
            return
        self.build_agent_button()
        body = QVBoxLayout(self.fields_editor)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(8)
        description = QLabel(
            translate("config_editor", "Edit game fields stored in configs/games.")
        )
        role(description, "secondary")
        body.addWidget(description)
        self.tabs = QTabWidget()
        body.addWidget(self.tabs, 1)
        self.build_identity()
        self.build_fields()
        self.build_title()
        self.recovery = QPlainTextEdit()
        self.recovery.setPlaceholderText(
            translate(
                "config_editor", "Repair the YAML, then save to return to the structured editor."
            )
        )
        self.recovery.textChanged.connect(self.mark_dirty)
        self.tabs.addTab(self.recovery, translate("config_editor", "Repair YAML"))
        self.tabs.setTabVisible(3, False)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.hide()
        body.addWidget(self.status)
        self.revert_button = action(translate("config_editor", "Revert"), self.revert)
        self.yaml_button = self.build_yaml_button()
        actions = row(self.yaml_button, self.revert_button)
        self.validation_message = QLabel()
        self.validation_message.setWordWrap(True)
        role(self.validation_message, "error")
        self.validation_message.hide()
        actions.addWidget(self.validation_message, 1)
        self.save_button = action(translate("config_editor", "Save"), self.save)
        role(self.save_button, "primary")
        self.tabs.currentChanged.connect(self.clear_save_confirmation)
        self.tabs.currentChanged.connect(self.clear_disk_update)
        self.learned_identity.tabs.currentChanged.connect(self.clear_disk_update)
        for control in (self.learned_identity.name, self.learned_identity.code):
            control.textEdited.connect(self.clear_disk_update)
        actions.addWidget(self.save_button)
        body.addLayout(actions)
        QApplication.instance().installEventFilter(self)
        for rows in self.findChildren(Rows):
            rows.table.itemSelectionChanged.connect(
                lambda rows=rows: self.select_table(rows)
            )

    def can_leave(self, target):
        return self.confirm_discard()

    def enter(self, previous, *, export_entry=False):
        self.enter_panel()

    def leave(self, target):
        self.clear_save_confirmation()
        if not self.window.lite:
            self.clear_disk_update()

    def build_agent_button(self):
        self.agent_request = ""
        self.agent_dialog = None
        self.agent_button = AgentEditButton(
            translate("agent_edit", "Edit with agent (external)"),
            used=bool(self.window.settings.get("agent_edit_used", False)),
        )
        self.agent_button.clicked.connect(self.open_agent_edit)
        header = self.window.page_strips["Config"]
        # The visible edge keeps the heading inset; the glow margin extends past it.
        inset = SIZES["lite_heading_inset"]
        header.layout().setContentsMargins(inset, 0, inset - SIZES["agent_glow"], 0)
        header.actions.addWidget(self.agent_button)
        header.layout().align_control(self.agent_button)

    def open_agent_edit(self):
        if self.agent_dialog is not None:
            return
        self.commit_table_edit()
        dialog = AgentEditDialog(
            self.window, build_prompt=self.agent_prompt, guide=agent_guide_path(),
            request=self.agent_request, dirty=self.dirty,
        )
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.request_changed.connect(lambda text: setattr(self, "agent_request", text))
        dialog.prompt_copied.connect(self.mark_agent_edit_used)
        dialog.finished.connect(lambda _result: setattr(self, "agent_dialog", None))
        self.agent_dialog = dialog
        dialog.open()

    def agent_prompt(self, request):
        selected = {}
        item = self.games.currentItem()
        identity = item.data(GAME_IDENTITY_ROLE) if item else None
        if identity:
            selected = {"name": identity["name"], "code": identity["code"]}
        elif item and self.source is not None:
            if self.source.digest is None:
                selected = {"name": self.name.text()}
            elif path := self.selected_yaml_path():
                selected = {"name": item.text(), "path": path}
        release = installed_release()
        return build_agent_prompt(
            self.window.root, release["version"] if release else "source",
            agent_guide_path(), request, **selected,
        )

    def mark_agent_edit_used(self):
        self.agent_button.set_used()
        if not self.window.settings.get("agent_edit_used"):
            self.window.settings["agent_edit_used"] = True
            self.window.save_settings()

    def build_yaml_button(self):
        button = QToolButton()
        button.setObjectName("configYamlButton")
        button.setText(translate("config_editor", "Open YAML folder"))
        button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        button.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
        button.clicked.connect(self.window.open_configs)
        menu = QMenu(button)
        menu.setToolTipsVisible(True)
        self.show_yaml_action = menu.addAction(
            translate("config_editor", "Show game file in Explorer"), self.show_yaml_file
        )
        self.agent_guide_action = menu.addAction(
            translate("config_editor", "Open agent guide"), self.open_agent_guide
        )
        menu.aboutToShow.connect(self.update_yaml_menu)
        button.setMenu(menu)
        self.update_yaml_menu()
        return button

    def selected_yaml_path(self):
        source = self.source
        if source and source.digest is not None and source.path.is_file():
            return source.path.resolve()
        return None

    def update_yaml_menu(self):
        self.show_yaml_action.setEnabled(self.selected_yaml_path() is not None)
        has_guide = agent_guide_path().is_file()
        self.agent_guide_action.setEnabled(has_guide)
        self.agent_guide_action.setToolTip(
            "" if has_guide else translate("config_editor", "Agent guide not found")
        )

    def show_yaml_file(self):
        path = self.selected_yaml_path()
        if path is not None:
            try:
                subprocess.Popen(["explorer.exe", "/select,", str(path)])
            except OSError as error:
                self.message(
                    translate(
                        "config_editor", "Could not show the game file in Explorer: {error}"
                    ).format(error=error),
                    True,
                )

    def open_agent_guide(self):
        path = agent_guide_path()
        if path.is_file():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def clear_save_confirmation(self):
        if self.window.lite:
            return
        if self.save_button.property("role") == "completed":
            self.save_button.setText(translate("config_editor", "Save"))
            self.save_button.setIcon(QIcon())
            role(self.save_button, "primary")

    def refresh_theme(self):
        if self.window.lite:
            return
        if self.save_button.property("role") == "completed":
            self.save_button.setIcon(success_check_icon(16))
        if self.source is not None and self.tabs.currentWidget() is not self.recovery:
            self.refresh_presentation_previews()

    def enter_panel(self):
        if self.files_loaded:
            self.refresh_named_value_rows()
        else:
            self.refresh_after_external_reload()
        self.game_search.setFocus()
        self.game_search.selectAll()

    def build_identity(self):
        page = QWidget()
        form = QFormLayout(page)
        form.setVerticalSpacing(8)
        self.name = QLineEdit()
        self.code = QLineEdit()
        self.code.setMaxLength(GAME_CODE_MAX_LENGTH)
        self.example = QLineEdit()
        for control in (self.name, self.code, self.example):
            control.textChanged.connect(self.mark_dirty)
        self.game_aliases = Rows(
            [translate("config_editor", "Accepted game alias")], self.mark_dirty
        )
        add_identity_rows(form, self.name, self.code, self.game_aliases, example=self.example)
        self.tabs.addTab(page, translate("config_editor", "Identity"))

    def build_fields(self):
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setSpacing(8)
        split = self.fields_split = QSplitter()
        split.installEventFilter(self)
        self.fields_split_sized = False
        self.fields = QListWidget()
        self.fields.currentItemChanged.connect(self.select_field)
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(8)
        left_layout.addWidget(self.fields, 1)
        self.remove_field_button = action(
            translate("config_editor", "Remove field"), self.remove_field
        )
        left_layout.addLayout(
            row(
                action(translate("config_editor", "Add field"), self.add_field),
                self.remove_field_button,
            )
        )
        left.setMinimumWidth(140)
        split.addWidget(left)
        detail = QWidget()
        form = QFormLayout(detail)
        form.setVerticalSpacing(8)
        self.field_form = form
        self.field_type = QComboBox()
        self.field_type.addItem(translate("config_editor", "enum", "field type"), "enum")
        self.field_type.addItem(translate("config_editor", "freeform", "field type"), "freeform")
        self.field_type.currentIndexChanged.connect(self.field_type_changed)
        self.multiple = QCheckBox(translate("config_editor", "Allow multiple ordered values"))
        self.multiple.toggled.connect(self.mark_dirty)
        self.reserved_note = QLabel(
            translate(
                "config_editor",
                "Reserved engine field. Parsing and value format are controlled by DFSorter.",
            )
        )
        self.reserved_note.setWordWrap(True)
        role(self.reserved_note, "secondary")
        form.addRow("", self.reserved_note)
        self.matching_help = tool(
            "circle-help",
            translate("config_editor", MATCHING_HELP),
            lambda: QMessageBox.information(
                self,
                translate("config_editor", MATCHING_HELP_TITLE),
                translate("config_editor", MATCHING_HELP),
            ),
        )
        self.matching_help.setAccessibleName(translate("config_editor", MATCHING_HELP_TITLE))
        set_icon(self.matching_help, "circle-help", "text_secondary")
        self.type_row = QHBoxLayout()
        self.type_row.addWidget(self.field_type, 1)
        self.type_row.addWidget(self.matching_help)
        type_label = QLabel(translate("config_editor", "Type"))
        type_label.setBuddy(self.field_type)
        form.addRow(type_label, self.type_row)
        form.addRow("", self.multiple)
        self.prefixes = Rows(
            [translate("config_editor", "Input prefix")], self.mark_dirty,
            hint=translate(
                "config_editor", "The field name already works as a prefix. Add shorter prefixes, such as wpn."
            ),
        )
        self.values = Rows(
            [translate("config_editor", "Value"), translate("config_editor", "Aliases")],
            self.mark_dirty,
        )
        self.links = Rows(
            [
                translate("config_editor", "Source value"),
                translate("config_editor", "Target field"),
                translate("config_editor", "Target value"),
            ],
            self.mark_dirty,
            hint=translate(
                "config_editor", "A source value fills another field when it is empty; explicit values take priority."
            ),
        )
        form.addRow(translate("config_editor", "Prefix aliases"), self.prefixes)
        form.addRow(translate("config_editor", "Enum values"), self.values)
        form.addRow(translate("config_editor", "Inference links"), self.links)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(detail)
        split.addWidget(scroll)
        split.setStretchFactor(0, 0)
        split.setStretchFactor(1, 1)
        outer.addWidget(split)
        self.fields_tab = self.tabs.addTab(page, translate("config_editor", "Fields"))

    def build_title(self):
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setSpacing(8)
        heading_label = QLabel(translate("config_editor", "Title & review"))
        role(heading_label, "paneHeading")
        outer.addWidget(heading_label)
        hint = QLabel(
            translate(
                "config_editor",
                "Drag rows to set the shared order. Title inclusion and checklist visibility are independent.\n"
                "Suggested fields show an amber ! when missing; they never block Keep or Export.",
            )
        )
        hint.setWordWrap(True)
        role(hint, "secondary")
        outer.addWidget(hint)
        self.presentation = FieldPresentation()
        self.presentation.changed.connect(self.presentation_changed)
        outer.addWidget(self.presentation, 1)
        for text, name in (
            (translate("config_editor", "Working title preview · sample values"), "title_preview"),
            (
                translate("config_editor", "Editing checklist preview · empty fields"),
                "review_preview",
            ),
        ):
            label = QLabel(text)
            role(label, "secondary")
            outer.addWidget(label)
            preview = QLabel()
            preview.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
            preview.setWordWrap(True)
            preview.setTextFormat(Qt.TextFormat.RichText)
            setattr(self, name, preview)
            outer.addWidget(preview)
        legend = QLabel(
            translate(
                "config_editor",
                "{value} populated · {value_2} inferred · ! suggested · o optional · x invalid",
            ).format(value=symbol_text("✓"), value_2=symbol_text("◇"))
        )
        role(legend, "secondary")
        outer.addWidget(legend)
        self.tabs.addTab(page, translate("config_editor", "Title && review"))

    def presentation_changed(self):
        self.break_history_group()
        self.refresh_presentation_previews()
        self.mark_dirty()

    def refresh_presentation_previews(self):
        import html

        entries = self.presentation.entries()
        metadata = {}
        for key, definition in self.draft.get("fields", {}).items():
            value = 3 if key == "kill" else 2 if key == "clutch" else next(iter(definition.get("values", [])), key.replace("_", " "))
            metadata[key] = [value] if definition.get("multiple") else value
        game = SimpleNamespace(name=self.name.text(), code=self.code.text(), display_order=[key for key, included, _ in entries if included])
        registry = SimpleNamespace(game=lambda name: game)
        clip = {
            "game": self.name.text(),
            "metadata": metadata,
            "mainline": translate("config_editor", "Example mainline"),
            "source_path": "example.mp4",
        }
        self.title_preview.setText(
            title(
                clip,
                registry,
                rich=True,
                mainline_separator=" | ",
                rich_styles=title_styles(
                    colors=widget_colors(self.window),
                    game_color=self.window.game_prefix_color(clip["game"]),
                ),
                lowercase=self.window.settings.get("lowercase_generated_titles", True),
            )
        )
        self.review_preview.setText(
            " &nbsp; ".join(
                f'<span style="color:{COLORS["status_warning" if review == "Suggested" else "text_muted"]}">'
                f"{'!' if review == 'Suggested' else 'o'}&nbsp;{html.escape(key)}</span>"
                for key, _, review in entries
                if review != "Hidden"
            )
        )
        preview_font = self.review_preview.font()
        preview_font.setPixelSize(self.window.editing_bottom_size())
        self.review_preview.setFont(preview_font)

    def message(self, value, error=False):
        for status in (self.status, self.learned_identity.status):
            status.setText(value)
            role(status, "error" if error else "secondary")
            status.setVisible(bool(value))

    def edit_history(self):
        if self.source is None:
            return None
        return self.histories.setdefault(self.source.path.name, EditHistory())

    def reset_game_histories(self, filenames):
        for filename in filenames:
            self.histories.pop(filename, None)
            self.saved_histories.pop(filename, None)

    def break_history_group(self):
        history = self.edit_history()
        if history:
            history.group = None

    @staticmethod
    def definition_state(definition):
        links = [
            [str(source), target, str(part)]
            for source, targets in definition.get("links", {}).items()
            for target, value in targets.items()
            for part in (value if isinstance(value, list) else [value])
        ]
        return {
            "extra": {key: deepcopy(value) for key, value in definition.items()
                      if key not in {"type", "multiple", "prefixes", "values", "aliases", "links"}},
            "type": definition.get("type", "enum"),
            "multiple": bool(definition.get("multiple", False)),
            "prefixes": [[value] for value in definition.get("prefixes", [])],
            "values": value_rows(definition),
            "links": links,
        }

    def history_state(self):
        repair = not self.tabs.isTabEnabled(0)
        definition = {} if repair else self.draft.get("fields", {}).get(self.field_key, {})
        field = self.definition_state(definition)
        field.update({
            "type": self.field_type.currentData(), "multiple": self.multiple.isChecked(),
            **{key: getattr(self, key).raw_values()
               for key in ("prefixes", "values", "links")},
        })
        return deepcopy({
            "draft": self.draft, "field_key": self.field_key, "field": field,
            "name": self.name.text(), "code": self.code.text(), "example": self.example.text(),
            "game_aliases": self.game_aliases.raw_values(),
            "presentation": self.presentation.entries(),
            "repair": repair, "yaml": self.recovery.toPlainText(),
            "tab": self.tabs.currentIndex(),
        })

    def state_content(self, state):
        if state["repair"]:
            return {"yaml": state["yaml"]}
        fields = {key: self.definition_state(value)
                  for key, value in state["draft"].get("fields", {}).items()}
        if state["field_key"] in fields and state["field_key"] not in {"kill", "clutch"}:
            fields[state["field_key"]] = state["field"]
        return {**{key: state[key] for key in
                   ("name", "code", "example", "game_aliases", "presentation")},
                "fields": fields}

    def update_dirty(self):
        if self.source is None or self.loading:
            return
        name = self.source.path.name
        content = self.state_content(self.last_state)
        was_dirty = self.dirty
        self.dirty = self.source.digest is None or content != self.state_content(self.saved_states[name])
        if was_dirty and not self.dirty and self.window.external_game_configs_pending:
            self.window.game_config_watcher.schedule()
        if self.source.digest is None:
            for index in range(self.games.count()):
                item = self.games.item(index)
                if item.data(Qt.ItemDataRole.UserRole) == name:
                    item.setText(self.name.text())
                    count = len(self.draft.get("fields", {}))
                    summary = field_count_summary(self.code.text(), count)
                    item.setData(GAME_SUMMARY_ROLE, summary)
                    item.setData(GAME_SIZE_ROLE, translate("config_editor", "Unsaved"))
                    item.setToolTip(
                        translate("config_editor", "{value}\n{summary} · Unsaved").format(
                            value=self.name.text(), summary=summary
                        )
                    )
        self.validate_draft()
        if self.dirty:
            self.clear_save_confirmation()
        self.save_button.setEnabled(self.dirty and not self.validation_message.text())
        self.revert_button.setEnabled(content != self.state_content(self.initial_states[name]))
        self.window.update_history_controls()

    def validate_draft(self):
        errors = {self.prefixes: {}, self.values: {}, self.links: {}}
        if self.tabs.currentIndex() != 3 and self.field_key in self.draft.get("fields", {}):
            fields = self.draft["fields"]
            values, _, errors[self.values] = parse_value_rows(self.values.values())
            canonical = set(values)
            seen_prefixes = {self.field_key.casefold()}
            for row, (prefix,) in enumerate(self.prefixes.values()):
                if prefix:
                    folded = prefix.casefold()
                    if folded in seen_prefixes:
                        errors[self.prefixes][(row, 0)] = translate(
                            "config_editor", "Duplicate prefix alias: {prefix}"
                        ).format(prefix=prefix)
                    seen_prefixes.add(folded)
            for row, (source, target, value) in enumerate(self.links.values()):
                if not (source or target or value):
                    continue
                if not source:
                    errors[self.links][(row, 0)] = translate(
                        "config_editor", "Link source value is required"
                    )
                elif self.field_type.currentData() == "enum" and source not in canonical:
                    errors[self.links][(row, 0)] = translate(
                        "config_editor", "Unknown source value: {source}"
                    ).format(source=source)
                if not target:
                    errors[self.links][(row, 1)] = translate(
                        "config_editor", "Link target field is required"
                    )
                elif target not in fields:
                    errors[self.links][(row, 1)] = translate(
                        "config_editor", "Unknown target field: {target}"
                    ).format(target=target)
                if not value:
                    errors[self.links][(row, 2)] = translate(
                        "config_editor", "Link target value is required"
                    )
                elif target in {"kill", "clutch"}:
                    try:
                        number = int(value)
                        if number < (0 if target == "kill" else 1):
                            raise ValueError
                    except ValueError:
                        errors[self.links][(row, 2)] = translate(
                            "config_editor", "Invalid {target} link value: {value}"
                        ).format(target=target, value=value)
                elif target in fields and fields[target].get("type") == "enum":
                    target_values = (
                        canonical if target == self.field_key else set(fields[target].get("values", []))
                    )
                    if value not in target_values:
                        errors[self.links][(row, 2)] = translate(
                            "config_editor", "Unknown {target} value: {value}"
                        ).format(target=target, value=value)
        for rows, invalid in errors.items():
            rows.set_invalid_cells(invalid)
        try:
            if self.tabs.currentIndex() == 3:
                candidate = yaml_parser().load(self.recovery.toPlainText())
                if not isinstance(candidate, dict):
                    raise ValueError(translate("config_editor", "Game YAML must contain a mapping"))
            else:
                candidate = self.collect()
            if (
                self.source.digest is not None
                and isinstance(self.source.document, dict)
                and candidate.get("name") != self.source.document.get("name")
            ):
                raise ValueError(
                    translate(
                        "config_editor", "Canonical names of existing games cannot be changed"
                    )
                )
            error = next(
                (message for invalid in errors.values() for message in invalid.values()), ""
            )
            if not error:
                validate_candidate(self.directory, self.source.path.name, candidate)
                allowed = self.promoting_game_id
                if self.source.digest is not None and isinstance(self.source.document, dict):
                    existing = self.window.registry.game(self.source.document.get("name"))
                    allowed = existing.game_id if existing else None
                self.validate_game_identity(candidate.get("name"), candidate.get("code"), allowed)
        except Exception as failure:
            error = str(failure)
        self.validation_message.setText(error)
        self.validation_message.setToolTip(error)
        self.validation_message.setVisible(bool(error))
        return error

    def restore_state(self, state):
        self.clear_disk_update()
        self.cancel_revert()
        self.commit_table_edit()
        self.loading = True
        self.draft = deepcopy(state["draft"])
        if state["repair"]:
            self.recovery.setPlainText(state["yaml"])
            for index in range(3):
                self.tabs.setTabEnabled(index, False)
            self.tabs.setTabEnabled(3, True)
            self.tabs.setTabVisible(3, True)
            self.tabs.setCurrentIndex(3)
            self.loading = False
            self.last_state = self.history_state()
            self.update_dirty()
            return
        self.show_draft()
        for index in range(self.fields.count()):
            if self.fields.item(index).text() == state["field_key"]:
                self.fields.setCurrentRow(index)
                break
        self.field_type.setCurrentIndex(self.field_type.findData(state["field"]["type"]))
        self.multiple.setChecked(state["field"]["multiple"])
        for key in ("prefixes", "values", "links"):
            getattr(self, key).set_values(state["field"][key])
        self.name.setText(state["name"])
        self.code.setText(state["code"])
        self.example.setText(state["example"])
        self.game_aliases.set_values(state["game_aliases"])
        self.presentation.set_entries(state["presentation"])
        self.refresh_presentation_previews()
        self.recovery.setPlainText(state["yaml"])
        for index in range(3):
            self.tabs.setTabEnabled(index, not state["repair"])
        self.tabs.setTabEnabled(3, state["repair"])
        self.tabs.setTabVisible(3, state["repair"])
        self.tabs.setCurrentIndex(state["tab"])
        self.update_field_rows()
        self.loading = False
        self.last_state = self.history_state()
        self.update_dirty()

    def undo(self, redo=False):
        self.commit_table_edit()
        self.break_history_group()
        history = self.edit_history()
        operation = history.pending(redo) if history else None
        if operation:
            self.restore_state(operation.after if redo else operation.before)
            history.finish(redo)
            self.window.update_history_controls()

    def cancel_revert(self):
        if not self.revert_armed:
            return
        self.revert_armed = False
        self.revert_button.setText(translate("config_editor", "Revert"))
        role(self.revert_button, "secondary")

    def select_table(self, selected):
        if not selected.table.selectedItems():
            return
        focus = QApplication.focusWidget()
        if focus is not None and not selected.table.isAncestorOf(focus):
            self.commit_table_edit()
        for rows in self.findChildren(Rows):
            if rows is not selected:
                rows.clear_selection()

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Type.Show and watched is self.fields_split and not self.fields_split_sized:
            self.fields_split_sized = True
            watched.setSizes([180, watched.width() - watched.handleWidth() - 180])
        if (
            self.isVisible()
            and event.type() == QEvent.Type.MouseButtonPress
            and isinstance(watched, QWidget)
        ):
            tables = self.findChildren(Rows)
            target = next(
                (rows for rows in tables
                 if watched is rows.table or rows.table.isAncestorOf(watched)),
                None,
            )
            # Row actions need the current cell until their clicked signal runs.
            row_action = isinstance(watched, QPushButton) and any(
                rows.isAncestorOf(watched) for rows in tables
            )
            if not row_action:
                focus = QApplication.focusWidget()
                if target is None or focus is None or not target.table.isAncestorOf(focus):
                    self.commit_table_edit()
                for rows in tables:
                    if rows is not target:
                        rows.clear_selection()
                if target is not None and watched is target.table.viewport():
                    if not target.table.indexAt(event.position().toPoint()).isValid():
                        self.commit_table_edit()
                        target.clear_selection()
        if self.revert_armed:
            if event.type() == QEvent.Type.MouseButtonPress and watched is not self.revert_button:
                self.cancel_revert()
            elif event.type() == QEvent.Type.KeyPress:
                self.cancel_revert()
                if event.key() == Qt.Key.Key_Escape:
                    return True
        return super().eventFilter(watched, event)

    def mark_dirty(self, *_):
        if not self.loading and self.source is not None:
            self.clear_disk_update()
            if self.tabs.currentWidget() is not self.recovery:
                self.refresh_presentation_previews()
            self.cancel_revert()
            state = self.history_state()
            if self.last_state and self.state_content(state) != self.state_content(self.last_state):
                focus = QApplication.focusWidget()
                group = focus if isinstance(focus, (QLineEdit, QPlainTextEdit)) else None
                self.edit_history().record(self.last_state, state, group=group)
            self.last_state = state
            self.update_dirty()

    def refresh_files(self, select=None, *, game_name=None):
        self.clear_save_confirmation()
        self.games.blockSignals(True)
        self.games.clear()
        items = []
        overlays = (
            {row["game_id"]: row["aliases"] for row in self.window.catalogue.game_overlays()}
            if self.window.lite else {}
        )
        for path in self.directory.glob("*.yaml"):
            try:
                size = path.stat().st_size
            except FileNotFoundError:
                continue
            errors = [error for error in self.window.registry.errors if error.startswith(path.name + ":")]
            game = None
            draft = {}
            if not errors:
                try:
                    draft = GameFile(path).draft()
                    game = self.window.registry.game(draft["name"])
                except (OSError, ValueError, TypeError, KeyError, AttributeError):
                    pass
            item = QListWidgetItem(game.name if game else path.stem)
            item.setData(
                GAME_SUMMARY_ROLE,
                field_count_summary(game.code, len(game.fields))
                if game
                else translate("config_editor", "Invalid configuration"),
            )
            item.setData(GAME_SIZE_ROLE, yaml_size_text(size))
            item.setData(GAME_SOURCE_ROLE, game_source_label("config", lite=self.window.lite))
            item.setData(Qt.ItemDataRole.UserRole, path.name)
            if self.window.lite:
                aliases = [*draft.get("aliases", ()), *overlays.get(game.game_id, ())] if game else []
                item.setData(YAML_IDENTITY_ROLE, {
                    "game_id": path.name,
                    "name": item.text(),
                    "code": game.code if game else "",
                    "aliases": list(dict.fromkeys(aliases)),
                })
            self.set_named_value_row(item, game.name if game else None)
            items.append(item)
        items.extend(self.learned_rows())
        for item in sorted(items, key=lambda row: row.text().casefold()):
            self.games.addItem(item)
            if (select and item.data(Qt.ItemDataRole.UserRole) == select
                    or game_name == item.text()):
                self.games.setCurrentItem(item)
        if self.games.currentItem() is None and self.games.count():
            self.games.setCurrentRow(0)
        self.games.blockSignals(False)
        self.filter_games()
        if self.games.currentItem():
            self.load_selected(self.games.currentItem())
        elif self.window.lite:
            self.fields_editor.load_identity({"game_id": None, "name": "", "code": "", "aliases": []})
            self.content.setCurrentWidget(self.fields_editor)
        else:
            self.source = None
            self.dirty = False
            self.message("")
            self.tabs.setEnabled(False)
            self.save_button.setEnabled(False)
            self.revert_button.setEnabled(False)
            self.content.setCurrentWidget(self.fields_editor)
        self.files_loaded = True
        if not self.window.lite:
            self.update_yaml_menu()

    def refresh_after_external_reload(self):
        selected = self.source.path.name if self.source and self.source.digest is not None else None
        current = self.games.currentItem()
        if self.window.lite:
            if current is not None:
                self.refresh_files(select=current.data(Qt.ItemDataRole.UserRole), game_name=current.text())
            else:
                self.refresh_files()
            return
        identity = current.data(GAME_IDENTITY_ROLE) if current else None
        selected_game = self.window.registry.game(identity["name"]) if identity else None
        tab = self.tabs.currentIndex()
        field_key = self.field_key
        self.refresh_files(select=selected, game_name=selected_game.name if selected_game else None)
        if self.source and self.source.path.name == selected and self.tabs.isTabEnabled(tab):
            if field_key is not None:
                fields = self.fields.findItems(field_key, Qt.MatchFlag.MatchExactly)
                if fields:
                    self.fields.setCurrentItem(fields[0])
            self.tabs.setCurrentIndex(tab)
        self.show_disk_update()

    def show_disk_update(self):
        if self.window.lite or not self.disk_updates:
            return
        names = []
        for filename in self.disk_updates:
            path = self.directory / filename
            # Files that failed to load are reported through the notification instead.
            if any(error.startswith(filename + ":") for error in self.window.registry.errors):
                continue
            names.append(GameFile(path).draft()["name"] if path.is_file() else path.stem)
        self.disk_updates.clear()
        if not names:
            return
        names.sort(key=str.casefold)
        listed = ", ".join(names[:3])
        if len(names) > 3:
            listed += " " + translate("config_editor", "and {count} more").format(
                count=len(names) - 3
            )
        self.disk_update_text = translate("config_editor", "Updated from disk: {names}").format(
            names=listed
        )
        self.message(self.disk_update_text)

    def clear_disk_update(self):
        if self.disk_update_text and self.status.text() == self.disk_update_text:
            self.message("")
        self.disk_update_text = ""

    def learned_rows(self):
        for identity in self.window.catalogue.games():
            if identity["game_id"] == self.promoting_game_id:
                continue
            item = QListWidgetItem(identity["name"])
            item.setData(GAME_SUMMARY_ROLE, identity["code"])
            item.setData(GAME_IDENTITY_ROLE, identity)
            source = game_source_label(identity["source"], lite=self.window.lite)
            item.setData(GAME_SOURCE_ROLE, source)
            item.setToolTip(f'{identity["name"]}\n{identity["code"]} · {source}')
            yield item

    def refresh_learned_rows(self):
        if not self.files_loaded:
            return
        current = self.games.currentItem()
        identity = current.data(GAME_IDENTITY_ROLE) if current else None
        self.games.blockSignals(True)
        for index in reversed(range(self.games.count())):
            if self.games.item(index).data(GAME_IDENTITY_ROLE):
                self.games.takeItem(index)
        selected = None
        for item in self.learned_rows():
            self.insert_game_item(item)
            if identity and item.data(GAME_IDENTITY_ROLE)["game_id"] == identity["game_id"]:
                selected = item
        if selected:
            self.games.setCurrentItem(selected)
        elif current and not identity:
            self.games.setCurrentItem(current)
        else:
            self.games.setCurrentRow(0)
        self.games.blockSignals(False)
        self.filter_games()
        if selected:
            self.learned_identity.load_identity(selected.data(GAME_IDENTITY_ROLE), preserve_inputs=True)
        elif (current is None or identity) and self.games.currentItem():
            self.load_selected(self.games.currentItem())

    def insert_game_item(self, item):
        key = item.text().casefold()
        for index in range(self.games.count()):
            if key < self.games.item(index).text().casefold():
                self.games.insertItem(index, item)
                return
        self.games.addItem(item)

    def identity_changed(self, name):
        self.window.reload_configs()
        self.refresh_files(game_name=name)

    def validate_game_identity(self, name, code, own_id=None):
        registry = self.window.registry
        match = registry.game(name) if isinstance(name, str) else None
        if match and match.game_id != own_id:
            raise ValueError(translate("config_editor", "This game name is already used."))
        if any(game.code == code and game.game_id != own_id for game in registry.games.values()):
            raise ValueError(translate("config_editor", "This game code is already used."))

    def show_external_change_notice(self, visible):
        if self.window.lite:
            return
        if visible:
            self.message(translate("config_editor", EXTERNAL_CHANGE_NOTICE))
        elif self.status.text() == translate("config_editor", EXTERNAL_CHANGE_NOTICE):
            self.message("")

    def set_named_value_row(self, item, game_name):
        count = self.window.named_value_additions[game_name]
        additions = (
            (
                translate("config_editor", "(+{count} named value)")
                if count == 1
                else translate("config_editor", "(+{count} named values)")
            ).format(count=count)
            if count
            else ""
        )
        item.setData(GAME_ADDITIONS_ROLE, additions)
        item.setToolTip(
            f'{item.text()}\n{item.data(GAME_SUMMARY_ROLE)} · {item.data(GAME_SIZE_ROLE)}'
            + (f" {additions}" if additions else "")
            + f' · {item.data(GAME_SOURCE_ROLE)}'
        )

    def refresh_named_value_rows(self):
        # Refresh metadata without switching or replacing an open Config draft.
        for index in range(self.games.count()):
            item = self.games.item(index)
            filename = item.data(Qt.ItemDataRole.UserRole)
            if not filename:
                continue
            path = self.directory / filename
            game = self.window.registry.game(item.text())
            if path.exists():
                item.setData(GAME_SIZE_ROLE, yaml_size_text(path.stat().st_size))
            self.set_named_value_row(item, game.name if game else None)

    def rebase_named_value(self, filename, candidate):
        """Keep registrations in existing snapshots without creating an undo step."""
        def update(state):
            definition = state["draft"].get("fields", {}).get(candidate.field)
            if definition and definition.get("type") == "freeform":
                values = definition.setdefault("values", [])
                if candidate.value.casefold() not in {value.casefold() for value in values}:
                    values.append(candidate.value)
            if state["field_key"] == candidate.field and state["field"]["type"] == "freeform":
                rows = state["field"]["values"]
                if candidate.value.casefold() not in {row[0].casefold() for row in rows if row}:
                    rows.append([candidate.value, ""])

        for states in (self.initial_states, self.saved_states):
            if filename in states:
                update(states[filename])
        for histories in (self.histories, self.saved_histories):
            history = histories.get(filename)
            if history:
                for change in [*history.undo_stack, *history.redo_stack]:
                    update(change.before)
                    update(change.after)
        if self.source and self.source.path.name == filename:
            self.load_game(filename)

    def filter_games(self):
        query = self.game_search.text().strip().casefold()
        for index in range(self.games.count()):
            item = self.games.item(index)
            searchable = (
                item.text(), item.data(GAME_SUMMARY_ROLE) or "",
                item.data(Qt.ItemDataRole.UserRole) or "",
                item.data(GAME_SOURCE_ROLE) or "",
            )
            item.setHidden(bool(query) and not any(query in value.casefold() for value in searchable))

    def confirm_discard(self):
        if self.window.lite:
            return True
        self.cancel_revert()
        self.commit_table_edit()
        if not self.dirty:
            return True
        self.validate_draft()
        choice = QMessageBox(self)
        choice.setWindowTitle(translate("config_editor", "Unsaved configuration"))
        choice.setText(
            translate("config_editor", "Save changes to the current game configuration?")
        )
        warning = (
            translate(
                "config_editor",
                "The new game draft has not been saved. Discarding it will lose the entire draft; "
                "no configuration file will be created.",
            )
            if self.source is not None and self.source.digest is None
            else translate(
                "config_editor",
                "Unsaved changes will be lost if discarded. The saved configuration will remain unchanged.",
            )
        )
        choice.setInformativeText(warning)
        choice.setStandardButtons(
            QMessageBox.StandardButton.Save
            | QMessageBox.StandardButton.Discard
            | QMessageBox.StandardButton.Cancel
        )
        choice.setDefaultButton(QMessageBox.StandardButton.Cancel)
        if self.validation_message.text():
            choice.button(QMessageBox.StandardButton.Save).setEnabled(False)
            choice.setInformativeText(f"{warning}\n\n{self.validation_message.text()}")
        result = choice.exec()
        if result == QMessageBox.StandardButton.Save:
            if self.validation_message.text():
                return False
            return self.save()
        if result == QMessageBox.StandardButton.Discard:
            self.reload_saved()
            return True
        return False

    def commit_table_edit(self):
        editor = QApplication.focusWidget()
        if isinstance(editor, QLineEdit):
            for rows in self.findChildren(Rows):
                if rows.table.isAncestorOf(editor):
                    rows.table.itemDelegate().commitData.emit(editor)
                    rows.table.itemDelegate().closeEditor.emit(
                        editor, QAbstractItemDelegate.EndEditHint.NoHint
                    )
                    break

    def select_game(self, item, previous):
        if item is None:
            return
        if self.window.lite:
            self.load_selected(item)
            return
        filename = item.data(Qt.ItemDataRole.UserRole)
        if self.source and self.source.path.name == filename:
            return
        identity = item.data(GAME_IDENTITY_ROLE)
        if not self.confirm_discard():
            self.games.blockSignals(True)
            if previous is None:
                self.games.setCurrentRow(-1)
            else:
                self.games.setCurrentItem(previous)
            self.games.blockSignals(False)
            return
        for index in range(self.games.count()):
            candidate = self.games.item(index)
            if ((filename and candidate.data(Qt.ItemDataRole.UserRole) == filename)
                    or (identity and candidate.data(GAME_IDENTITY_ROLE) == identity)):
                self.games.blockSignals(True)
                self.games.setCurrentItem(candidate)
                self.games.blockSignals(False)
                self.load_selected(candidate)
                break

    def load_selected(self, item):
        identity = item.data(GAME_IDENTITY_ROLE)
        if self.window.lite:
            pane = self.learned_identity if identity else self.fields_editor
            self.content.setCurrentWidget(pane)
            pane.load_identity(identity or item.data(YAML_IDENTITY_ROLE))
            return
        if identity:
            self.source = self.draft = None
            self.promoting_game_id = None
            self.dirty = False
            self.clear_save_confirmation()
            self.message("")
            self.content.setCurrentWidget(self.learned_identity)
            self.learned_identity.load_identity(identity)
            self.window.update_history_controls()
        else:
            self.load_game(item.data(Qt.ItemDataRole.UserRole))

    def load_game(self, filename):
        self.content.setCurrentWidget(self.fields_editor)
        self.promoting_game_id = None
        self.clear_save_confirmation()
        self.cancel_revert()
        self.loading = True
        self.message("")
        self.source = None
        self.draft = {}
        try:
            self.source = GameFile(self.directory / filename)
            self.draft = self.source.draft()
            errors = [
                error for error in self.window.registry.errors if error.startswith(filename + ":")
            ]
            if errors:
                raise ValueError("\n".join(errors))
            self.show_draft()
            self.tabs.setCurrentIndex(0)
            self.tabs.setTabEnabled(0, True)
            self.tabs.setTabEnabled(1, True)
            self.tabs.setTabEnabled(2, True)
            self.tabs.setTabEnabled(3, False)
            self.tabs.setTabVisible(3, False)
        except (ValueError, TypeError, KeyError, AttributeError) as error:
            self.recovery.setPlainText(
                self.source.text
                if self.source
                else (self.directory / filename).read_text(encoding="utf-8")
            )
            for index in range(3):
                self.tabs.setTabEnabled(index, False)
            self.tabs.setTabEnabled(3, True)
            self.tabs.setTabVisible(3, True)
            self.tabs.setCurrentIndex(3)
            self.message(str(error), True)
        self.tabs.setEnabled(True)
        self.loading = False
        self.last_state = self.history_state()
        self.saved_states[filename] = deepcopy(self.last_state)
        self.initial_states.setdefault(filename, deepcopy(self.last_state))
        self.break_history_group()
        if filename not in self.saved_histories:
            self.saved_histories[filename] = deepcopy(self.edit_history())
        self.update_dirty()
        self.update_yaml_menu()

    def show_draft(self):
        self.name.setText(self.draft.get("name", ""))
        self.name.setReadOnly(self.source.digest is not None)
        self.code.setText(self.draft.get("code", ""))
        self.example.setText(self.draft.get("command_example", ""))
        self.game_aliases.set_values([[value] for value in self.draft.get("aliases", [])])
        self.fields.blockSignals(True)
        self.fields.clear()
        for key in self.draft.get("fields", {}):
            self.fields.addItem(key)
        self.fields.blockSignals(False)
        self.field_key = None
        self.presentation.clear()
        if self.fields.count():
            self.fields.setCurrentRow(
                next(
                    (
                        index
                        for index in range(self.fields.count())
                        if self.fields.item(index).text() not in {"kill", "clutch"}
                    ),
                    0,
                )
            )
        else:
            self.select_field(None, None)
        self.refresh_order()

    def refresh_order(self):
        keys = [*self.draft.get("fields", {}), "mainline", "rating", "tag"]
        entries = [entry for entry in self.presentation.entries() if entry[0] in keys]
        if not self.presentation.count():
            order = self.draft.get("field_order", self.draft.get("display_order", []))
            order = list(dict.fromkeys([*order, *keys]))
            visible = self.draft.get("review_fields", keys)
            suggested = self.draft.get("suggested_fields", self.draft.get("required_for_export", []))
            entries = [(key, key in self.draft.get("display_order", []),
                        "Suggested" if key in suggested else "Shown" if key in visible else "Hidden")
                       for key in order if key in keys]
        present = {entry[0] for entry in entries}
        entries.extend((key, False, "Shown") for key in keys if key not in present)
        self.presentation.set_entries(entries)
        self.refresh_presentation_previews()

    def select_field(self, item, previous):
        was_loading = self.loading
        if not self.loading and previous is not None:
            try:
                self.capture_field()
            except ValueError as error:
                self.message(str(error), True)
                self.fields.blockSignals(True)
                self.fields.setCurrentItem(previous)
                self.fields.blockSignals(False)
                return
        self.field_key = item.text() if item else None
        self.remove_field_button.setEnabled(self.field_key is not None)
        self.loading = True
        definition = self.draft.get("fields", {}).get(self.field_key, {}) if self.draft else {}
        reserved = self.field_key in {"kill", "clutch"}
        if self.field_key == "kill":
            self.reserved_note.setText(
                translate(
                    "config_editor",
                    "Kill count is a single number entered as XK, such as 3K. "
                    "DFSorter parses and displays the count automatically. "
                    "Its format and aliases cannot be edited.",
                )
            )
        elif self.field_key == "clutch":
            self.reserved_note.setText(
                translate(
                    "config_editor",
                    "Clutch is a single opponent count entered as 1vX, such as 1v4. "
                    "It is available when this game includes the clutch field. "
                    "Its format and aliases cannot be edited.",
                )
            )
        self.field_form.setRowVisible(self.reserved_note, reserved)
        self.field_form.setRowVisible(self.type_row, not reserved)
        self.field_form.setRowVisible(self.multiple, not reserved)
        self.field_type.setCurrentIndex(self.field_type.findData(definition.get("type", "enum")))
        self.multiple.setChecked(bool(definition.get("multiple", False)))
        self.field_type.setEnabled(not reserved and bool(item))
        self.matching_help.setEnabled(not reserved and bool(item))
        self.multiple.setEnabled(not reserved and bool(item))
        self.prefixes.setEnabled(not reserved and bool(item))
        self.values.setEnabled(not reserved and bool(item))
        self.links.setEnabled(not reserved and bool(item))
        self.prefixes.set_values([[value] for value in definition.get("prefixes", [])])
        self.values.set_values(value_rows(definition))
        link_rows = []
        for source, targets in definition.get("links", {}).items():
            for target, value in targets.items():
                for part in value if isinstance(value, list) else [value]:
                    link_rows.append([source, target, part])
        self.links.set_values(link_rows)
        self.update_field_rows()
        self.loading = was_loading
        if not self.loading:
            self.last_state = self.history_state()
            self.break_history_group()
            self.update_dirty()

    def field_type_changed(self):
        self.update_field_rows()
        self.mark_dirty()

    def update_field_rows(self):
        reserved = self.field_key in {"kill", "clutch"}
        self.field_form.setRowVisible(self.prefixes, not reserved)
        self.field_form.setRowVisible(self.values, not reserved)
        freeform = self.field_type.currentData() == "freeform"
        self.field_form.labelForField(self.values).setText(
            translate("config_editor", "Named values")
            if freeform
            else translate("config_editor", "Enum values")
        )
        self.values.hint.setText(
            translate(
                "config_editor",
                "Optional shortcuts accepted without a prefix. Any other text still works with the field prefix.",
            )
            if freeform
            else translate(
                "config_editor",
                "Accepted values, stored with this spelling. Aliases are extra spellings for the same value.",
            )
        )
        self.values.hint.show()
        self.field_form.setRowVisible(self.links, not reserved)

    def capture_field(self, draft=None):
        if draft is None:
            draft = self.draft
        if not self.field_key or self.field_key not in draft.get("fields", {}):
            return
        old = draft["fields"][self.field_key]
        if self.field_key in {"kill", "clutch"}:
            definition = {
                key: value
                for key, value in old.items()
                if key not in {"type", "multiple", "prefixes", "values", "aliases"}
            }
        else:
            definition = {
                key: value
                for key, value in old.items()
                if key not in {"type", "multiple", "prefixes", "values", "aliases"}
            }
            field_type = self.field_type.currentData()
            definition["type"] = field_type
            if self.multiple.isChecked():
                definition["multiple"] = True
            prefixes = [entry[0] for entry in self.prefixes.values() if entry[0]]
            if prefixes:
                definition["prefixes"] = prefixes
            values, aliases, errors = parse_value_rows(self.values.values())
            if errors:
                raise ValueError(next(iter(errors.values())))
            if values or field_type == "enum":
                definition["values"] = values
            if aliases:
                definition["aliases"] = aliases
        links = {}
        for source, target, value in self.links.values():
            if not (source or target or value):
                continue
            if not source or not target or not value:
                raise ValueError(
                    translate(
                        "config_editor",
                        "Each inference link needs a source, target field, and target value",
                    )
                )
            destination = draft["fields"].get(target, {})
            if target in {"kill", "clutch"}:
                try:
                    value = int(value)
                except ValueError as error:
                    raise ValueError(
                        translate("config_editor", "{target} link target must be a number").format(
                            target=target
                        )
                    ) from error
            if destination.get("multiple"):
                links.setdefault(source, {}).setdefault(target, []).append(value)
            elif target in links.setdefault(source, {}):
                raise ValueError(
                    translate("config_editor", "Duplicate scalar link: {source} → {target}").format(
                        source=source, target=target
                    )
                )
            else:
                links[source][target] = value
        if links:
            definition["links"] = links
        else:
            definition.pop("links", None)
        draft["fields"][self.field_key] = definition

    def add_field(self):
        before = self.history_state()
        dialog = AddFieldDialog(self.draft["fields"], self)
        try:
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            key, definition = dialog.field_definition()
        finally:
            dialog.deleteLater()
        if (
            not re.fullmatch(r"[a-z][a-z0-9_]*", key)
            or key in self.draft["fields"]
            or key in GLOBAL_FIELDS
        ):
            self.message(
                translate(
                    "config_editor", "Enter a unique lowercase field key that is not reserved."
                ),
                True,
            )
            return
        try:
            self.capture_field()
        except ValueError as error:
            self.message(str(error), True)
            return
        if key == "weapon":
            definition["prefixes"] = ["wpn"]
        self.draft["fields"][key] = definition
        self.fields.addItem(key)
        self.fields.setCurrentRow(self.fields.count() - 1)
        self.refresh_order()
        self.last_state = before
        self.mark_dirty()

    def remove_field(self):
        before = self.history_state()
        key = self.field_key
        if not key:
            return
        self.field_key = None
        del self.draft["fields"][key]
        for definition in self.draft["fields"].values():
            links = definition.get("links", {})
            for source_value in list(links):
                links[source_value].pop(key, None)
                if not links[source_value]:
                    del links[source_value]
            if not links:
                definition.pop("links", None)
        self.fields.takeItem(self.fields.currentRow())
        self.refresh_order()
        self.last_state = before
        self.mark_dirty()

    def move_order(self, offset):
        self.presentation.move_selected(offset)

    def collect(self):
        draft = deepcopy(self.draft)
        self.capture_field(draft)
        for field, definition in draft["fields"].items():
            if field == self.field_key or field in {"kill", "clutch"} or "aliases" not in definition:
                continue
            _, aliases, errors = parse_value_rows(value_rows(definition))
            if errors:
                raise ValueError(f"{field}: {next(iter(errors.values()))}")
            if aliases:
                definition["aliases"] = aliases
            else:
                del definition["aliases"]
        draft["name"] = self.name.text().strip()
        draft["code"] = self.code.text().strip()
        draft["command_example"] = self.example.text()
        draft["aliases"] = [entry[0] for entry in self.game_aliases.values() if entry[0]]
        entries = self.presentation.entries()
        draft["field_order"] = [key for key, _, _ in entries]
        draft["display_order"] = [key for key, included, _ in entries if included]
        draft["review_fields"] = [key for key, _, review in entries if review != "Hidden"]
        draft["suggested_fields"] = [key for key, _, review in entries if review == "Suggested"]
        draft.pop("required_for_export", None)
        return draft

    def impact(self, draft):
        if self.source.digest is None or not isinstance(self.source.document, dict):
            return ""
        original = self.source.draft()
        old_fields = original.get("fields", {})
        new_fields = draft.get("fields", {})
        affected = []
        clips = [
            clip for clip in self.window.catalogue.clips() if clip["game"] == original.get("name")
        ]
        for key in set(old_fields) - set(new_fields):
            count = sum(clip["metadata"].get(key) not in (None, "", []) for clip in clips)
            if count:
                affected.append(
                    translate("config_editor", "Field {key}: {count} clips").format(
                        key=key, count=count
                    )
                )
        for key in set(old_fields) & set(new_fields):
            removed = set(old_fields[key].get("values", [])) - set(
                new_fields[key].get("values", [])
            )
            for value in sorted(removed):
                count = sum(
                    value
                    in (
                        clip["metadata"].get(key)
                        if isinstance(clip["metadata"].get(key), list)
                        else [clip["metadata"].get(key)]
                    )
                    for clip in clips
                )
                if count:
                    affected.append(
                        translate("config_editor", "{key} = {value}: {count} clips").format(
                            key=key, value=value, count=count
                        )
                    )
        return "\n".join(affected)

    def save(self):
        if self.window.lite or self.source is None:
            return False
        try:
            self.commit_table_edit()
            self.break_history_group()
            self.validate_draft()
            if self.validation_message.text():
                raise ValueError(self.validation_message.text())
            tab = self.tabs.currentIndex()
            field_key = self.field_key
            if tab == 3:
                self.source.save(None, self.directory, raw_text=self.recovery.toPlainText())
            else:
                draft = self.collect()
                if self.source.digest is not None and draft["name"] != self.source.document.get(
                    "name"
                ):
                    raise ValueError(
                        translate(
                            "config_editor", "Canonical names of existing games cannot be changed"
                        )
                    )
                usage = self.impact(draft)
                if usage:
                    response = QMessageBox.warning(
                        self,
                        translate("config_editor", "Schema change"),
                        translate(
                            "config_editor",
                            "Existing clip metadata remains stored, but these values may no longer be "
                            "accepted or shown:\n\n{affected}\n\nSave the configuration?",
                        ).format(affected=usage),
                        QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Cancel,
                        QMessageBox.StandardButton.Cancel,
                    )
                    if response != QMessageBox.StandardButton.Save:
                        return False
                self.source.save(draft, self.directory)
            filename = self.source.path.name
            self.dirty = False
            if self.promoting_game_id:
                self.window.reload_configs(
                    saved_source=self.source, promoting_game=(self.promoting_game_id, draft["name"]),
                )
            else:
                self.window.reload_configs(saved_source=self.source)
            self.refresh_files(select=filename)
            if tab != 3:
                if field_key is not None:
                    items = self.fields.findItems(field_key, Qt.MatchFlag.MatchExactly)
                    if items:
                        self.fields.setCurrentItem(items[0])
                self.tabs.setCurrentIndex(tab)
                self.last_state = self.history_state()
            self.show_disk_update()
            history = self.histories.get(filename)
            if history is not None:
                if operation := history.pending():
                    operation.after = deepcopy(self.last_state)
                self.saved_histories[filename] = deepcopy(history)
            self.save_button.setText(translate("config_editor", "Saved"))
            self.save_button.setIcon(success_check_icon(16))
            role(self.save_button, "completed")
            return True
        except Exception as error:
            self.message(str(error), True)
            return False

    def revert(self):
        self.commit_table_edit()
        if self.source is None or not self.revert_button.isEnabled():
            return
        if not self.revert_armed:
            self.revert_armed = True
            self.revert_button.setText(translate("config_editor", "Confirm revert"))
            role(self.revert_button, "danger")
            return
        before = self.history_state()
        self.restore_state(self.initial_states[self.source.path.name])
        self.edit_history().record(before, self.last_state)
        self.window.update_history_controls()
        self.message(
            translate(
                "config_editor", "Initial configuration restored as a draft. Save to apply it."
            )
        )

    def reload_saved(self):
        self.cancel_revert()
        if self.source is None:
            return
        filename = self.source.path.name
        self.histories[filename] = deepcopy(self.saved_histories.get(filename, EditHistory()))
        new_draft = self.source.digest is None
        if new_draft:
            promoting = self.promoting_game_id
            self.promoting_game_id = None
            for states in (self.histories, self.saved_histories, self.initial_states, self.saved_states):
                states.pop(filename, None)
        self.dirty = False
        if self.window.check_external_game_configs():
            return
        if new_draft:
            game = next((game for game in self.window.registry.games.values()
                         if game.game_id == promoting), None)
            self.refresh_files(game_name=game.name if game else None)
        else:
            self.load_game(self.source.path.name)

    def reload(self):
        registry = self.window.registry
        if not self.confirm_discard():
            return
        if registry is not self.window.registry:
            return  # Discard already picked up the external change.
        self.window.reload_configs()
        self.refresh_after_external_reload()

    def new_game(self, identity=None):
        if self.window.lite or not self.confirm_discard():
            return
        dialog = NewGameDialog(
            self.directory, self, identity=identity, validate_identity=self.validate_game_identity,
        )
        try:
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            path, draft = dialog.candidate()
        except ValueError as error:
            self.message(str(error), True)
            return
        finally:
            dialog.deleteLater()
        name, code = draft["name"], draft["code"]
        self.promoting_game_id = identity["game_id"] if identity else None
        self.content.setCurrentWidget(self.fields_editor)
        self.loading = True
        self.source = GameFile(path)
        self.games.blockSignals(True)
        if identity:
            current = self.games.currentItem()
            if current and current.data(GAME_IDENTITY_ROLE) == identity:
                self.games.takeItem(self.games.row(current))
        item = QListWidgetItem(name)
        item.setData(Qt.ItemDataRole.UserRole, path.name)
        item.setData(
            GAME_SUMMARY_ROLE, translate("config_editor", "{code} · 0 fields").format(code=code)
        )
        item.setData(GAME_SIZE_ROLE, translate("config_editor", "Unsaved"))
        item.setToolTip(
            translate("config_editor", "{name}\n{code} · 0 fields · Unsaved").format(
                name=name, code=code
            )
        )
        self.insert_game_item(item)
        self.games.setCurrentItem(item)
        self.games.blockSignals(False)
        self.game_search.clear()
        self.games.scrollToItem(item)
        self.draft = draft
        self.show_draft()
        for index in range(3):
            self.tabs.setTabEnabled(index, True)
        self.tabs.setTabEnabled(3, False)
        self.tabs.setTabVisible(3, False)
        self.tabs.setCurrentIndex(0)
        self.tabs.setEnabled(True)
        self.loading = False
        filename = self.source.path.name
        self.last_state = self.history_state()
        self.histories[filename] = EditHistory()
        self.initial_states[filename] = deepcopy(self.last_state)
        self.saved_states[filename] = deepcopy(self.last_state)
        self.update_dirty()
        self.update_yaml_menu()
        self.message(
            translate("config_editor", "New game draft. Save to create the configuration file.")
        )
