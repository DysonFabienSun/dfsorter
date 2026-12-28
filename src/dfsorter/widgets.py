import ctypes
import html
import re
import sys
from collections import OrderedDict
from functools import lru_cache

import shiboken6
from PySide6.QtCore import (
    QCoreApplication,
    QEasingCurve,
    QEvent,
    QItemSelection,
    QItemSelectionModel,
    QPersistentModelIndex,
    QPoint,
    QPointF,
    QRect,
    QRectF,
    QSize,
    Qt,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QFontMetricsF,
    QIcon,
    QIconEngine,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPalette,
    QPen,
    QPixmap,
    QTextCharFormat,
    QTextDocument,
    QTextLayout,
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QAbstractButton,
    QApplication,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QListWidget,
    QPushButton,
    QSizePolicy,
    QStyle,
    QStyledItemDelegate,
    QStyleOption,
    QStyleOptionButton,
    QStyleOptionComboBox,
    QStyleOptionViewItem,
    QStylePainter,
    QToolButton,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from .app_paths import resource_path
from .recorder_sources import source as recorder_source
from .theme import (
    COLORS,
    FONT_SIZES,
    RADII,
    SIZES,
    cjk_ui,
    current_colors,
    font,
    line_gap,
    lite_heading_font,
    role,
    widget_colors,
)
from .work_glass import build_glass_seed, glass_field

translate = QCoreApplication.translate

ICONS = resource_path("resources/icons")
CLIP_ROLE = Qt.ItemDataRole.UserRole + 1
FOLDER_ROLE = Qt.ItemDataRole.UserRole + 2
UNDERLINE_ROLE = Qt.ItemDataRole.UserRole + 3


def button(text, callback):
    result = QPushButton(text)
    result.clicked.connect(callback)
    result.setMaximumWidth(260)
    if text == "Export project":
        role(result, "primary")
    elif text in {"Purge folder catalog entries", "Delete project"}:
        role(result, "danger")
    return result


class NavigationTab(QPushButton):
    count_gap = 6

    def __init__(self, text, callback, *, show_progress=False):
        super().__init__(text)
        self.clicked.connect(callback)
        self.show_progress = show_progress
        self.progress = 0.0
        self.count = ""

    def set_progress(self, progress):
        if self.progress != progress:
            self.progress = progress
            self.update()

    def set_count(self, count):
        if self.count != count:
            self.count = count
            self.updateGeometry()
            self.update()

    def count_width(self):
        return QFontMetrics(font("xs")).horizontalAdvance(self.count)

    def sizeHint(self):
        size = super().sizeHint()
        if self.count:
            size.setWidth(size.width() + self.count_gap + self.count_width())
        return size

    def paintEvent(self, event):
        if self.count:
            painter = QStylePainter(self)
            option = QStyleOptionButton()
            self.initStyleOption(option)
            contents = self.style().subElementRect(
                QStyle.SubElement.SE_PushButtonContents, option, self
            )
            option.text = ""
            painter.drawControl(QStyle.ControlElement.CE_PushButton, option)

            count_width = self.count_width()
            extra_width = self.count_gap + count_width
            option.rect.adjust(0, 0, -extra_width, 0)
            option.rect.setTop(contents.top())
            option.rect.setBottom(contents.bottom())
            option.text = self.text()
            painter.drawControl(QStyle.ControlElement.CE_PushButtonLabel, option)

            metrics = self.fontMetrics()
            label_contents = contents.adjusted(0, 0, -extra_width, 0)
            label_width = metrics.horizontalAdvance(self.text())
            label_right = label_contents.center().x() + (label_width + 1) // 2
            # Align the smaller count to the stylesheet label's text baseline.
            label_top = contents.top() + (contents.height() - metrics.height() + 1) // 2
            baseline = label_top + metrics.ascent()
            colors = widget_colors(self)
            if not self.isEnabled():
                count_color = "text_disabled"
            elif self.isChecked():
                count_color = "accent_default"
            else:
                count_color = "text_muted"
            painter.setFont(font("xs"))
            painter.setPen(QColor(colors[count_color]))
            painter.drawText(label_right + self.count_gap, baseline, self.count)
            return

        super().paintEvent(event)
        if self.show_progress and not self.isChecked():
            painter = QPainter(self)
            rail = QRect(6, self.height() - 2, self.width() - 12, 2)
            colors = widget_colors(self)
            painter.fillRect(rail, QColor(colors["border_subtle"]))
            rail.setWidth(round(rail.width() * self.progress))
            painter.fillRect(rail, QColor(colors["nav_review_progress"]))


def page():
    widget = QWidget()
    layout = QVBoxLayout(widget)
    layout.setContentsMargins(*([SIZES["panel_padding"]] * 4))
    layout.setSpacing(8)
    return widget, layout


def panel_heading(text, *, lite=False):
    label = QLabel(text)
    if lite:
        label.setProperty("litePanelHeading", True)
        label.setFont(lite_heading_font(QApplication.instance()))
        return label
    label.setProperty("panelHeaderLabel", True)
    heading_font = font("md" if cjk_ui() else "panel_label", "semibold")
    if not cjk_ui():
        heading_font.setCapitalization(QFont.Capitalization.AllUppercase)
        heading_font.setLetterSpacing(QFont.SpacingType.PercentageSpacing, 109)
    label.setFont(heading_font)
    return label


def panel_heading_icon(name):
    size = SIZES["icon_md"]
    label = QLabel()
    label.setFixedSize(size, size)
    label.setProperty("headingIcon", name)
    label.setProperty("headingIconSize", size)
    label.setProperty("headingIconColorRole", "text_muted")
    return label


def refresh_heading_icon(label):
    name = label.property("headingIcon")
    if name:
        size = label.property("headingIconSize") or SIZES["icon_lg"]
        color_role = label.property("headingIconColorRole")
        label.setPixmap(icon(name, widget_colors(label)[color_role] if color_role else None,
                            size=size).pixmap(size, size))


def centered_baseline(metrics, height):
    return (height - metrics.height()) // 2 + metrics.ascent()


class TextBaselineLayout(QHBoxLayout):
    """Align single-line labels at the title baseline and controls at its visual center."""

    def align_to(self, title, *, text=(), controls=()):
        self.title = title
        self.text = text
        self.controls = list(controls)

    def align_control(self, widget):
        self.controls.append(widget)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        title = getattr(self, "title", None)
        if title is None or title.isHidden():
            return
        metrics = title.fontMetrics()
        baseline = title.y() + centered_baseline(metrics, title.height())
        if title.textFormat() == Qt.TextFormat.RichText or not title.text():
            visual_center = baseline - round(metrics.capHeight() / 2)
        else:
            visual_center = baseline + metrics.tightBoundingRect(title.text()).center().y()
        for label in self.text:
            if not label.isHidden():
                top = baseline - centered_baseline(label.fontMetrics(), label.height())
                label.move(label.x(), top)
        for control in self.controls:
            if not control.isHidden():
                top = visual_center - control.height() // 2
                # Short rows can have controls that already fill their full height.
                top = max(rect.top(), min(top, rect.bottom() + 1 - control.height()))
                control.move(control.x(), top)


class PanelHeader(QWidget):
    def __init__(self, text, parent=None, *, glyph):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setProperty("panelHeader", True)
        self.setProperty("litePanelHeader", True)
        self.setFixedHeight(SIZES["lite_panel_header"])
        layout = TextBaselineLayout(self)
        inset = SIZES["lite_heading_inset"]
        layout.setContentsMargins(inset, 0, inset, 0)
        layout.setSpacing(SIZES["lite_heading_gap"])
        heading_icon = panel_heading_icon(glyph)
        layout.addWidget(heading_icon)
        self.label = panel_heading(text, lite=True)
        layout.addWidget(self.label, 1)
        self.summary = QLabel()
        self.summary.setProperty("panelHeaderSummary", True)
        layout.addWidget(self.summary)
        self.actions = QHBoxLayout()
        self.actions.setSpacing(4)
        layout.addLayout(self.actions)
        layout.align_to(self.label, text=(self.summary,), controls=(heading_icon,))

    def add_action(self, action):
        action.setFixedSize(SIZES["panel_action"], SIZES["panel_action"])
        self.actions.addWidget(action)
        self.layout().align_control(action)


def paint_panel_corner_ticks(painter, width, height, accent):
    painter.fillRect(0, 0, 12, 2, accent)
    painter.fillRect(0, 0, 2, 12, accent)
    painter.fillRect(width - 12, height - 2, 12, 2, accent)
    painter.fillRect(width - 2, height - 12, 2, 12, accent)


class PanelFrame(QWidget):
    """Paint docked panel edges outside the area occupied by child widgets."""

    def __init__(self, content, *, header=None):
        super().__init__()
        self.setObjectName("panelFrame")
        self.active = False
        self.framed = True
        self.work_ground = None
        self.header = None
        layout = QVBoxLayout(self)
        layout.setSpacing(0)
        self.body = QVBoxLayout()
        self.body.setContentsMargins(0, 0, 0, 0)
        self.body.setSpacing(0)
        self.body.addWidget(content)
        layout.addLayout(self.body, 1)
        self.set_header(header)
        self.set_framed(True)

    def set_framed(self, framed):
        self.framed = framed
        inset = 2 if framed else 0
        self.layout().setContentsMargins(inset, inset, inset, inset)
        if self.header is not None:
            self.header.setVisible(framed)
        self.update()

    def set_header(self, header):
        if self.header is header:
            return
        if self.header is not None:
            self.layout().removeWidget(self.header)
            self.header.hide()
        self.header = header
        if header is not None:
            self.layout().insertWidget(0, header)
            header.setVisible(self.framed)

    def set_active(self, active):
        if active != self.active:
            self.active = active
            self.update()

    def paintEvent(self, event):
        if not self.framed:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        bounds = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        radius = RADII["structural"]
        colors = widget_colors(self)
        edge = QColor(colors["panel_edge"])
        edge.setAlphaF(colors["panel_edge_opacity"])
        is_work_area = self.property("workArea")
        fill = QColor(colors["work_surface" if is_work_area else "surface_panel"])
        shape = QPainterPath()
        shape.addRoundedRect(bounds, radius, radius)
        painter.fillPath(shape, fill)
        if self.work_ground:
            painter.save()
            painter.setClipPath(shape)
            self.work_ground.paint_glass_slice(painter, self)
            painter.restore()
        painter.strokePath(shape, QPen(edge))
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        if colors["panel_highlight_opacity"]:
            highlight = QColor(colors["panel_edge"])
            highlight.setAlphaF(colors["panel_highlight_opacity"])
            painter.fillRect(2, 1, self.width() - 4, 1, highlight)
        if self.active:
            paint_panel_corner_ticks(painter, self.width(), self.height(), QColor(colors["accent_default"]))


class WorkAreaFrame(PanelFrame):
    def __init__(self, content, *, header=None):
        super().__init__(content, header=header)
        self.setProperty("workArea", True)


class WorkAreaCover(QWidget):
    def __init__(self, parent, ground):
        super().__init__(parent)
        self.ground = ground
        self.covers_work_area = True
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)

    def paintEvent(self, event):
        painter = QPainter(self)
        fill = "work_surface" if self.covers_work_area else "surface_workspace"
        painter.fillRect(event.rect(), QColor(widget_colors(self)[fill]))
        if self.covers_work_area:
            self.ground.paint_glass_slice(painter, self)


class PanelGround(QWidget):
    """Paint panel shadows on the workspace without touching native video windows."""

    def __init__(self):
        super().__init__()
        self.panels = []
        self.show_drop = True
        self.work_frames = ()
        self.glass_enabled = False
        self.glass_source = None
        self.glass_source_available = False
        self.glass_seed = None
        self.glass_fields = OrderedDict()

    def track_work_area(self, frames):
        self.work_frames = frames
        for frame in frames:
            frame.work_ground = self

    def set_glass_source(self, clip_id, thumbnail_key, image):
        available = image is not None and not image.isNull()
        source = (clip_id, thumbnail_key, image.cacheKey()) if available else self.glass_source
        if not available and "work_glass_hue_cap" not in widget_colors(self):
            source = None
        if source != self.glass_source:
            self.glass_source = source
            self.glass_seed = build_glass_seed(image, widget_colors(self)) if available else None
            self.glass_fields.clear()
        elif available == self.glass_source_available:
            return
        self.glass_source_available = available
        for frame in self.work_frames:
            frame.update()

    def work_origin(self):
        return self.work_frames[0].mapTo(self, QPoint())

    def paint_glass_slice(self, painter, widget):
        glass = self.work_glass()
        if glass is not None:
            origin = self.mapFromGlobal(widget.mapToGlobal(QPoint())) - self.work_origin()
            painter.drawImage(-origin, glass)

    def work_glass(self):
        colors = widget_colors(self)
        if not self.glass_enabled or "work_glass_hue_cap" not in colors:
            return None
        size = self.work_frames[0].size()
        if size.isEmpty():
            return None
        key = (self.glass_source_available, *size.toTuple())
        if key not in self.glass_fields:
            seed = self.glass_seed if self.glass_source_available else None
            self.glass_fields[key] = glass_field(seed, size, colors)
            if len(self.glass_fields) > 4:
                self.glass_fields.popitem(last=False)
        else:
            self.glass_fields.move_to_end(key)
        return self.glass_fields[key]

    def track(self, *panels):
        self.panels.extend(panels)
        for panel in panels:
            panel.installEventFilter(self)

    def eventFilter(self, watched, event):
        if event.type() in {QEvent.Type.Move, QEvent.Type.Resize, QEvent.Type.Show, QEvent.Type.Hide}:
            self.update()
            if watched in self.work_frames:
                for frame in self.work_frames:
                    frame.update()
        return super().eventFilter(watched, event)

    def paintEvent(self, event):
        painter = QPainter(self)
        colors = widget_colors(self)
        painter.fillRect(event.rect(), QColor(colors["surface_ground"]))
        if not self.show_drop:
            return
        color = QColor(colors["panel_drop"])
        extent = colors["panel_drop_extent"]
        radius = RADII["structural"]
        for panel in self.panels:
            if not panel.framed or not panel.isVisible():
                continue
            bounds = QRectF(QRect(panel.mapTo(self, QPoint()), panel.size()))
            for distance in range(extent):
                inner = bounds.adjusted(-distance, -distance, distance, distance)
                ring = QPainterPath()
                ring.addRoundedRect(inner.adjusted(-1, -1, 1, 1), radius + distance + 1,
                                    radius + distance + 1)
                ring.addRoundedRect(inner, radius + distance, radius + distance)
                color.setAlphaF(colors["panel_drop_opacity"] * ((extent - distance) / extent) ** 2)
                painter.fillPath(ring, color)


def storage_gb(size):
    return f"{size / (1024**3):.2f} GB"


class ClipSelectionModel(QItemSelectionModel):
    """Constrain Export batches at the shared list's selection boundary."""

    def __init__(self, listing):
        super().__init__(listing.model(), listing)
        self.listing = listing
        self.member_type = None
        self.selectionChanged.connect(self.reset_empty_type)

    def reset_empty_type(self, *_):
        if not self.selectedIndexes():
            self.member_type = None

    def setCurrentIndex(self, index, command):
        listing = self.listing
        if (listing.membership_selection and listing.preview_guard and index.isValid()
                and index != self.currentIndex()
                and not listing.preview_guard(index.data(Qt.ItemDataRole.UserRole))):
            return
        super().setCurrentIndex(index, command)

    def select(self, selection, command):
        listing = self.listing
        if listing.membership_selection and command & (
            self.SelectionFlag.Select | self.SelectionFlag.Toggle
        ):
            indexes = selection.indexes() if isinstance(selection, QItemSelection) else [selection]
            indexes = [index for index in indexes if index.isValid()]
            if not self.selectedIndexes():
                self.member_type = None
            if indexes and self.member_type is None:
                current = self.currentIndex()
                first = current if current in indexes else indexes[0]
                self.member_type = bool((first.data(CLIP_ROLE) or {}).get("project_member"))
            filtered = QItemSelection()
            for index in indexes:
                if bool((index.data(CLIP_ROLE) or {}).get("project_member")) == self.member_type:
                    filtered.select(index, index)
            selection = filtered
        super().select(selection, command)
        if not self.selectedIndexes():
            self.member_type = None


class ClipList(QListWidget):
    def __init__(self):
        super().__init__()
        self.membership_selection = False
        self.preview_guard = None
        self.setSelectionModel(ClipSelectionModel(self))

    def selectionCommand(self, index, event=None):
        if self.membership_selection and self.preview_guard and index != self.currentIndex():
            if not self.preview_guard(index.data(Qt.ItemDataRole.UserRole)):
                return QItemSelectionModel.SelectionFlag.NoUpdate
        if (self.membership_selection and index.isValid()
                and event is not None and hasattr(event, "modifiers")):
            if not event.modifiers() & (
                Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier
            ):
                self.selectionModel().member_type = bool(
                    (index.data(CLIP_ROLE) or {}).get("project_member")
                )
        return super().selectionCommand(index, event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.RightButton:
            event.accept()
            return
        target = self.indexAt(event.position().toPoint())
        if (self.membership_selection and target.isValid() and target != self.currentIndex()
                and self.preview_guard
                and not self.preview_guard(target.data(Qt.ItemDataRole.UserRole))):
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.RightButton:
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event):
        if (self.membership_selection and self.preview_guard
                and event.key() in {Qt.Key.Key_Up, Qt.Key.Key_Down, Qt.Key.Key_Home,
                                    Qt.Key.Key_End, Qt.Key.Key_PageUp, Qt.Key.Key_PageDown}
                and not self.preview_guard(None)):
            event.accept()
            return
        super().keyPressEvent(event)

    def setCurrentIndex(self, index):
        if self.membership_selection and self.preview_guard and index != self.currentIndex():
            if not self.preview_guard(index.data(Qt.ItemDataRole.UserRole)):
                return
        super().setCurrentIndex(index)


class TrailingIconButton(QPushButton):
    """Center the text/icon group together, with the icon after the label."""

    def sizeHint(self):
        hint = super().sizeHint()
        hint.setHeight(max(hint.height(), SIZES["toolbar"]))
        if not self.icon().isNull():
            hint.setWidth(hint.width() - 2)
        return hint

    def paintEvent(self, event):
        option = QStyleOptionButton()
        self.initStyleOption(option)
        glyph = QIcon(self.icon())
        label = option.text
        option.icon = QIcon()
        option.text = ""
        painter = QStylePainter(self)
        painter.drawControl(QStyle.ControlElement.CE_PushButton, option)
        contents = self.style().subElementRect(
            QStyle.SubElement.SE_PushButtonContents, option, self,
        )
        icon_size = self.iconSize()
        text_width = self.fontMetrics().horizontalAdvance(label)
        gap = 2
        left = contents.x() + (contents.width() - text_width - gap - icon_size.width()) // 2
        text_rect = QRect(left, contents.y(), text_width, contents.height())
        self.style().drawItemText(
            painter, text_rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            option.palette, self.isEnabled(), label, QPalette.ColorRole.ButtonText,
        )
        glyph.paint(
            painter, QRect(left + text_width + gap,
                           contents.y() + (contents.height() - icon_size.height()) // 2,
                           icon_size.width(), icon_size.height()),
            Qt.AlignmentFlag.AlignCenter,
            QIcon.Mode.Normal if self.isEnabled() else QIcon.Mode.Disabled,
        )


class ShortcutHintButton(QPushButton):
    """Show a key hint alongside the styled button label."""

    hint_gap = 8

    def __init__(self, text, shortcut_hint, parent=None):
        super().__init__(text, parent)
        self.shortcut_hint = shortcut_hint
        self.setAccessibleDescription(translate("widgets", "Shortcut {shortcut_hint}").format(shortcut_hint=shortcut_hint))

    def hint_font(self):
        return font("xs", base=self.font())

    def sizeHint(self):
        size = super().sizeHint()
        hint_width = QFontMetrics(self.hint_font()).horizontalAdvance(self.shortcut_hint)
        return size + QSize(self.hint_gap + hint_width, 0)

    def paintEvent(self, event):
        option = QStyleOptionButton()
        self.initStyleOption(option)
        label = option.text
        glyph, icon_size = self.icon(), self.iconSize()
        option.text = ""
        option.icon = QIcon()
        painter = QStylePainter(self)
        painter.drawControl(QStyle.ControlElement.CE_PushButton, option)

        contents = self.style().subElementRect(QStyle.SubElement.SE_PushButtonContents, option, self)
        hint_font = self.hint_font()
        hint_width = QFontMetrics(hint_font).horizontalAdvance(self.shortcut_hint)
        label_width = self.fontMetrics().horizontalAdvance(label)
        icon_gap = 4
        icon_width = icon_size.width() + icon_gap if not glyph.isNull() else 0
        group_width = icon_width + label_width + self.hint_gap + hint_width
        left = contents.x() + (contents.width() - group_width) // 2
        if icon_width:
            metrics = QFontMetricsF(self.font())
            cap_centre = (
                contents.y() + contents.height() / 2 - metrics.height() / 2
                + metrics.ascent() - metrics.capHeight() / 2
            )
            icon_top = round(cap_centre - icon_size.height() / 2)
            glyph.paint(
                painter, QRect(left, icon_top, icon_size.width(), icon_size.height()),
                Qt.AlignmentFlag.AlignCenter,
                QIcon.Mode.Normal if self.isEnabled() else QIcon.Mode.Disabled,
            )
            left += icon_width
        option.text = label
        option.rect = QRect(left, contents.y(), label_width, contents.height())
        painter.drawControl(QStyle.ControlElement.CE_PushButtonLabel, option)

        hint_rect = QRect(left + label_width + self.hint_gap, contents.y(), hint_width, contents.height())
        painter.setFont(hint_font)
        painter.setPen(QColor(widget_colors(self)["text_muted" if self.isEnabled() else "text_disabled"]))
        painter.drawText(hint_rect, Qt.AlignmentFlag.AlignCenter, self.shortcut_hint)


class SessionProgressBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.states = ()
        self.processed = 0
        self.last_processed = 0
        self.setFixedHeight(48)
        self.setMinimumWidth(120)

    def set_states(self, states, processed, last_processed):
        self.states = tuple(states)
        self.processed = processed
        self.last_processed = last_processed
        total = len(self.states)
        self.setAccessibleName(translate("widgets", "{processed} of {total} clips processed").format(processed=processed, total=total))
        self.setToolTip(
            translate("widgets", "{processed} of {total} clips processed; cursor after clip {last_processed}").format(processed=processed, total=total, last_processed=last_processed)
        )
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        total = len(self.states)
        bar_top = 26
        bar_height = 20
        bar_width = self.width()
        painter.fillRect(QRect(0, bar_top, bar_width, bar_height), QColor(widget_colors(self)["surface_pressed"]))
        if total:
            for index, state in enumerate(self.states):
                left = round(index * bar_width / total)
                right = round((index + 1) * bar_width / total)
                if right <= left:
                    continue
                segment = QRect(left, bar_top, right - left, bar_height)
                color = {
                    "keep": "status_success",
                    "discard": "status_danger",
                    "pending": "text_muted",
                    "unavailable": "status_warning",
                }[state]
                painter.fillRect(segment, QColor(COLORS[color]))
                if state == "unavailable":
                    painter.save()
                    painter.setClipRect(segment)
                    painter.setPen(QPen(QColor(COLORS["status_warning_soft"]), 2))
                    for offset in range(left - bar_height, right + bar_height, 7):
                        painter.drawLine(offset, bar_top + bar_height, offset + bar_height, bar_top)
                    painter.restore()
        cursor = round(self.last_processed * bar_width / total) if total else 0
        cursor = max(0, min(bar_width - 2, cursor))
        label = translate("widgets", "{processed} processed ({value:.0%})").format(processed=self.processed, value=self.processed / total) if total else translate("widgets", "0 processed (0%)")
        draw_session_cursor(painter, bar_width, cursor, label)


def draw_session_cursor(painter, bar_width, cursor, label):
    bar_top = 26
    bar_height = 20
    tag_font = font("sm", "semibold", base=painter.font())
    painter.setFont(tag_font)
    metrics = painter.fontMetrics()
    tag_width = metrics.horizontalAdvance(label) + 16
    tag_left = max(0, min(bar_width - tag_width, cursor - tag_width // 2))
    tag_right = tag_left + tag_width
    tail_left = max(tag_left, min(tag_right - 12, cursor - 6))
    tail_right = tail_left + 12
    tag = QPainterPath()
    tag.moveTo(tag_left, 0)
    tag.lineTo(tag_right, 0)
    tag.lineTo(tag_right, 19)
    tag.lineTo(tail_right, 19)
    tag.lineTo(cursor, 25)
    tag.lineTo(tail_left, 19)
    tag.lineTo(tag_left, 19)
    tag.closeSubpath()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.fillPath(tag, QColor(COLORS["accent_default"]))
    painter.setPen(QColor(COLORS["text_inverse"]))
    painter.drawText(QRect(tag_left, 0, tag_width, 19), Qt.AlignmentFlag.AlignCenter, label)
    painter.fillRect(QRect(cursor, bar_top, 2, bar_height), QColor(COLORS["accent_default"]))


class EdgeChevron(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def paintEvent(self, event):
        painter = QPainter(self)
        border = QColor(widget_colors(self)["border_default"])
        muted = QColor(COLORS["text_muted"])
        color = QColor(
            round(border.red() * 0.6 + muted.red() * 0.4),
            round(border.green() * 0.6 + muted.green() * 0.4),
            round(border.blue() * 0.6 + muted.blue() * 0.4),
            round(border.alpha() * 0.6 + muted.alpha() * 0.4),
        )
        pen = QPen(color, 1)
        pen.setCosmetic(True)
        painter.setPen(pen)
        painter.drawLine(4, 0, 1, 3)
        painter.drawLine(1, 3, 4, 6)


class ClipScrollFade(QWidget):
    def __init__(self, edge, parent=None):
        super().__init__(parent)
        self.edge = edge
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def paintEvent(self, event):
        color = QColor(widget_colors(self)["surface_sidebar"])
        transparent = QColor(color)
        transparent.setAlpha(0)
        gradient = QLinearGradient(0, 0, 0, self.height())
        if self.edge == "top":
            gradient.setColorAt(0, color)
            gradient.setColorAt(1, transparent)
        else:
            gradient.setColorAt(0, transparent)
            gradient.setColorAt(1, color)
        painter = QPainter(self)
        painter.fillRect(self.rect(), gradient)


def tag_prefix(clip, rich=False, on_video=False, size_role="library_title"):
    value = (clip.get("tag") or "").strip()
    if not value:
        return ""
    text = f"[{value}]"
    if rich:
        color = COLORS["player_chrome_tag" if on_video else "tag"]
        size = FONT_SIZES["fullscreen_title_tag" if on_video else size_role]
        return f'<b style="color:{color};font-size:{size}px">{html.escape(text)}</b> '
    return text + " "


def _render_icon_pixmap(source, tint, fill, size, y_offset, right_padding, scale) -> QPixmap:
    data = source.replace(b"currentColor", tint.encode())
    if fill:
        data = data.replace(b'fill="none"', f'fill="{tint}"'.encode())
    pixel_width = round((size + right_padding) * scale)
    pixel_height = round(size * scale)
    rendered = QPixmap(pixel_width * 3, pixel_height * 3)
    rendered.fill(Qt.GlobalColor.transparent)
    painter = QPainter(rendered)
    if y_offset:
        painter.translate(0, y_offset * scale * 3)
    QSvgRenderer(data).render(painter, QRectF(0, 0, pixel_height * 3, pixel_height * 3))
    painter.end()
    pixmap = rendered.scaled(
        pixel_width,
        pixel_height,
        Qt.AspectRatioMode.IgnoreAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    pixmap.setDevicePixelRatio(scale)
    return pixmap


@lru_cache(maxsize=1)
def _shiboken_release_ownership():
    # PySide's QIconEngine.clone binding omits the C++ return ownership transfer.
    # Use Shiboken's exported C++ API with the GIL held for its Python refcounting.
    if sys.platform == "win32":
        library = ctypes.PyDLL("shiboken6.abi3.dll")
        symbol = "?releaseOwnership@Object@Shiboken@@YAXPEAUSbkObject@@@Z"
    else:
        # POSIX symbol lookup also searches the extension's linked dependencies.
        library = ctypes.PyDLL(shiboken6.Shiboken.__file__)
        symbol = "_ZN8Shiboken6Object16releaseOwnershipEP9SbkObject"
    release = getattr(library, symbol)
    release.argtypes = (ctypes.py_object,)
    release.restype = None
    return release


class LazySvgIconEngine(QIconEngine):
    def __init__(self, source, tints, fill, size, y_offset, right_padding, scales):
        super().__init__()
        self._source = source
        self._tints = tints
        self._fill = fill
        self._size = size
        self._y_offset = y_offset
        self._right_padding = right_padding
        self._scales = scales
        self._icon = QIcon()
        self._rendered_pairs = set()

    def _ensure_pair(self, mode, state):
        # Populate Normal as the source for Qt's own Selected styling.
        render_mode = QIcon.Mode.Normal if mode == QIcon.Mode.Selected else mode
        pair = (render_mode, state)
        if pair in self._rendered_pairs:
            return
        tint = self._tints[pair]
        for scale in self._scales:
            pixmap = _render_icon_pixmap(
                self._source,
                tint,
                self._fill,
                self._size,
                self._y_offset,
                self._right_padding,
                scale,
            )
            self._icon.addPixmap(pixmap, render_mode, state)
        self._rendered_pairs.add(pair)

    def pixmap(self, size, mode, state):
        self._ensure_pair(mode, state)
        return self._icon.pixmap(size, mode, state)

    def scaledPixmap(self, size, mode, state, scale):
        self._ensure_pair(mode, state)
        return self._icon.pixmap(size, scale, mode, state)

    def paint(self, painter, rect, mode, state):
        self._ensure_pair(mode, state)
        self._icon.paint(painter, rect, mode=mode, state=state)

    def actualSize(self, size, mode, state):
        self._ensure_pair(mode, state)
        return self._icon.actualSize(size, mode, state)

    def availableSizes(self, mode, state):
        self._ensure_pair(mode, state)
        return self._icon.availableSizes(mode, state)

    def addPixmap(self, pixmap, mode, state):
        self._ensure_pair(mode, state)
        self._icon.addPixmap(pixmap, mode, state)

    def addFile(self, filename, size, mode, state):
        self._ensure_pair(mode, state)
        self._icon.addFile(filename, size, mode, state)

    def clone(self):
        engine = LazySvgIconEngine(
            self._source,
            self._tints,
            self._fill,
            self._size,
            self._y_offset,
            self._right_padding,
            self._scales,
        )
        engine._icon = QIcon(self._icon)
        engine._rendered_pairs = self._rendered_pairs.copy()
        release_ownership = _shiboken_release_ownership()
        release_ownership(engine)
        return engine

    def key(self):
        return "dfsorter-lazy-svg"


@lru_cache(maxsize=128)
def icon(
    name, color=None, fill=False, size=24, y_offset=0, right_padding=0, dpr=None, *,
    palette=None, tint_stroke=False,
):
    source = (ICONS / f"{name}.svg").read_bytes()
    if tint_stroke:
        source = re.sub(rb'stroke="#[0-9A-Fa-f]{6}"', b'stroke="currentColor"', source)
    secondary, primary, accent, hover, disabled = palette or tuple(COLORS[role] for role in (
        "text_secondary", "text_primary", "accent_default", "accent_hover", "text_disabled",
    ))
    tints = {
        (QIcon.Mode.Normal, QIcon.State.Off): color or secondary,
        (QIcon.Mode.Active, QIcon.State.Off): color or primary,
        (QIcon.Mode.Normal, QIcon.State.On): color or accent,
        (QIcon.Mode.Active, QIcon.State.On): color or hover,
        (QIcon.Mode.Disabled, QIcon.State.Off): disabled,
        (QIcon.Mode.Disabled, QIcon.State.On): disabled,
    }
    scales = (dpr,) if dpr is not None else (1, 2, 3)
    return QIcon(LazySvgIconEngine(source, tints, fill, size, y_offset, right_padding, scales))


def success_check_icon(size=20):
    check = icon("check", COLORS["status_success"], size=size).pixmap(size, size)
    result = QIcon()
    result.addPixmap(check, QIcon.Mode.Normal)
    result.addPixmap(check, QIcon.Mode.Disabled)
    return result


def set_icon(control, name, color_role=None, *, size=24, y_offset=0, right_padding=0):
    control.setProperty("iconName", name)
    control.setProperty("iconColorRole", color_role)
    control.setProperty("iconRenderSize", size)
    control.setProperty("iconYOffset", y_offset)
    control.setProperty("iconRightPadding", right_padding)
    apply_control_icon(control)


def apply_control_icon(control):
    colors = widget_colors(control)
    role = control.property("iconColorRole")
    palette = tuple(colors[role] for role in (
        "text_secondary", "text_primary", "accent_default", "accent_hover", "text_disabled",
    ))
    control.setIcon(icon(
        control.property("iconName"),
        colors[role] if role else None,
        size=control.property("iconRenderSize") or 24,
        y_offset=control.property("iconYOffset") or 0,
        right_padding=control.property("iconRightPadding") or 0,
        palette=palette,
    ))


def add_search_icon(field):
    size = SIZES["icon_md"]
    marker = field.addAction(icon("search", size=size), QLineEdit.ActionPosition.LeadingPosition)
    marker.setProperty("searchIcon", True)


def refresh_icons(root):
    icon.cache_clear()
    for field in root.findChildren(QLineEdit):
        for action in field.actions():
            if action.property("searchIcon"):
                size = SIZES["icon_md"]
                action.setIcon(icon("search", widget_colors(field)["text_muted"], size=size))
    for control in root.findChildren(QAbstractButton):
        if control.property("iconName"):
            apply_control_icon(control)


class PulsingToolButton(QToolButton):
    """A toolbar button with a slow semantic outline, without fading its content."""

    def __init__(self, parent=None, *, color_role="status_danger"):
        super().__init__(parent)
        self.color_role = color_role
        self.pulsing = False
        self.outline_opacity = 1.0
        self.pulse_animation = QVariantAnimation(self)
        self.pulse_animation.setDuration(3000)
        self.pulse_animation.setStartValue(1.0)
        self.pulse_animation.setKeyValueAt(0.5, 0.25)
        self.pulse_animation.setEndValue(1.0)
        self.pulse_animation.setEasingCurve(QEasingCurve.Type.InOutSine)
        self.pulse_animation.setLoopCount(-1)
        self.pulse_animation.valueChanged.connect(self._update_outline)

    def _update_outline(self, opacity):
        self.outline_opacity = opacity
        self.update()

    def set_pulsing(self, pulsing):
        if self.pulsing == pulsing:
            return
        self.pulsing = pulsing
        if pulsing and self.isVisible() and self.isEnabled():
            self.pulse_animation.start()
        else:
            self.pulse_animation.stop()
        self.update()

    def showEvent(self, event):
        super().showEvent(event)
        if self.pulsing and self.isEnabled():
            self.pulse_animation.start()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.EnabledChange and hasattr(self, "pulse_animation"):
            if self.pulsing and self.isEnabled() and self.isVisible():
                self.pulse_animation.start()
            else:
                self.pulse_animation.stop()

    def hideEvent(self, event):
        self.pulse_animation.stop()
        super().hideEvent(event)

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self.pulsing or not self.isEnabled():
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = QColor(widget_colors(self)[self.color_role])
        color.setAlphaF(self.outline_opacity)
        painter.setPen(QPen(color, 2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(
            QRectF(self.rect()).adjusted(1, 1, -1, -1),
            RADII["control"], RADII["control"],
        )


def tool(name, label, callback=None, *, pulsing=False):
    control = PulsingToolButton() if pulsing else QToolButton()
    set_icon(control, name)
    size = (
        SIZES["icon_lg"]
        if name in {"play", "pause", "skip-back", "skip-forward", "volume-2"}
        else SIZES["icon_md"]
    )
    control.setIconSize(QSize(size, size))
    control.setFixedSize(SIZES["toolbar"], SIZES["toolbar"])
    control.setToolTip(label)
    control.setAccessibleName(label)
    control.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    if callback is not None:
        control.clicked.connect(callback)
    return control


class FlowLayout(QLayout):
    """Pack controls at their natural widths, wrapping when the row is full."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._items = []
        self.setContentsMargins(0, 0, 0, 0)
        self.setSpacing(8)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, index):
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index):
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self._arrange(QRect(0, 0, width, 0), measure=True)

    def minimumSize(self):
        size = QSize()
        for item in self._items:
            if not item.isEmpty():
                size = size.expandedTo(item.minimumSize())
        margins = self.contentsMargins()
        return size + QSize(margins.left() + margins.right(), margins.top() + margins.bottom())

    def sizeHint(self):
        return self.minimumSize()

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._arrange(rect)

    def _arrange(self, rect, *, measure=False):
        margins = self.contentsMargins()
        area = rect.adjusted(margins.left(), margins.top(), -margins.right(), -margins.bottom())
        x, y, row_height = area.x(), area.y(), 0
        for item in self._items:
            if item.isEmpty():
                continue
            size = item.sizeHint()
            if row_height and x + size.width() - 1 > area.right():
                x = area.x()
                y += row_height + self.spacing()
                row_height = 0
            if not measure:
                item.setGeometry(QRect(x, y, size.width(), size.height()))
            x += size.width() + self.spacing()
            row_height = max(row_height, size.height())
        return y - rect.y() + row_height + margins.bottom()


class MiddleElideComboBox(QComboBox):
    """Preserve both ends of long labels without changing popup item text."""

    def paintEvent(self, event):
        option = QStyleOptionComboBox()
        self.initStyleOption(option)
        if self.currentIndex() < 0 and self.placeholderText():
            option.currentText = self.placeholderText()
            option.palette.setBrush(
                QPalette.ColorRole.ButtonText,
                option.palette.brush(QPalette.ColorRole.PlaceholderText),
            )
        rect = self.style().subControlRect(
            QStyle.ComplexControl.CC_ComboBox, option,
            QStyle.SubControl.SC_ComboBoxEditField, self,
        )
        option.currentText = self.fontMetrics().elidedText(
            option.currentText, Qt.TextElideMode.ElideMiddle, rect.width()
        )
        painter = QStylePainter(self)
        painter.drawComplexControl(QStyle.ComplexControl.CC_ComboBox, option)
        painter.drawControl(QStyle.ControlElement.CE_ComboBoxLabel, option)


def draw_underlined_text(painter, rect, text, spans, text_font, color, colored_spans=()):
    display = QFontMetrics(text_font).elidedText(text, Qt.TextElideMode.ElideMiddle, rect.width())
    if not display:
        return
    prefix = 0
    while prefix < min(len(text), len(display)) and text[prefix] == display[prefix]:
        prefix += 1
    suffix = 0
    while (suffix < min(len(text), len(display)) - prefix
           and text[-suffix - 1] == display[-suffix - 1]):
        suffix += 1
    positions = list(range(prefix))
    positions += [None] * (len(display) - prefix - suffix)
    positions += list(range(len(text) - suffix, len(text)))
    underlined = [
        position is not None and any(start <= position < start + length for start, length in spans)
        for position in positions
    ]
    colors = [next((span_color for span_start, length, span_color in colored_spans
                    if position is not None and span_start <= position < span_start + length), None)
              for position in positions]
    formats = []
    start = 0
    while start < len(display):
        end = start + 1
        while (end < len(display) and underlined[end] == underlined[start]
               and colors[end] == colors[start]):
            end += 1
        if underlined[start] or colors[start]:
            formatting = QTextLayout.FormatRange()
            formatting.start = len(display[:start].encode("utf-16-le")) // 2
            formatting.length = len(display[start:end].encode("utf-16-le")) // 2
            formatting.format = QTextCharFormat()
            formatting.format.setFontUnderline(underlined[start])
            if colors[start]:
                formatting.format.setForeground(QColor(colors[start]))
            formats.append(formatting)
        start = end
    layout = QTextLayout(display, text_font)
    layout.setFormats(formats)
    layout.beginLayout()
    line = layout.createLine()
    line.setLineWidth(rect.width())
    layout.endLayout()
    painter.save()
    painter.setClipRect(rect)
    painter.setPen(color)
    layout.draw(painter, QPointF(rect.x(), rect.y() + (rect.height() - line.height()) / 2))
    painter.restore()


class FilenamePreview(QWidget):
    """Read-only filename surface with semantic underlining and middle elision."""

    def __init__(self, parent=None):
        super().__init__(parent)
        role(self, "filenamePreview")
        self.setFont(font("sm"))
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAccessibleName(translate("widgets", "Live filename preview"))
        self._text = ""
        self.spans = []
        self.tag_spans = []

    def sizeHint(self):
        return QSize(160, max(SIZES["normal"], self.fontMetrics().height() + 16))

    def minimumSizeHint(self):
        return QSize(80, self.sizeHint().height())

    def text(self):
        return self._text

    def set_filename(self, text, spans=(), *, tag_spans=()):
        self._text = text
        self.spans = list(spans)
        self.tag_spans = list(tag_spans)
        self.setToolTip(text)
        self.setAccessibleDescription(text)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        option = QStyleOption()
        option.initFrom(self)
        self.style().drawPrimitive(QStyle.PrimitiveElement.PE_Widget, option, painter, self)
        colors = current_colors(self)
        draw_underlined_text(
            painter, self.rect().adjusted(8, 0, -8, 0), self._text,
            self.spans, self.font(), colors["text_primary"],
            [(start, length, colors["tag_preview"]) for start, length in self.tag_spans],
        )


class UnderlinedTextDelegate(QStyledItemDelegate):
    def paint(self, painter, option, index):
        spans = index.data(UNDERLINE_ROLE)
        if not spans:
            super().paint(painter, option, index)
            return
        styled = QStyleOptionViewItem(option)
        self.initStyleOption(styled, index)
        style = styled.widget.style() if styled.widget else self.parent().style()
        rect = style.subElementRect(QStyle.SubElement.SE_ItemViewItemText, styled, styled.widget)
        text = styled.text
        styled.text = ""
        style.drawControl(QStyle.ControlElement.CE_ItemViewItem, styled, painter, styled.widget)
        color = styled.palette.highlightedText().color() if styled.state & QStyle.StateFlag.State_Selected else styled.palette.text().color()
        draw_underlined_text(painter, rect, text, spans, styled.font, color)


class UnderlinedComboBox(MiddleElideComboBox):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setItemDelegate(UnderlinedTextDelegate(self))

    def paintEvent(self, event):
        spans = self.currentData(UNDERLINE_ROLE)
        if not spans:
            super().paintEvent(event)
            return
        option = QStyleOptionComboBox()
        self.initStyleOption(option)
        rect = self.style().subControlRect(
            QStyle.ComplexControl.CC_ComboBox, option,
            QStyle.SubControl.SC_ComboBoxEditField, self,
        )
        text = option.currentText
        option.currentText = ""
        painter = QStylePainter(self)
        painter.drawComplexControl(QStyle.ComplexControl.CC_ComboBox, option)
        painter.drawControl(QStyle.ControlElement.CE_ComboBoxLabel, option)
        draw_underlined_text(painter, rect, text, spans, self.font(), option.palette.buttonText().color())


class ClipDelegate(QStyledItemDelegate):
    def sizeHint(self, option, index):
        data = index.data(CLIP_ROLE) or {}
        browse = data.get("browse_details") is not None
        compact_card = data.get("compact_card", False)
        title_size = "card_title" if browse or compact_card else "library_title"
        height = (
            QFontMetrics(font(title_size, "semibold" if compact_card else "bold", base=option.font)).height()
            + QFontMetrics(font("xs" if compact_card else "sm", base=option.font)).height()
            + 14 + 2 * (
                line_gap("compact_card_line_gap") - 3 if compact_card else line_gap("card_line_gap") - 2
            )
        )
        minimum = SIZES["browse_card"] if browse else SIZES["compact_card" if compact_card else "card"]
        project_height = (
            QFontMetrics(font("sm", base=option.font)).height() + 4
            if data.get("project_workspace") else 0
        )
        return QSize(100, max(minimum, height) + SIZES["card_gap"] + project_height)

    def paint(self, painter, option, index):
        painter.save()
        painter.setClipRect(option.rect)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        data = index.data(CLIP_ROLE) or {}
        browse = data.get("browse_details") is not None
        card = option.rect.adjusted(0, 1, -1, -SIZES["card_gap"] - 1)
        content_start = card.left() + SIZES["card_padding"] + 1
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        danger_selection = data.get("danger_selection", False)
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)
        focused = bool(option.state & QStyle.StateFlag.State_HasFocus)
        compact_card = data.get("compact_card", False)
        active_card = option.rect.adjusted(0, 0, -1, 0)
        previous_index = index.siblingAtRow(index.row() - 1)
        previous_active = previous_index.isValid() and (
            self.parent().selectionModel().isSelected(previous_index)
            or self.parent().library_hover_row == previous_index.row()
        )
        if selected or hovered:
            painter.setBrush(QColor(widget_colors(self.parent())[
                ("status_danger_soft" if danger_selection else "accent_selection")
                if selected else "surface_hover"
            ]))
            painter.setPen(Qt.PenStyle.NoPen)
            if selected and compact_card:
                painter.drawRect(active_card)
            else:
                painter.drawRoundedRect(active_card, 3, 3)
        elif index.row() > 0 and not previous_active:
            painter.setPen(QColor(widget_colors(self.parent())["border_subtle"]))
            painter.drawLine(
                content_start,
                option.rect.top(),
                card.right() - SIZES["card_padding"],
                option.rect.top(),
            )
        if focused:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QColor(widget_colors(self.parent())["focus"]))
            if selected and compact_card:
                painter.drawRect(active_card)
            else:
                painter.drawRoundedRect(active_card if selected or hovered else card, 3, 3)
        game_color = QColor(data.get("game_color") or "")
        if selected and danger_selection and not browse:
            painter.fillRect(
                QRect(active_card.left(), active_card.top(), 2, active_card.height()),
                QColor(widget_colors(self.parent())["status_danger"]),
            )
        elif game_color.isValid():
            tag = QRectF(option.rect.left(), option.rect.top() + 8, 3, option.rect.height() - 16)
            radius = RADII["structural"]
            path = QPainterPath(tag.topLeft())
            path.lineTo(tag.right() - radius, tag.top())
            path.quadTo(tag.topRight(), QPointF(tag.right(), tag.top() + radius))
            path.lineTo(tag.right(), tag.bottom() - radius)
            path.quadTo(tag.bottomRight(), QPointF(tag.right() - radius, tag.bottom()))
            path.lineTo(tag.bottomLeft())
            path.closeSubpath()
            painter.fillPath(path, game_color)
        compact_time = data.get("compact_time")
        metadata_row = not browse
        title_size = "card_title" if browse or compact_card else "library_title"
        title_font = font(title_size, "semibold" if compact_card else "bold", base=option.font)
        detail_font = font("xs" if compact_card else "sm", base=option.font)
        title_metrics = QFontMetrics(title_font)
        detail_metrics = QFontMetrics(detail_font)
        content_left = content_start
        if browse:
            thumbnail = QRect(content_left, card.top() + (card.height() - SIZES["thumbnail_height"]) // 2,
                              SIZES["thumbnail_width"], SIZES["thumbnail_height"])
            painter.fillRect(thumbnail, QColor(widget_colors(self.parent())["surface_pressed"]))
            picture = data.get("thumbnail")
            if picture is not None and not picture.isNull():
                painter.drawImage(thumbnail, picture)
            if selected:
                outline = QColor(widget_colors(self.parent())["accent_default"])
                outline.setAlpha(140)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.setPen(QPen(outline, 1))
                painter.drawRect(thumbnail.adjusted(0, 0, -1, -1))
            content_left = thumbnail.right() + 11
        if metadata_row:
            content_left += SIZES["card_dot_space"]
        content_right = card.right() - SIZES["card_padding"]
        time_rect = None
        if compact_time is not None:
            time_width = min(
                detail_metrics.horizontalAdvance(compact_time), max(0, card.width() // 4)
            )
            time_rect = QRect(content_right - time_width, card.top(), time_width, card.height())
            content_right = time_rect.left() - 8
        area = QRect(
            content_left,
            card.top(),
            max(0, content_right - content_left),
            title_metrics.height(),
        )
        verdict_glyph = data.get("verdict_glyph")
        title_color = QColor(widget_colors(self.parent())["text_muted" if verdict_glyph == "trash-2" else "text_primary"])
        painter.setFont(title_font)
        painter.setPen(title_color)
        document = QTextDocument()
        document.setDefaultFont(title_font)
        document.setHtml(
            '<span style="white-space:pre-wrap">' + data.get("rich_title", "") + "</span>"
        )
        formats = []
        fragment_iterator = document.begin().begin()
        while not fragment_iterator.atEnd():
            fragment = fragment_iterator.fragment()
            span = QTextLayout.FormatRange()
            span.start = fragment.position()
            span.length = fragment.length()
            char_format = fragment.charFormat()
            if verdict_glyph == "trash-2" and char_format.foreground().color() != game_color:
                char_format.setForeground(title_color)
            span.format = char_format
            formats.append(span)
            fragment_iterator += 1
        text = document.toPlainText()

        def layout_for(prefix_length):
            clipped = prefix_length < len(text)
            rendered = text[:prefix_length] + ("…" if clipped else "")
            visible_formats = []
            ellipsis_format = None
            for span in formats:
                if span.start <= max(0, prefix_length - 1) < span.start + span.length:
                    ellipsis_format = span.format
                length = min(span.start + span.length, prefix_length) - span.start
                if length > 0:
                    visible = QTextLayout.FormatRange()
                    visible.start = span.start
                    visible.length = length
                    visible.format = span.format
                    visible_formats.append(visible)
            if clipped and ellipsis_format is not None:
                ellipsis = QTextLayout.FormatRange()
                ellipsis.start = prefix_length
                ellipsis.length = 1
                ellipsis.format = ellipsis_format
                visible_formats.append(ellipsis)
            result = QTextLayout(rendered, title_font)
            result.setFormats(visible_formats)
            result.beginLayout()
            result_line = result.createLine()
            result_line.setLineWidth(1_000_000)
            result.endLayout()
            return result, result_line

        text_layout, line = layout_for(len(text))
        if line.naturalTextWidth() > area.width():
            low, high = 0, len(text)
            while low < high:
                middle = (low + high + 1) // 2
                candidate, candidate_line = layout_for(middle)
                if candidate_line.naturalTextWidth() <= area.width():
                    low = middle
                else:
                    high = middle - 1
            text_layout, line = layout_for(low)
        line_height = max(title_metrics.height(), round(line.height()))
        title_gap = line_gap("compact_card_line_gap" if compact_card else "card_line_gap")
        block_height = line_height + title_gap + detail_metrics.height()
        if data.get("project_workspace"):
            block_height += detail_metrics.height() + 4
        optical_y = -1 if metadata_row else 0
        text_y = optical_y + (1 if compact_card else 0)
        area.moveTop(card.top() + (card.height() - block_height) // 2 + text_y)
        area.setHeight(line_height)
        painter.save()
        painter.setClipRect(area)
        text_layout.draw(painter, QPointF(area.left(), area.top()))
        painter.restore()
        detail_left = area.left() + (12 if browse else 0)
        detail = QRect(
            detail_left,
            area.bottom() + title_gap + 1,
            max(0, content_right - detail_left),
            detail_metrics.height(),
        )
        if time_rect is not None:
            time_rect.translate(0, optical_y)
            painter.setFont(detail_font)
            painter.setPen(QColor(widget_colors(self.parent())["text_secondary"]))
            painter.drawText(
                time_rect,
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                compact_time,
            )
        painter.setFont(detail_font)
        verdict = data.get("triage")
        warning = translate("widgets", "  Unavailable") if data.get("unavailable") else ""
        full_folder = data.get("folder") or translate("widgets", "Unlinked")
        hdr_label = " HDR" if data.get("hdr") else ""
        hdr_width = detail_metrics.horizontalAdvance(hdr_label)
        warning_icon_width = 13 if warning else 0
        painter.setClipRect(card)
        painter.setPen(QColor(widget_colors(self.parent())["text_secondary"]))
        if browse:
            capture = data["browse_details"].removesuffix(full_folder)
            if capture == data["browse_details"]:
                capture = ""
            available_width = max(
                0, detail.width() - hdr_width - detail_metrics.horizontalAdvance(warning)
                - warning_icon_width,
            )
            capture_width = max(
                available_width // 2, available_width - detail_metrics.horizontalAdvance(full_folder)
            )
            capture = detail_metrics.elidedText(capture, Qt.TextElideMode.ElideRight, capture_width)
            folder = detail_metrics.elidedText(
                full_folder,
                Qt.TextElideMode.ElideMiddle,
                max(0, available_width - detail_metrics.horizontalAdvance(capture)),
            )
            text = capture + folder
            painter.drawText(detail, Qt.AlignmentFlag.AlignVCenter, text)
            warning_offset = detail_metrics.horizontalAdvance(text)
        else:
            rating = data.get("rating")
            rating_text = f"R{rating}" if rating is not None else ""
            rating_font = font("xs" if compact_card else "sm", "bold", base=option.font)
            rating_metrics = QFontMetrics(rating_font)
            separator = " · " if rating is not None else ""
            folder_separator = " · "
            fixed_width = (
                detail_metrics.horizontalAdvance(separator)
                + rating_metrics.horizontalAdvance(rating_text)
                + detail_metrics.horizontalAdvance(folder_separator + warning)
                + warning_icon_width
                + hdr_width
            )
            flexible_width = max(0, detail.width() - fixed_width)
            game_name = data.get("game") or translate("widgets", "Unassigned")
            folder_budget = max(
                flexible_width // 2, flexible_width - detail_metrics.horizontalAdvance(game_name)
            )
            folder = detail_metrics.elidedText(
                full_folder,
                Qt.TextElideMode.ElideMiddle,
                folder_budget,
            )
            folder_width = detail_metrics.horizontalAdvance(folder)
            game = detail_metrics.elidedText(
                game_name,
                Qt.TextElideMode.ElideRight,
                max(0, detail.width() - fixed_width - folder_width),
            )
            game_width = detail_metrics.horizontalAdvance(game)
            separator_width = detail_metrics.horizontalAdvance(separator)
            rating_width = rating_metrics.horizontalAdvance(rating_text)
            folder_separator_width = detail_metrics.horizontalAdvance(folder_separator)
            painter.drawText(detail, Qt.AlignmentFlag.AlignVCenter, game)
            painter.drawText(
                detail.adjusted(game_width, 0, 0, 0),
                Qt.AlignmentFlag.AlignVCenter,
                separator,
            )
            if rating is not None:
                painter.setFont(rating_font)
                painter.setPen(QColor(widget_colors(self.parent())[f"rating_label_{rating}"]))
                painter.drawText(
                    detail.adjusted(game_width + separator_width, 0, 0, 0),
                    Qt.AlignmentFlag.AlignVCenter,
                    rating_text,
                )
            painter.setFont(detail_font)
            painter.setPen(QColor(widget_colors(self.parent())["text_secondary"]))
            folder_offset = game_width + separator_width + rating_width
            painter.drawText(
                detail.adjusted(folder_offset, 0, 0, 0),
                Qt.AlignmentFlag.AlignVCenter,
                folder_separator + folder,
            )
            warning_offset = (
                game_width
                + separator_width
                + rating_width
                + folder_separator_width
                + folder_width
            )
        if hdr_label:
            painter.setPen(QColor(widget_colors(self.parent())["hdr_label"]))
            painter.drawText(
                detail.adjusted(warning_offset, 0, 0, 0),
                Qt.AlignmentFlag.AlignVCenter,
                hdr_label,
            )
            warning_offset += hdr_width
        if warning:
            painter.setPen(QColor(widget_colors(self.parent())["status_warning"]))
            warning_x = detail.left() + warning_offset + 3
            warning_icon = icon("triangle-alert", widget_colors(self.parent())["status_warning"], size=12)
            warning_icon.paint(painter, QRect(warning_x, detail.center().y() - 6, 12, 12))
            painter.drawText(
                detail.adjusted(warning_offset + 13, 0, 0, 0),
                Qt.AlignmentFlag.AlignVCenter,
                warning,
            )
        if metadata_row:
            center = QPointF(
                content_start + 4,
                card.center().y() + optical_y + (2 if compact_card else 0),
            )
        else:
            baseline = (
                detail.top() + (detail.height() - detail_metrics.height()) / 2
                + detail_metrics.ascent()
            )
            ink = detail_metrics.tightBoundingRect(text)
            center_y = baseline + ink.y() + ink.height() / 2 - 1
            center = QPointF(area.left() + 3, center_y)
        verdict_color = widget_colors(self.parent())[{"keep": "status_success", "discard": "status_danger"}.get(
            verdict, "text_muted"
        )]
        if verdict_glyph in {"star", "trash-2"}:
            bounds = QRect(0, 0, 11, 11)
            bounds.moveCenter(center.toPoint())
            icon(verdict_glyph, verdict_color, fill=verdict_glyph == "star", size=11).paint(painter, bounds)
        else:
            painter.setBrush(QColor(verdict_color))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(center, 4, 4)
        if data.get("project_workspace"):
            painter.setFont(detail_font)
            painter.setPen(QColor(widget_colors(self.parent())["text_secondary"]))
            status = QRect(detail.left(), detail.bottom() + 4, detail.width(), detail.height())
            member = data.get("project_member")
            if member:
                icon("folder", widget_colors(self.parent())["text_muted"], size=12).paint(
                    painter, QRect(status.left(), status.center().y() - 6, 12, 12)
                )
                status.adjust(16, 0, 0, 0)
            text = translate("widgets", "In project") if member else translate("widgets", "Outside project")
            if data.get("project_reason"):
                text += " · " + data["project_reason"]
            painter.drawText(
                status, Qt.AlignmentFlag.AlignVCenter,
                detail_metrics.elidedText(text, Qt.TextElideMode.ElideRight, status.width()),
            )
        painter.restore()


class CaptureFolderDelegate(QStyledItemDelegate):
    batchExportRequested = Signal(str)
    _marker_icon_size = 12
    _marker_icon_gap = 4

    @property
    def _card_gap(self):
        return SIZES["folder_card_gap"]

    def __init__(self, view, *, lite=False):
        super().__init__(view)
        self.lite = lite
        self._expanded_folders = set()
        self._pressed_toggle = None
        self._pressed_batch = None
        self._hovered_batch = None
        view.setMouseTracking(True)
        view.viewport().installEventFilter(self)

    def eventFilter(self, watched, event):
        view = self.parent()
        event_type = event.type()
        if event_type == QEvent.Type.Resize and self.lite:
            view.scheduleDelayedItemsLayout()
        elif event_type == QEvent.Type.Leave:
            watched.unsetCursor()
            self._set_hovered_batch(None)
        elif event_type in (
            QEvent.Type.MouseMove, QEvent.Type.MouseButtonPress,
            QEvent.Type.MouseButtonDblClick, QEvent.Type.MouseButtonRelease,
        ):
            point = event.position().toPoint()
            index = view.indexAt(point)
            option = QStyleOptionViewItem()
            view.initViewItemOption(option)
            option.rect = view.visualRect(index)
            over_toggle = index.isValid() and self.toggle_rect(option, index).contains(point)
            over_batch = index.isValid() and self.batch_rect(option, index).contains(point)
            enabled_batch = over_batch and index.data(FOLDER_ROLE)["batch"]
            if event_type == QEvent.Type.MouseMove:
                self._set_hovered_batch(index if enabled_batch else None)
                if over_toggle or enabled_batch:
                    watched.setCursor(Qt.CursorShape.PointingHandCursor)
                else:
                    watched.unsetCursor()
            elif event.button() == Qt.MouseButton.LeftButton:
                # Forward before QListWidget can change the current item on press.
                if event_type == QEvent.Type.MouseButtonRelease:
                    if self._pressed_batch is not None:
                        clicked = enabled_batch and self._pressed_batch == index
                        self._pressed_batch = None
                        watched.update()
                        if clicked:
                            self.batchExportRequested.emit(index.data(Qt.ItemDataRole.UserRole))
                        return True
                    if self._pressed_toggle is not None:
                        if over_toggle:
                            self.editorEvent(event, view.model(), option, index)
                        self._pressed_toggle = None
                        return True
                elif over_toggle:
                    self._pressed_toggle = QPersistentModelIndex(index)
                    return True
                elif over_batch:
                    # A disabled button still keeps the click from selecting its card.
                    self._pressed_batch = QPersistentModelIndex(index)
                    watched.update()
                    return True
        return super().eventFilter(watched, event)

    def _set_hovered_batch(self, index):
        hovered = None if index is None else QPersistentModelIndex(index)
        if hovered != self._hovered_batch:
            self._hovered_batch = hovered
            self.parent().viewport().update()

    def batch_rect(self, option, index):
        """Lite folder cards carry a Batch export button at the right of the top row."""
        if "batch" not in (index.data(FOLDER_ROLE) or {}):
            return QRect()
        card = self.card_rect(option)
        metrics = QFontMetrics(font("sm", "semibold", base=option.font))
        width = (metrics.horizontalAdvance(translate("widgets", "Batch export"))
                 + 2 * SIZES["folder_button_pad_x"])
        height = QFontMetrics(font("md", "semibold", base=option.font)).height() + 2
        return QRect(card.right() - SIZES["folder_card_pad_x"] - width,
                     card.top() + SIZES["folder_card_pad_top"] - 1, width, height)

    def status_right(self, option, index):
        batch = self.batch_rect(option, index)
        if batch.isEmpty():
            return self.card_rect(option).right() - SIZES["folder_card_pad_x"]
        return batch.left() - SIZES["folder_button_gap"]

    def editorEvent(self, event, model, option, index):
        if (self._pressed_toggle == index
                and event.type() == QEvent.Type.MouseButtonRelease
                and event.button() == Qt.MouseButton.LeftButton
                and self.toggle_rect(option, index).contains(event.position().toPoint())):
            folder_id = index.data(Qt.ItemDataRole.UserRole)
            self._expanded_folders.symmetric_difference_update({folder_id})
            self.parent().viewport().unsetCursor()
            self.sizeHintChanged.emit(index)
            return True
        return super().editorEvent(event, model, option, index)

    def visible_games(self, index):
        details = (index.data(FOLDER_ROLE) or {}).get("game_details") or []
        visible = []
        grey_count = 0
        for detail in details:
            if detail.get("name") is not None and detail.get("color") is None:
                grey_count += 1
                if grey_count > 3:
                    continue
            visible.append(detail)
        hidden_count = grey_count - 3
        if hidden_count <= 0:
            return details, ""
        if index.data(Qt.ItemDataRole.UserRole) in self._expanded_folders:
            return details, translate("widgets", "Show fewer")
        if hidden_count == 1:
            return visible, translate("widgets", "+1 more game")
        return visible, translate("widgets", "+{count} more games").format(count=hidden_count)

    @staticmethod
    def _rows_top(breakdown_top):
        return breakdown_top + 2 * SIZES["folder_bar_gap"] + SIZES["folder_bar"]

    @staticmethod
    def _game_name_left(left):
        return left + SIZES["folder_swatch"] + 8

    def _toggle_row(self, metrics, left, rows_top, right, visible_count):
        name_left = self._game_name_left(left)
        top = rows_top + visible_count * (metrics.height() + line_gap("folder_row_gap"))
        return QRect(name_left, top, max(0, right - name_left), metrics.height())

    def toggle_rect(self, option, index):
        visible, caption = self.visible_games(index)
        if not caption:
            return QRect()
        card = self.card_rect(option)
        metrics = QFontMetrics(font("sm", base=option.font))
        path_height = QFontMetrics(font("md", "semibold", base=option.font)).height()
        breakdown_top = (card.top() + SIZES["folder_card_pad_top"] + path_height
                         + line_gap("folder_card_line_gap") + metrics.height())
        text_rect = self._toggle_row(
            metrics, card.left() + SIZES["folder_card_pad_x"], self._rows_top(breakdown_top),
            card.right() - SIZES["folder_card_pad_x"], len(visible),
        )
        return QRect(card.left(), text_rect.top(), card.width(), text_rect.height())

    def sizeHint(self, option, index):
        path_height = QFontMetrics(font("md", "semibold", base=option.font)).height()
        summary_height = QFontMetrics(font("sm", base=option.font)).height()
        details, caption = self.visible_games(index)
        if details:
            detail_height = self._rows_top(0) + (len(details) + bool(caption)) * (
                summary_height + line_gap("folder_row_gap")
            )
        else:
            detail_height = line_gap("folder_card_line_gap") + QFontMetrics(font("xs", base=option.font)).height()
        return QSize(100, SIZES["folder_card_pad_top"] + path_height + line_gap("folder_card_line_gap")
                     + summary_height + detail_height + SIZES["folder_card_pad_bottom"] + self._card_gap)

    def card_rect(self, option):
        return option.rect.adjusted(1, 1, -1, 1 - self._card_gap)

    def title_layout(self, option, index):
        data = index.data(FOLDER_ROLE) or {}
        row = self.card_rect(option)
        path_metrics = QFontMetrics(font("md", "semibold", base=option.font))
        summary_metrics = QFontMetrics(font("sm", base=option.font))
        status = data.get("status", "")
        status_width = summary_metrics.horizontalAdvance(status) + (14 if status else 0)
        left = row.left() + SIZES["folder_card_pad_x"]
        right = self.status_right(option, index)
        gap = 8
        width = max(0, right - left - status_width - gap)
        recorder = recorder_source(data.get("source"))
        marker_width = 0
        if recorder:
            marker_width = (
                self._marker_icon_size + self._marker_icon_gap
                + summary_metrics.horizontalAdvance(recorder.display_name)
            )
        show_marker = 0 < marker_width <= width
        if show_marker:
            width = max(0, width - marker_width - gap)
        title = QRect(left, row.top() + SIZES["folder_card_pad_top"], width, path_metrics.height())
        source = data.get("path", str(index.data()))
        path = path_metrics.elidedText(source, Qt.TextElideMode.ElideMiddle, width)
        if self.lite and path != source:
            split = max(source.rfind("\\"), source.rfind("/"))
            tail = source[split:] if split >= 0 else ""
            tail_width = path_metrics.horizontalAdvance(tail)
            if tail and tail_width + path_metrics.horizontalAdvance("…") <= width:
                prefix = path_metrics.elidedText(source[:split], Qt.TextElideMode.ElideRight, width - tail_width)
                path = f"{prefix or '…'}{tail}"
        marker = QRect()
        if show_marker:
            marker_x = title.left() + (path_metrics.horizontalAdvance(path) + gap if path else 0)
            marker = QRect(marker_x, title.top(), marker_width, title.height())
        return title, path, marker

    def helpEvent(self, event, view, option, index):
        if event is not None and event.type() == QEvent.Type.ToolTip:
            _, _, marker = self.title_layout(option, index)
            if marker.contains(event.pos()):
                recorder = recorder_source(index.data(FOLDER_ROLE)["source"])
                QToolTip.showText(
                    event.globalPos(), translate("widgets", recorder.found_hint), view.viewport(), marker
                )
                return True
        return super().helpEvent(event, view, option, index)

    def paint(self, painter, option, index):
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        data = index.data(FOLDER_ROLE) or {}
        row = self.card_rect(option)
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)
        focused = bool(option.state & QStyle.StateFlag.State_HasFocus)
        fill = QColor(widget_colors(self.parent())["surface_hover" if hovered and not selected else "surface_raised"])
        border = QColor(widget_colors(self.parent())["focus" if focused else "border_panel"])
        if selected:
            border = QColor(widget_colors(self.parent())["accent_default"])
            fill = QColor(*(round(base * 0.93 + tint * 0.07)
                            for base, tint in zip(fill.getRgb(), border.getRgb())))
        painter.setBrush(fill)
        painter.setPen(border)
        bounds = QRectF(row).adjusted(0.5, 0.5, -0.5, -0.5)
        painter.drawRoundedRect(bounds, RADII["structural"], RADII["structural"])

        left = row.left() + SIZES["folder_card_pad_x"]
        right = row.right() - SIZES["folder_card_pad_x"]
        path_font = font("md", "semibold", base=option.font)
        summary_font = font("sm", base=option.font)
        detail_font = font("xs", base=option.font)
        path_metrics = QFontMetrics(path_font)
        summary_metrics = QFontMetrics(summary_font)
        detail_metrics = QFontMetrics(detail_font)
        top = row.top() + SIZES["folder_card_pad_top"]

        status = data.get("status", "")
        status_width = summary_metrics.horizontalAdvance(status)
        status_rect = QRect(self.status_right(option, index) - status_width, top,
                            status_width, path_metrics.height())
        painter.setFont(summary_font)
        painter.setPen(QColor(widget_colors(self.parent())["text_secondary"]))
        painter.drawText(status_rect, Qt.AlignmentFlag.AlignVCenter, status)
        if status:
            dot_color = "status_success" if data.get("enabled") else "status_warning"
            painter.setBrush(QColor(widget_colors(self.parent())[dot_color]))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QPointF(status_rect.left() - 8, status_rect.center().y()), 3, 3)

        self._paint_batch_button(painter, option, index)

        title, path, marker = self.title_layout(option, index)
        painter.setFont(path_font)
        painter.setPen(QColor(widget_colors(self.parent())["text_primary"]))
        painter.drawText(title, Qt.AlignmentFlag.AlignVCenter, path)
        if not marker.isEmpty():
            size = self._marker_icon_size
            marker_color = widget_colors(self.parent())["text_secondary"]
            icon("radar", marker_color, size=size).paint(
                painter, QRect(marker.left(), marker.top() + (marker.height() - size) // 2, size, size),
            )
            painter.setFont(summary_font)
            painter.setPen(QColor(marker_color))
            painter.drawText(
                marker.adjusted(size + self._marker_icon_gap, 0, 0, 0),
                Qt.AlignmentFlag.AlignVCenter, recorder_source(data["source"]).display_name,
            )

        summary_top = top + path_metrics.height() + line_gap("folder_card_line_gap")
        painter.setFont(summary_font)
        painter.setPen(QColor(widget_colors(self.parent())["text_secondary"]))
        summary_new = data.get("summary_new", "")
        summary_new_width = summary_metrics.horizontalAdvance(summary_new)
        summary_width = max(0, right - left - summary_new_width)
        painter.drawText(
            QRect(left, summary_top, summary_width, summary_metrics.height()),
            Qt.AlignmentFlag.AlignVCenter,
            summary_metrics.elidedText(
                data.get("summary", ""), Qt.TextElideMode.ElideRight, summary_width
            ),
        )
        if summary_new:
            painter.setPen(QColor(widget_colors(self.parent())["accent_default"]))
            painter.drawText(
                QRect(right - summary_new_width, summary_top, summary_new_width, summary_metrics.height()),
                Qt.AlignmentFlag.AlignVCenter,
                summary_new,
            )
        game_details = data.get("game_details")
        if game_details:
            painter.setFont(summary_font)
            self._paint_breakdown(
                painter, index, game_details, summary_metrics, left, summary_top + summary_metrics.height(), right
            )
        else:
            detail_top = summary_top + summary_metrics.height() + line_gap("folder_card_line_gap")
            painter.setFont(detail_font)
            painter.setPen(QColor(widget_colors(self.parent())["text_muted"]))
            painter.drawText(
                QRect(left, detail_top, right - left, detail_metrics.height()),
                Qt.AlignmentFlag.AlignVCenter,
                detail_metrics.elidedText(
                    data.get("details", ""), Qt.TextElideMode.ElideRight, right - left
                ),
            )
        painter.restore()

    def _paint_batch_button(self, painter, option, index):
        rect = self.batch_rect(option, index)
        if rect.isEmpty():
            return
        colors = widget_colors(self.parent())
        fill, text = "accent_default", "text_inverse"
        if not index.data(FOLDER_ROLE)["batch"]:
            fill, text = "surface_pressed", "text_disabled"
        elif self._pressed_batch == index:
            fill = "accent_pressed"
        elif self._hovered_batch == index:
            fill = "accent_hover"
        painter.save()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(colors[fill]))
        painter.drawRoundedRect(QRectF(rect), RADII["control"], RADII["control"])
        painter.setFont(font("sm", "semibold", base=option.font))
        painter.setPen(QColor(colors[text]))
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, translate("widgets", "Batch export"))
        painter.restore()

    def game_rows(self, details, metrics, left, top, right):
        """Lay out the per-game breakdown: one row per game below the share bar."""
        row_height = metrics.height() + line_gap("folder_row_gap")
        size_width = max((metrics.horizontalAdvance(detail.get("size", "")) for detail in details), default=0)
        change_width = max((metrics.horizontalAdvance(self.change_text(detail)) for detail in details), default=0)
        count_width = max((metrics.horizontalAdvance(str(detail.get("count", ""))) for detail in details), default=0)
        size_rect_left = right - size_width
        change_left = size_rect_left - (SIZES["folder_column_gap"] + change_width if change_width else 0)
        count_left = change_left - SIZES["folder_column_gap"] - count_width
        name_left = self._game_name_left(left)
        rows = []
        for index, detail in enumerate(details):
            row_top = top + index * row_height
            rows.append((detail, {
                "row": QRect(left, row_top, right - left, metrics.height()),
                "swatch": QRect(left, row_top + (metrics.height() - SIZES["folder_swatch"]) // 2,
                                SIZES["folder_swatch"], SIZES["folder_swatch"]),
                "name": QRect(name_left, row_top, max(0, count_left - 12 - name_left), metrics.height()),
                "count": QRect(count_left, row_top, count_width, metrics.height()),
                "change": QRect(change_left, row_top, change_width, metrics.height()),
                "size": QRect(size_rect_left, row_top, size_width, metrics.height()),
            }))
        return rows

    @staticmethod
    def change_text(detail):
        parts = []
        if detail.get("new"):
            parts.append(f"+{detail['new']}")
        if detail.get("deleted"):
            parts.append(f"−{detail['deleted']}")
        return " ".join(parts)

    def _paint_breakdown(self, painter, index, details, metrics, left, top, right):
        colors = widget_colors(self.parent())

        def swatch_color(detail):
            key = detail.get("color")
            if key and key in colors:
                return QColor(colors[key])
            color = QColor(colors["text_muted"])
            color.setAlpha(110 if detail.get("name") is None else 200)
            return color

        bar = QRect(left, top + SIZES["folder_bar_gap"], right - left, SIZES["folder_bar"])
        painter.fillRect(bar, QColor(colors["surface_pressed"]))
        total = sum(detail.get("count", 0) for detail in details)
        x = float(bar.left())
        for detail in details:
            if not total or not detail.get("count"):
                continue
            width = bar.width() * detail["count"] / total
            painter.fillRect(QRectF(x, bar.top(), width, bar.height()), swatch_color(detail))
            x += width
        rows_top = self._rows_top(top)
        visible, caption = self.visible_games(index)
        for detail, rects in self.game_rows(visible, metrics, left, rows_top, right):
            painter.fillRect(rects["swatch"], swatch_color(detail))
            painter.setPen(QColor(colors["text_primary" if detail.get("name") is not None else "text_muted"]))
            painter.drawText(
                rects["name"], Qt.AlignmentFlag.AlignVCenter,
                metrics.elidedText(detail.get("label", ""), Qt.TextElideMode.ElideRight, rects["name"].width()),
            )
            painter.setPen(QColor(colors["text_primary"]))
            painter.drawText(rects["count"], Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                             str(detail.get("count", "")))
            if detail.get("new") and detail.get("deleted"):
                new_text = f"+{detail['new']}"
                painter.setPen(QColor(colors["accent_default"]))
                painter.drawText(rects["change"], Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, new_text)
                painter.setPen(QColor(colors["status_danger"]))
                painter.drawText(rects["change"], Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                                 f"−{detail['deleted']}")
            elif detail.get("new") or detail.get("deleted"):
                painter.setPen(QColor(colors["accent_default" if detail.get("new") else "status_danger"]))
                painter.drawText(rects["change"], Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                                 self.change_text(detail))
            painter.setPen(QColor(colors["text_muted"]))
            painter.drawText(rects["size"], Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                             detail.get("size", ""))
        if caption:
            rect = self._toggle_row(metrics, left, rows_top, right, len(visible))
            size = SIZES["icon_xs"]
            gap = line_gap("folder_row_gap")
            text = metrics.elidedText(caption, Qt.TextElideMode.ElideRight, max(0, rect.width() - size - gap))
            accent = colors["accent_default"]
            painter.setPen(QColor(accent))
            painter.drawText(rect, Qt.AlignmentFlag.AlignVCenter, text)
            if text:
                x = rect.left() + metrics.horizontalAdvance(text) + gap
                chevron = "chevron-up" if index.data(Qt.ItemDataRole.UserRole) in self._expanded_folders else "chevron-down"
                icon(chevron, accent, size=size).paint(
                    painter, QRect(x, rect.top() + (rect.height() - size) // 2, size, size),
                )

class Rating(QWidget):
    changed = Signal(object)

    def __init__(self):
        super().__init__()
        self.value = None
        self.preview = None
        self.command_preview = None
        self.step = SIZES["rating"] + SIZES["rating_gap"]
        self.setFixedSize(self.step * 5, SIZES["toolbar"])
        self.setMouseTracking(True)
        self.setAccessibleName(translate("widgets", "Rating, one to five stars; right-click to clear"))
        self.setToolTip(translate("widgets", "Click a star to rate · Right-click to clear") + " · R then 1–5")

    def paintEvent(self, event):
        painter = QPainter(self)
        pending = self.command_preview is not None and self.preview is None
        value = (
            self.preview
            if self.preview is not None
            else (self.command_preview if pending else (self.value or 0))
        )
        for position in range(5):
            color = "rating_hover" if self.preview is not None else "rating_filled"
            tint = COLORS[color if position < value else "rating_empty"]
            if pending and position < value:
                tint = COLORS["rating_pending_low"]
            icon(
                "star",
                tint,
                fill=position < value,
                size=SIZES["rating"],
            ).paint(painter, QRect(position * self.step + 2, 5, SIZES["rating"], SIZES["rating"]))

    def mouseMoveEvent(self, event):
        self.preview = min(5, max(1, int(event.position().x()) // self.step + 1))
        self.update()

    def leaveEvent(self, event):
        self.preview = None
        self.update()

    def mousePressEvent(self, event):
        self.changed.emit(
            None
            if event.button() == Qt.MouseButton.RightButton
            else min(5, max(1, int(event.position().x()) // self.step + 1))
        )
