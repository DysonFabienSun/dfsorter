from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtCore import QCoreApplication, QEvent, QPoint, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygon
from PySide6.QtWidgets import QApplication, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from .theme import RADII, font, role, widget_colors
from .widgets import button

translate = QCoreApplication.translate
RADIUS = RADII["structural"]
DIM = QColor(0, 0, 0, 150)
CARD_INSET = 16


def card_path(rect):
    path = QPainterPath()
    path.addRoundedRect(QRectF(rect), RADIUS, RADIUS)
    return path


def card_edge(colors):
    edge = QColor(colors["panel_edge"])
    edge.setAlpha(30)
    return edge


class OnboardingCard(QWidget):
    def __init__(self, parent, *, header_height=0):
        super().__init__(parent)
        self.header_height = header_height

    def paintEvent(self, event):
        colors = widget_colors(self)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = card_path(rect)
        painter.fillPath(path, QColor(colors["surface_panel"]))
        if self.header_height:
            painter.save()
            painter.setClipPath(path)
            painter.fillRect(0, 0, self.width(), self.header_height + 1,
                             QColor(colors["surface_panel_header"]))
            painter.restore()
        painter.strokePath(path, QPen(card_edge(colors), 1))
        painter.fillRect(1, 1, 12, 2, QColor(colors["accent_default"]))
        painter.fillRect(self.width() - 13, self.height() - 3, 12, 2, QColor(colors["accent_default"]))


def card_label(text, size="md", *, weight="regular", style=None, wrap=False):
    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setProperty("onboardingText", True)
    label.setFont(font(size, weight, QApplication.font()))
    label.setWordWrap(wrap)
    if style:
        role(label, style)
    return label


def text_button(text, callback, *, link=False):
    control = button(text, callback)
    control.setProperty("onboardingText", True)
    if link:
        role(control, "link")
    return control


def mark_tour_seen(window, mode):
    window.settings[f"tour_{mode}_seen"] = True
    window.save_settings()


@dataclass(frozen=True)
class TourStep:
    page: str
    target: Callable[[], QWidget | None]
    title: str
    body: str


TOUR_MARGIN = 12
POINTER_SIZE = 8
TARGET_GAP = 16


def callout_placement(bounds, hole, size):
    available = bounds.adjusted(TOUR_MARGIN, TOUR_MARGIN, -TOUR_MARGIN, -TOUR_MARGIN)
    width, height = size.width(), size.height()
    center = hole.center()
    x = max(available.left(), min(center.x() - width // 2, available.right() - width + 1))
    y = max(available.top(), min(center.y() - height // 2, available.bottom() - height + 1))
    candidates = (
        ("right", QRect(hole.right() + TARGET_GAP, y, width, height)),
        ("above", QRect(x, hole.top() - TARGET_GAP - height, width, height)),
        ("below", QRect(x, hole.bottom() + TARGET_GAP, width, height)),
        ("left", QRect(hole.left() - TARGET_GAP - width, y, width, height)),
    )
    for side, rect in candidates:
        if available.contains(rect):
            return side, rect

    # A large target can leave less room than the card needs on every side.
    # Use the side with the most clearance and keep the entire card readable.
    gaps = (
        available.right() - hole.right(), hole.top() - available.top(),
        available.bottom() - hole.bottom(), hole.left() - available.left(),
    )
    side, rect = candidates[max(range(len(gaps)), key=gaps.__getitem__)]
    rect.moveTo(
        max(available.left(), min(rect.x(), available.right() - width + 1)),
        max(available.top(), min(rect.y(), available.bottom() - height + 1)),
    )
    return side, rect


def callout_pointer(side, card, target):
    if side in ("above", "below"):
        x = max(card.left() + 12, min(target.x(), card.right() - 12))
        y = card.bottom() if side == "above" else card.top()
        tip = y + POINTER_SIZE if side == "above" else y - POINTER_SIZE
        return QPolygon([QPoint(x - 8, y), QPoint(x, tip), QPoint(x + 8, y)])
    x = card.left() if side == "right" else card.right()
    y = max(card.top() + 12, min(target.y(), card.bottom() - 12))
    tip = x - POINTER_SIZE if side == "right" else x + POINTER_SIZE
    return QPolygon([QPoint(x, y - 8), QPoint(tip, y), QPoint(x, y + 8)])


class TourOverlay(QWidget):
    """Guide navigation while reserving the window's input for the callout."""

    def __init__(self, window, steps, *, mode, end_page):
        super().__init__(window)
        self.host = window
        self.steps = steps
        self.mode = mode
        self.end_page = end_page
        self.index = -1
        self.direction = 1
        self.target = None
        self.hole = QRect()
        self.pointer = QPolygon()
        self.active = False
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)

        self.card = OnboardingCard(self, header_height=32)
        layout = QVBoxLayout(self.card)
        layout.setContentsMargins(1, 1, 1, 1)
        layout.setSpacing(0)
        header = QWidget()
        role(header, "onboardingHeader")
        header.setFixedHeight(self.card.header_height)
        header_row = QHBoxLayout(header)
        header_row.setContentsMargins(15, 0, 15, 0)
        self.title = card_label("", "base", weight="semibold")
        self.count = card_label("", "sm", style="secondary")
        header_row.addWidget(self.title, 1)
        header_row.addWidget(self.count)
        layout.addWidget(header)

        content = QVBoxLayout()
        content.setContentsMargins(15, 10, 15, 15)
        content.setSpacing(12)
        self.body = card_label("", style="onboardingBody", wrap=True)
        content.addWidget(self.body)
        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.skip = text_button(translate("onboarding", "Skip tour"), self.finish)
        self.back = button(translate("onboarding", "Back"), lambda: self.advance(-1))
        self.next = button("", lambda: self.advance(1))
        role(self.next, "primary")
        self.back.setMinimumWidth(72)
        self.back.setEnabled(False)
        self.next.setMinimumWidth(84)
        actions.addWidget(self.skip)
        actions.addStretch()
        actions.addWidget(self.back)
        actions.addWidget(self.next)
        content.addLayout(actions)
        layout.addLayout(content)

        self.refresh = QTimer(self)
        self.refresh.setSingleShot(True)
        self.refresh.timeout.connect(self.update_target)
        if hasattr(window, "panel_changed"):
            window.panel_changed.connect(self.schedule_refresh)

    def schedule_refresh(self):
        if self.active:
            self.refresh.start(0)

    def start(self):
        self.active = True
        self.setGeometry(self.host.rect())
        self.show()
        QApplication.instance().installEventFilter(self)
        self.raise_()
        self.setFocus()
        self.advance(1)

    def advance(self, direction):
        if not self.active:
            return
        self.direction = direction
        index = self.index + direction
        if index < 0:
            return
        if index >= len(self.steps):
            self.finish()
            return
        self.index = index
        step = self.steps[index]
        self.target = None
        self.host.navigate_panel(step.page)
        self.schedule_refresh()

    def update_target(self):
        if not self.active:
            return
        step = self.steps[self.index]
        pending = getattr(self.host, "pending_page", None)
        if pending is not None and pending["name"] == step.page:
            return
        target = step.target()
        if target is None or not target.isVisible() or target.size().isEmpty():
            if self.direction < 0 and self.index == 0:
                self.advance(1)
            else:
                self.advance(self.direction)
            return
        if target is not self.target:
            self.target = target
            self.title.setText(step.title)
            self.body.setText(step.body)
            self.count.setText(f"{self.index + 1} / {len(self.steps)}")
            self.back.setEnabled(self.index > 0)
            self.next.setText(
                translate("onboarding", "Done") if self.index == len(self.steps) - 1
                else translate("onboarding", "Next")
            )
        self.setGeometry(self.host.rect())
        self.hole = QRect(self.mapFromGlobal(target.mapToGlobal(QPoint())), target.size())
        self.hole.adjust(-4, -4, 4, 4)
        self.card.setFixedWidth(min(400, self.width() - 2 * TOUR_MARGIN))
        self.card.layout().activate()
        self.card.setFixedHeight(self.card.layout().totalHeightForWidth(self.card.width()))
        side, geometry = callout_placement(self.rect(), self.hole, self.card.size())
        self.card.setGeometry(geometry)
        self.pointer = callout_pointer(side, geometry, self.hole.center())
        self.raise_()
        self.update()

    def finish(self):
        if not self.active:
            return
        self.active = False
        QApplication.instance().removeEventFilter(self)
        self.hide()
        mark_tour_seen(self.host, self.mode)
        self.host.navigate_panel(self.end_page)
        self.deleteLater()

    def eventFilter(self, watched, event):
        if not self.active or not isinstance(watched, QWidget) or watched.window() is not self.host:
            return False
        kind = event.type()
        inside = watched is self or self.isAncestorOf(watched)
        if kind == QEvent.Type.ShortcutOverride:
            event.accept()
            return True
        if kind == QEvent.Type.KeyPress:
            key = event.key()
            if key == Qt.Key.Key_Escape:
                self.finish()
            elif key in (Qt.Key.Key_Enter, Qt.Key.Key_Return, Qt.Key.Key_Right):
                self.advance(1)
            elif key == Qt.Key.Key_Left:
                self.advance(-1)
            elif key in (Qt.Key.Key_Tab, Qt.Key.Key_Backtab):
                actions = [control for control in (self.skip, self.back, self.next) if control.isEnabled()]
                focus = QApplication.focusWidget()
                delta = -1 if key == Qt.Key.Key_Backtab else 1
                index = actions.index(focus) if focus in actions else 0 if delta < 0 else -1
                actions[(index + delta) % len(actions)].setFocus()
            else:
                return not inside
            return True
        if not inside and kind in (
            QEvent.Type.Resize, QEvent.Type.Move, QEvent.Type.Show, QEvent.Type.Hide,
            QEvent.Type.LayoutRequest,
        ):
            self.schedule_refresh()
        return not inside and kind in (
            QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease,
            QEvent.Type.MouseButtonDblClick, QEvent.Type.Wheel, QEvent.Type.ContextMenu,
            QEvent.Type.KeyRelease, QEvent.Type.Shortcut,
        )

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        dim = QPainterPath()
        dim.addRect(QRectF(self.rect()))
        hole = card_path(self.hole) if not self.hole.isEmpty() else QPainterPath()
        painter.fillPath(dim.subtracted(hole), DIM)
        colors = widget_colors(self)
        painter.strokePath(hole, QPen(QColor(colors["accent_default"]), 2))
        painter.setBrush(QColor(colors["surface_panel"]))
        painter.setPen(QPen(card_edge(colors), 1))
        painter.drawPolygon(self.pointer)
