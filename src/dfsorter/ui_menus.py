from collections.abc import Mapping

from PySide6.QtCore import QCoreApplication, QRect, Qt, Signal
from PySide6.QtGui import QAction, QActionGroup, QColor, QPainter
from PySide6.QtWidgets import QMenu, QPushButton, QStyleOptionMenuItem

from .theme import SIZES, current_colors
from .widgets import icon

translate = QCoreApplication.translate


class CheckMenu(QMenu):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setProperty("checkMenu", True)

    def mouseReleaseEvent(self, event):
        action = self.activeAction()
        if action is not None and action.isCheckable() and action.isEnabled():
            action.trigger()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        gap = SIZES["menu_gap"]
        check_size = SIZES["menu_check"]
        check_column = SIZES["menu_check_column"]
        colors = current_colors(self)
        for action in self.actions():
            if not action.isCheckable() or not action.isVisible():
                continue
            rect = self.actionGeometry(action)
            option = QStyleOptionMenuItem()
            self.initStyleOption(option, action)
            # Keep native action geometry and interaction, but draw an explicit
            # check column instead of combining Qt's gutter with stylesheet padding.
            selected = action == self.activeAction() and action.isEnabled()
            painter.fillRect(rect, QColor(colors["accent_selection" if selected else "surface_panel"]))
            text_color = colors["text_primary" if action.isEnabled() else "text_disabled"]
            if action.isChecked():
                icon("check", text_color, size=check_size).paint(
                    painter, QRect(rect.left() + (check_column - check_size) // 2,
                                   rect.center().y() - check_size // 2 + SIZES["menu_icon_y_offset"],
                                   check_size, check_size)
                )
            label_rect = rect.adjusted(check_column + gap, 0, -self.trailing_inset(), 0)
            painter.setFont(option.font)
            painter.setPen(QColor(text_color))
            label = option.fontMetrics.elidedText(action.text(), Qt.TextElideMode.ElideRight,
                                                 max(0, label_rect.width()))
            painter.drawText(label_rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                             label)
            self.paint_action_decoration(painter, action, rect)

    def trailing_inset(self):
        return SIZES["menu_gap"]

    def paint_action_decoration(self, painter, action, rect):
        pass


class ProjectMembershipMenu(CheckMenu):
    collectionRequested = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.collection_changes_enabled = True
        self.setObjectName("projectMembershipMenu")
        self.setToolTipsVisible(True)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.RightButton:
            action = self.actionAt(event.position().toPoint())
            if self.collection_changes_enabled and action and action.isEnabled() and action.data():
                self.collectionRequested.emit(action.data())
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Menu:
            action = self.activeAction()
            if self.collection_changes_enabled and action and action.isEnabled() and action.data():
                self.collectionRequested.emit(action.data())
            event.accept()
            return
        super().keyPressEvent(event)

    def trailing_inset(self):
        return SIZES["icon_md"] + 2 * SIZES["menu_gap"]

    def paint_action_decoration(self, painter, action, rect):
        size = SIZES["icon_md"]
        gap = SIZES["menu_gap"]
        divider = rect.left() + SIZES["menu_check_column"]
        colors = current_colors(self)
        painter.setPen(QColor(colors["border_subtle"]))
        painter.drawLine(divider, rect.top(), divider, rect.bottom())
        if action.property("autoCollection"):
            color = colors["accent_default" if self.collection_changes_enabled else "text_disabled"]
            icon("refresh-cw", color, size=size).paint(
                painter, QRect(rect.right() + 1 - size - gap,
                               rect.center().y() - size // 2 + SIZES["menu_cycle_y_offset"],
                               size, size)
            )


class ChoiceFilterButton(QPushButton):
    selectionChanged = Signal()
    labelChanged = Signal()

    def __init__(self, label, options, selected):
        super().__init__()
        self.label = label
        self.setAccessibleName(translate("ui_menus", "{label} filter").format(label=label))
        menu = CheckMenu(self)
        self.choices = QActionGroup(menu)
        self.choices.setExclusive(True)
        options = options if isinstance(options, Mapping) else {option: option for option in options}
        for option, text in options.items():
            action = menu.addAction(text)
            action.setData(option)
            action.setCheckable(True)
            self.choices.addAction(action)
            action.setChecked(option == selected)
        self.choices.triggered.connect(self._choose)
        self.setMenu(menu)
        self._update_text()

    @property
    def selected(self):
        return self.choices.checkedAction().data()

    def _update_text(self):
        text = translate("ui_menus", "{label}: {selected}").format(
            label=self.label, selected=self.choices.checkedAction().text()
        )
        if text != self.text():
            self.setText(text)
            self.labelChanged.emit()

    def _choose(self, _action):
        self._update_text()
        self.menu().hide()
        self.selectionChanged.emit()


class FilterMenuButton(QPushButton):
    selectionChanged = Signal()
    labelChanged = Signal()

    def __init__(self, label, all_label, options=(), selected=None, empty_text=None, *, summarize_verdicts=False):
        super().__init__(label)
        self.label = label
        self.all_label = all_label
        self.summarize_verdicts = summarize_verdicts or label == "Clips"
        self.empty_text = empty_text
        self._all_selected = selected is None or not selected
        self._selected = set(selected or ())
        self._options = []
        self._option_actions = {}
        self._menu = CheckMenu(self)
        self.setMenu(self._menu)
        self.setAccessibleName(translate("ui_menus", "{label} filter").format(label=label))
        self._all_action = self._menu.addAction(all_label)
        self._all_action.setCheckable(True)
        self._all_action.triggered.connect(self._toggle_all)
        self._separator = QAction(self._menu)
        self._separator.setSeparator(True)
        self._empty_action = QAction(empty_text or "", self._menu)
        self._empty_action.setEnabled(False)
        self.set_options(options)

    def set_options(self, options):
        options = list(options)
        changed = options != self._options
        self._options = options
        values = {value for _label, value in options}
        self._selected.intersection_update(values)
        if not self._selected:
            self._all_selected = True
        if changed or len(self._menu.actions()) == 1:
            for value in self._option_actions.keys() - values:
                action = self._option_actions.pop(value)
                self._menu.removeAction(action)
                action.deleteLater()
            desired = [self._all_action]
            if options or self.empty_text:
                desired.append(self._separator)
            for label, value in options:
                action = self._option_actions.get(value)
                if action is None:
                    action = QAction(self._menu)
                    action.setCheckable(True)
                    action.triggered.connect(
                        lambda checked=False, value=value: self._toggle_value(value, checked)
                    )
                    self._option_actions[value] = action
                action.setText(label)
                desired.append(action)
            if not options and self.empty_text:
                desired.append(self._empty_action)
            for action in self._menu.actions():
                if action not in desired:
                    self._menu.removeAction(action)
            for index, action in enumerate(desired):
                current = self._menu.actions()
                if index >= len(current) or current[index] is not action:
                    before = current[index] if index < len(current) else None
                    self._menu.insertAction(before, action)
        self._update_selection()

    def selected_values(self):
        if self._all_selected:
            return {value for _label, value in self._options}
        return set(self._selected)

    def set_selected_values(self, selected):
        values = {value for _label, value in self._options}
        self._selected = set(selected).intersection(values)
        self._all_selected = not self._selected
        self._update_selection()
        self.selectionChanged.emit()

    def all_selected(self):
        return self._all_selected

    def _update_selection(self):
        selected = self.selected_values()
        old_text = self.text()
        if self.summarize_verdicts:
            choices = (
                translate("ui_menus", "all") if self._all_selected
                else translate("ui_menus", ", ").join(
                    label.lower() for label, value in self._options if value in selected
                )
            )
            self.setText(translate("ui_menus", "Clips: {choices}").format(choices=choices))
        else:
            self.setText(translate("ui_menus", "{label} ({count})").format(label=self.label, count=len(selected)))
        self.setMinimumWidth(self.sizeHint().width())
        if self.text() != old_text:
            self.labelChanged.emit()
        self._all_action.setChecked(self._all_selected)
        for value, action in self._option_actions.items():
            action.setChecked(not self._all_selected and value in self._selected)

    def _toggle_all(self, checked):
        changed = not self._all_selected
        self._all_selected = True
        self._selected.clear()
        self._update_selection()
        if changed:
            self.selectionChanged.emit()

    def _toggle_value(self, value, checked):
        if checked:
            self._selected.add(value)
        else:
            self._selected.discard(value)
        self._all_selected = not self._selected
        self._update_selection()
        self.selectionChanged.emit()
