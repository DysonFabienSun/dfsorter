"""Compact header and filename summary for the Lite Browse Share panel."""

from html import escape
from ntpath import basename

from PySide6.QtCore import QCoreApplication, QEvent, QPoint, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFontMetrics, QPainter
from PySide6.QtWidgets import QHBoxLayout, QLabel, QToolTip, QWidget

from .theme import SIZES, mono_font, role, widget_colors
from .widgets import panel_heading, panel_heading_icon, set_icon, tool

translate = QCoreApplication.translate


class ShareBarHeader(QWidget):
    toggled = Signal()

    def __init__(self, share_button):
        super().__init__()
        self.setMinimumHeight(SIZES['lite_share_header'])
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.share_button = share_button
        self.share_button.setCursor(Qt.CursorShape.ArrowCursor)
        row = QHBoxLayout(self)
        padding = SIZES["lite_heading_inset"]
        row.setContentsMargins(padding, 0, padding, 0)
        row.setSpacing(8)
        self.heading_icon = panel_heading_icon("share-2")
        row.addWidget(self.heading_icon)
        self.heading = panel_heading(translate("browse_share", "Share"), lite=True)
        row.addWidget(self.heading)
        self.range_label = QLabel()
        row.addWidget(self.range_label)
        self.arrow = QLabel("→")
        role(self.arrow, "muted")
        row.addWidget(self.arrow)
        self.summary = ShareBarSummary()
        row.addWidget(self.summary, 1)
        row.addWidget(share_button, 0, Qt.AlignmentFlag.AlignVCenter)
        self.chevron = tool(
            "chevron-down", translate("browse_share", "Show share options"), self.toggled.emit
        )
        self.chevron.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        row.addWidget(self.chevron, 0, Qt.AlignmentFlag.AlignVCenter)
        self.align_heading()

    def align_heading(self):
        reference = self.range_label.fontMetrics()
        heading = self.heading.fontMetrics()
        offset = ((reference.ascent() - reference.descent())
                  - (heading.ascent() - heading.descent()))
        self.heading.setContentsMargins(0, max(0, offset), 0, max(0, -offset))

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.FontChange:
            self.align_heading()

    def set_expanded(self, expanded):
        label = (
            translate("browse_share", "Hide share options")
            if expanded
            else translate("browse_share", "Show share options")
        )
        set_icon(self.chevron, "chevron-up" if expanded else "chevron-down")
        self.chevron.setAccessibleName(label)
        self.chevron.setToolTip(label)

    def mouseReleaseEvent(self, event):
        point = event.position().toPoint()
        if (
            event.button() == Qt.MouseButton.LeftButton and self.rect().contains(point)
            and not self.share_button.geometry().contains(point)
            and not self.chevron.geometry().contains(point)
        ):
            self.toggled.emit()
            event.accept()
            return
        super().mouseReleaseEvent(event)


class ShareBarSummary(QWidget):
    """Elide the folder down to its last segment before eliding the name."""

    def __init__(self):
        super().__init__()
        self.folder = ""
        self.name = ""
        self.name_font = mono_font()
        self.setAccessibleName(translate("browse_share", "No title"))

    def set_summary(self, folder, name):
        if (folder, name) != (self.folder, self.name):
            self.folder, self.name = folder, name
            self.setAccessibleName(f"{folder} · {self.filename()}" if folder else self.filename())
            self.updateGeometry()
            self.update()

    def filename(self):
        return f"{self.name}.mp4" if self.name else translate("browse_share", "No title")

    def sizeHint(self):
        metrics = QFontMetrics(self.name_font)
        return QSize(metrics.horizontalAdvance(self.filename()), self.minimumSizeHint().height())

    def minimumSizeHint(self):
        metrics = self.fontMetrics()
        name_metrics = QFontMetrics(self.name_font)
        ascent = max(metrics.ascent(), name_metrics.ascent())
        descent = max(metrics.descent(), name_metrics.descent())
        return QSize(0, ascent + descent)

    def visible_text(self):
        metrics = self.fontMetrics()
        name_metrics = QFontMetrics(self.name_font)
        separator = "  ·  "
        suffix = ".mp4" if self.name else ""
        name = self.name or translate("browse_share", "No title")
        name_width = self.width()
        folder = ""
        minimum_name_width = name_metrics.horizontalAdvance("…" + suffix)
        if self.folder:
            available = self.width() - metrics.horizontalAdvance(separator)
            natural_name = name_metrics.horizontalAdvance(name + suffix)
            last_segment = basename(self.folder.rstrip("\\/"))
            folder_floor = f"…\\{last_segment}" if last_segment and last_segment != self.folder else self.folder
            floor_width = min(
                metrics.horizontalAdvance(folder_floor),
                max(metrics.horizontalAdvance("…"), available - minimum_name_width),
            )
            folder_width = max(floor_width, available - natural_name)
            folder = self.folder
            if metrics.horizontalAdvance(folder) > folder_width:
                middle = metrics.elidedText(folder, Qt.TextElideMode.ElideMiddle, folder_width)
                if folder_width > floor_width and middle.endswith(("\\" + last_segment, "/" + last_segment)):
                    folder = middle
                else:
                    folder = metrics.elidedText(folder_floor, Qt.TextElideMode.ElideRight, folder_width)
            name_width = available - metrics.horizontalAdvance(folder)
        if name_width < minimum_name_width:
            suffix = ""
        name_width -= name_metrics.horizontalAdvance(suffix)
        displayed_name = name
        if name_metrics.horizontalAdvance(name) > name_width:
            displayed_name = name_metrics.elidedText(name, Qt.TextElideMode.ElideRight, max(0, name_width))
        return folder, separator if folder else "", displayed_name, suffix if displayed_name else ""

    def paintEvent(self, event):
        folder, separator, name, suffix = self.visible_text()
        normal = self.font()
        primary = widget_colors(self)["text_primary"]
        muted = widget_colors(self)["text_muted"]
        painter = QPainter(self)
        # Match the surrounding vertically centered labels using their font metrics.
        metrics = self.fontMetrics()
        baseline = (self.height() - metrics.height()) // 2 + metrics.ascent()
        left = 0
        for value, text_font, color in (
            (folder, normal, primary),
            (separator, normal, muted),
            (name, self.name_font, primary if self.name else muted),
            (suffix, self.name_font, muted),
        ):
            painter.setFont(text_font)
            painter.setPen(QColor(color))
            painter.drawText(QPoint(left, baseline), value)
            left += QFontMetrics(text_font).horizontalAdvance(value)

    def event(self, event):
        if event.type() == QEvent.Type.ToolTip:
            folder, separator, name, suffix = self.visible_text()
            offset = event.pos().x()
            metrics = self.fontMetrics()
            folder_width = metrics.horizontalAdvance(folder)
            name_start = folder_width + metrics.horizontalAdvance(separator)
            name_width = QFontMetrics(self.name_font).horizontalAdvance(name + suffix)
            if offset < folder_width:
                tip = self.folder
            elif name_start <= offset < name_start + name_width:
                tip = self.filename()
            else:
                return super().event(event)
            QToolTip.showText(event.globalPos(), f"<p>{escape(tip)}</p>", self)
            return True
        return super().event(event)
