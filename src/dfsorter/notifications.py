"""Notifications collected during the current application run."""

import re
import sqlite3
import subprocess
import sys
from collections import deque
from contextlib import suppress
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QObject, QPoint, QRect, QSize, Qt, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QFont, QPainter
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
    QWidgetAction,
)

from .theme import SIZES, role, widget_colors
from .widgets import icon, set_icon

translate = QCoreApplication.translate
MENU_WIDTH = 370
FFPROBE_PREFIX = re.compile(r"^\[[^\[\]]+ @ (?:0x)?[0-9a-f]+\]\s*", re.IGNORECASE)


def _file_problem_reason(error, path):
    path_only = {path, f'"{path}"', f"'{path}'"}
    for line in error.splitlines():
        reason = FFPROBE_PREFIX.sub("", line.strip()).strip()
        if reason and reason.removesuffix(":") not in path_only:
            return reason
    return ""


@dataclass
class Problem:
    title: str
    reason: str
    path: str | None
    signature: object
    time: datetime
    seen: bool
    folder_id: str | None = None


class Notifications(QObject):
    changed = Signal()

    def __init__(self, parent=None, store=None):
        super().__init__(parent)
        self.problems = {}
        self.messages = deque(maxlen=50)
        self._seen = set()
        self._store = store
        self._dismissed = store.dismissed_problems() if store is not None else {}
        self._folder_keys = {}

    @property
    def unseen_count(self):
        return sum(not problem.seen for problem in self.problems.values())

    def _report(self, key, title, reason, path, signature, folder_id=None):
        signature = (title, reason) if signature is None else signature
        if key in self._dismissed:
            if self._dismissed[key] == signature:
                return False
            del self._dismissed[key]
            if self._store is not None:
                with suppress(sqlite3.Error, OSError):
                    self._store.forget_dismissed_problems((key,))
        self.problems[key] = Problem(
            title, reason, path, signature, datetime.now(), key in self._seen, folder_id
        )
        return True

    def report(self, key, title, reason="", path=None, signature=None):
        if self._report(key, title, reason, path, signature):
            self.changed.emit()

    def resolve(self, key):
        if self.problems.pop(key, None) is not None:
            self.changed.emit()

    def replace_file_problems(self, folder_ids, problems):
        replacements = {folder_id: set() for folder_id in folder_ids}
        changed = False
        for problem in problems:
            path = problem["path"]
            key = f"file:{path}"
            replacements[problem["folder_id"]].add(key)
            reason = _file_problem_reason(problem["error"], path)
            changed |= self._report(
                key, Path(path).name, reason, path, (problem["size"], problem["mtime_ns"]),
                problem["folder_id"],
            )
        stale = set().union(*(self._folder_keys.get(i, ()) for i in replacements))
        self._folder_keys.update(replacements)
        for key in stale.difference(*self._folder_keys.values()):
            changed |= self.problems.pop(key, None) is not None
        if self._store is not None:
            for folder_id in replacements:
                with suppress(sqlite3.Error, OSError):
                    self.clear_dismissals(self._store.prune_dismissed_files(folder_id))
        if changed:
            self.changed.emit()

    def clear_dismissals(self, keys):
        for key in keys:
            self._dismissed.pop(key, None)

    def mark_seen(self):
        if self.unseen_count:
            self._seen.update(self.problems)
            for problem in self.problems.values():
                problem.seen = True
            self.changed.emit()

    def dismiss(self, key):
        if (problem := self.problems.pop(key, None)) is not None:
            self._dismissed[key] = problem.signature
            if self._store is not None:
                with suppress(sqlite3.Error, OSError):
                    self._store.save_dismissed_problem(key, problem.signature, problem.folder_id)
            self.changed.emit()

    def message(self, text):
        self.messages.appendleft((datetime.now(), text))
        self.changed.emit()

    def clear_messages(self):
        if self.messages:
            self.messages.clear()
            self.changed.emit()


class NotificationButton(QToolButton):
    def __init__(self, notifications, parent):
        super().__init__(parent)
        self.notifications = notifications
        self.setObjectName("notificationsButton")
        self.setFixedSize(26, 26)
        self.setIconSize(QSize(SIZES["icon_md"], SIZES["icon_md"]))
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        self.setProperty("navUtilityStyle", "ghost")
        self.setProperty("navUtility", True)
        set_icon(self, "bell", y_offset=-1)
        self.menu_view = NotificationsMenu(notifications, self)
        self.clicked.connect(self.open_menu)
        notifications.changed.connect(self.update_label)
        self.update_label()

    def open_menu(self):
        self.menu_view.prepare_to_open()
        width = self.menu_view.sizeHint().width()
        self.menu_view.popup(self.mapToGlobal(QPoint(self.width() - width, self.height())))

    @property
    def badge_text(self):
        count = self.notifications.unseen_count
        if count > 9:
            return "9+"
        return str(count) if count else ""

    def update_label(self):
        count = self.notifications.unseen_count
        if count == 1:
            label = translate("notifications", "Notifications · 1 problem")
        elif count:
            label = translate("notifications", "Notifications · {count} problems").format(
                count=count
            )
        else:
            label = translate("notifications", "Notifications")
        self.setToolTip(label)
        self.setAccessibleName(label)
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        if not (text := self.badge_text):
            return
        colors = widget_colors(self)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        badge = QRect(self.width() - 16, 0, 16, 16)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(colors["status_warning"]))
        painter.drawEllipse(badge)
        painter.setPen(QColor(colors["text_inverse"]))
        font = self.font()
        font.setPixelSize(10)
        font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font)
        painter.drawText(badge, Qt.AlignmentFlag.AlignCenter, text)
        painter.end()


class ElidedLabel(QLabel):
    def __init__(self, text, object_name):
        super().__init__()
        self.full_text = text
        self.setObjectName(object_name)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setToolTip(text)
        self.setAccessibleName(text)
        self.setText(text)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.setText(self.fontMetrics().elidedText(
            self.full_text, Qt.TextElideMode.ElideRight, self.contentsRect().width()
        ))


class NotificationsMenu(QMenu):
    def __init__(self, notifications, button):
        super().__init__(button)
        self.notifications = notifications
        self.setObjectName("notificationsMenu")

        header = QWidget(self)
        header.setFixedWidth(MENU_WIDTH)
        heading_row = QHBoxLayout(header)
        heading_row.setContentsMargins(10, 5, 10, 5)
        heading = QLabel(translate("notifications", "Notifications"))
        role(heading, "paneHeading")
        heading_row.addWidget(heading, 1)
        close = QToolButton(header)
        label = translate("notifications", "Close Notifications")
        close.setToolTip(label)
        close.setAccessibleName(label)
        close.setFixedSize(24, 24)
        set_icon(close, "x", size=16)
        close.clicked.connect(self.hide)
        heading_row.addWidget(close)
        header_action = QWidgetAction(self)
        header_action.setDefaultWidget(header)
        self.addAction(header_action)

        self.scroll = QScrollArea(self)
        self.scroll.setFixedWidth(MENU_WIDTH)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body_action = QWidgetAction(self)
        body_action.setDefaultWidget(self.scroll)
        self.addAction(body_action)
        notifications.changed.connect(self._update_open_menu)
        self._rebuild()

    def prepare_to_open(self):
        self.notifications.mark_seen()
        self._rebuild()
        self.scroll.verticalScrollBar().setValue(0)

    def _update_open_menu(self):
        if self.isVisible():
            self._rebuild()

    def _rebuild(self):
        position = self.scroll.verticalScrollBar().value()
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(8, 5, 8, 8)
        layout.setSpacing(6)
        if self.notifications.problems:
            self._section(layout, translate("notifications", "Problems"))
            for key, problem in self.notifications.problems.items():
                layout.addWidget(self._problem_card(key, problem))
        if self.notifications.messages:
            self._section(layout, translate("notifications", "Messages"), clear=True)
            for time, text in self.notifications.messages:
                row = QHBoxLayout()
                row.setAlignment(Qt.AlignmentFlag.AlignTop)
                timestamp = QLabel(time.strftime("%H:%M"))
                role(timestamp, "secondary")
                row.addWidget(timestamp, 0, Qt.AlignmentFlag.AlignTop)
                message = QLabel(text)
                message.setTextFormat(Qt.TextFormat.PlainText)
                message.setWordWrap(True)
                row.addWidget(message, 1)
                layout.addLayout(row)
        if not self.notifications.problems and not self.notifications.messages:
            body.setMinimumHeight(156)
            layout.addStretch()
            glyph = QLabel()
            colors = widget_colors(self.parentWidget())
            glyph.setPixmap(icon("inbox", colors["text_muted"], size=20).pixmap(20, 20))
            layout.addWidget(glyph, 0, Qt.AlignmentFlag.AlignHCenter)
            empty = QLabel(translate("notifications", "No notifications"))
            role(empty, "paneHeading")
            layout.addWidget(empty, 0, Qt.AlignmentFlag.AlignHCenter)
            layout.addStretch()

        old_body = self.scroll.takeWidget()
        if old_body is not None:
            old_body.deleteLater()
        self.scroll.setWidget(body)
        screen = self.parentWidget().screen()
        height = min(480, screen.availableGeometry().height() - 100)
        body.ensurePolished()
        width = MENU_WIDTH - self.scroll.verticalScrollBar().sizeHint().width()
        content_height = max(body.minimumHeight(), layout.sizeHint().height(),
                             layout.totalHeightForWidth(width))
        self.scroll.setFixedHeight(min(height, content_height))
        self.scroll.verticalScrollBar().setValue(position)

    def _section(self, layout, title, *, clear=False):
        row = QHBoxLayout()
        heading = QLabel(title)
        role(heading, "paneHeading")
        row.addWidget(heading, 1)
        if clear:
            button = QPushButton(translate("notifications", "Clear"))
            button.clicked.connect(self.notifications.clear_messages)
            row.addWidget(button)
        layout.addLayout(row)

    def _problem_card(self, key, problem):
        card = QWidget()
        card.setObjectName("outputJobCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(10, 9, 10, 9)
        layout.setSpacing(6)
        top = QHBoxLayout()
        dot = QLabel("●")
        dot.setObjectName("notificationWarningDot")
        role(dot, "warning")
        top.addWidget(dot)
        top.addWidget(ElidedLabel(problem.title, "outputJobTitle"), 1)
        layout.addLayout(top)
        if problem.reason:
            layout.addWidget(ElidedLabel(problem.reason, "outputJobSubtitle"))

        actions = QHBoxLayout()
        actions.addStretch()
        if problem.path:
            reveal = QPushButton(translate("notifications", "Show in folder"))
            reveal.clicked.connect(lambda: self._reveal(problem.path))
            actions.addWidget(reveal)
        dismiss = QPushButton(translate("notifications", "Dismiss"))
        dismiss.clicked.connect(lambda: self.notifications.dismiss(key))
        actions.addWidget(dismiss)
        layout.addLayout(actions)
        return card

    def _reveal(self, source):
        path = Path(source)
        try:
            if sys.platform == "win32" and path.is_file():
                subprocess.Popen(["explorer.exe", "/select,", str(path)])
            elif not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent))):
                raise OSError(translate("notifications", "Could not open folder: {path}").format(
                    path=path.parent
                ))
        except OSError as error:
            QMessageBox.warning(
                self.parentWidget().window(), translate("notifications", "Show in folder"), str(error)
            )
