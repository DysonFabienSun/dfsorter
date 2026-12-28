"""Compact header and filename summary for the Lite Browse Share panel."""

from html import escape
from ntpath import basename

from PySide6.QtCore import QCoreApplication, QEvent, QPoint, QPointF, QRect, QSize, Qt, Signal
from PySide6.QtGui import QActionGroup, QColor, QFontMetrics, QFontMetricsF, QPainter, QPalette
from PySide6.QtWidgets import (
    QLabel,
    QMenu,
    QPushButton,
    QSizePolicy,
    QStyle,
    QStyleOptionButton,
    QStylePainter,
    QToolTip,
    QWidget,
)

from .share_picture import NO_BARS, ORIGINAL, STRETCHED, PictureRequest
from .share_profiles import share_quality
from .theme import SIZES, mono_font, role, widget_colors
from .widgets import (
    TextBaselineLayout,
    centered_baseline,
    icon,
    panel_heading,
    panel_heading_icon,
    set_icon,
    tool,
)

translate = QCoreApplication.translate


class ShareHeaderLayout(TextBaselineLayout):
    def setGeometry(self, rect):
        self.parentWidget().fit_row(rect.width())
        super().setGeometry(rect)


class ShareBarHeader(QWidget):
    toggled = Signal()

    def __init__(self, share_button, picture_tag, hdr_flag):
        super().__init__()
        self.setMinimumHeight(SIZES['lite_share_header'])
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.share_button = share_button
        self.picture_tag = picture_tag
        self.hdr_flag = hdr_flag
        self.share_button.setCursor(Qt.CursorShape.ArrowCursor)
        row = ShareHeaderLayout(self)
        padding = SIZES["lite_heading_inset"]
        row.setContentsMargins(padding, 0, padding, 0)
        row.setSpacing(8)
        self.heading_icon = panel_heading_icon("share-2")
        row.addWidget(self.heading_icon)
        self.heading = panel_heading(translate("browse_share", "Share"), lite=True)
        row.addWidget(self.heading)
        self.range_label = QLabel()
        self.full_range = ""
        self.time_span = ""
        row.addWidget(self.range_label)
        row.addWidget(picture_tag, 0, Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(hdr_flag, 0, Qt.AlignmentFlag.AlignVCenter)
        self.arrow = QLabel("→")
        role(self.arrow, "muted")
        row.addWidget(self.arrow)
        self.summary = ShareBarSummary()
        summary_policy = self.summary.sizePolicy()
        summary_policy.setRetainSizeWhenHidden(True)
        self.summary.setSizePolicy(summary_policy)
        row.addWidget(self.summary, 1)
        row.addWidget(share_button, 0, Qt.AlignmentFlag.AlignVCenter)
        self.chevron = tool(
            "chevron-down", translate("browse_share", "Show share options"), self.toggled.emit
        )
        self.chevron.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        row.addWidget(self.chevron, 0, Qt.AlignmentFlag.AlignVCenter)
        row.align_to(
            self.heading,
            text=(self.range_label, self.arrow, self.summary),
            controls=(self.heading_icon, picture_tag, hdr_flag, self.share_button, self.chevron),
        )

    def set_range(self, label, time_span=""):
        if (label, time_span) != (self.full_range, self.time_span):
            self.full_range = label
            self.time_span = time_span
            self.range_label.setAccessibleName(label)
            self.layout().invalidate()
            self.fit_row(self.width())

    def fit_row(self, width):
        tag = self.picture_tag
        flag = self.hdr_flag
        has_picture = not tag.isHidden()
        has_hdr = not flag.isHidden()
        label = self.full_range
        arrow_visible = True
        if has_picture or has_hdr:
            row = self.layout()
            margins = row.contentsMargins()
            fixed = (self.heading_icon, self.heading, self.arrow, self.share_button, self.chevron)
            gaps = 6 + has_picture + has_hdr
            room = width - margins.left() - margins.right() - gaps * row.spacing()
            room -= sum(widget.sizeHint().width() for widget in fixed)
            metrics = self.range_label.fontMetrics()
            full_room = room - metrics.horizontalAdvance(label)
            flag_width = flag.label_width(flag.LABEL) if has_hdr else 0
            choice_width = tag.label_width(include_size=False) if has_picture else 0
            if has_picture:
                tag.set_size_visible(full_room >= tag.label_width(include_size=True) + flag_width)
            if self.time_span and full_room < choice_width + flag_width:
                label = self.time_span
            summary_room = room - metrics.horizontalAdvance(label)
            if has_hdr:
                short = summary_room < choice_width + flag_width
                flag.set_short(short)
                summary_room -= flag.sizeHint().width()
            if has_picture:
                summary_room -= tag.sizeHint().width()
            folder, _, name, suffix = self.summary.visible_text(summary_room)
            arrow_visible = bool(folder.strip("…") or name.strip("…") or suffix)
        if self.range_label.text() != label:
            self.range_label.setText(label)
            self.range_label.setToolTip(self.full_range if label != self.full_range else "")
        if self.arrow.isHidden() == arrow_visible:
            self.arrow.setVisible(arrow_visible)
            self.summary.setVisible(arrow_visible)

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
            and (self.picture_tag.isHidden() or not self.picture_tag.geometry().contains(point))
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

    def summary_font(self):
        return self.name_font if self.name else self.font()

    def sizeHint(self):
        metrics = QFontMetrics(self.summary_font(), self)
        return QSize(metrics.horizontalAdvance(self.filename()), self.minimumSizeHint().height())

    def minimumSizeHint(self):
        metrics = self.fontMetrics()
        name_metrics = QFontMetrics(self.name_font, self)
        ascent = max(metrics.ascent(), name_metrics.ascent())
        descent = max(metrics.descent(), name_metrics.descent())
        return QSize(0, ascent + descent)

    def visible_text(self, width=None):
        width = self.width() if width is None else width
        if width <= 0:
            return "", "", "", ""
        metrics = self.fontMetrics()
        name_metrics = QFontMetrics(self.summary_font(), self)
        separator = "  ·  "
        suffix = ".mp4" if self.name else ""
        name = self.name or translate("browse_share", "No title")
        name_width = width
        folder = ""
        minimum_name_width = name_metrics.horizontalAdvance("…" + suffix)
        if self.folder:
            available = width - metrics.horizontalAdvance(separator)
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
        baseline = centered_baseline(QFontMetrics(normal, self), self.height())
        left = 0
        for value, text_font, color in (
            (folder, normal, primary),
            (separator, normal, muted),
            (name, self.summary_font(), primary if self.name else muted),
            (suffix, self.name_font, muted),
        ):
            painter.setFont(text_font)
            painter.setPen(QColor(color))
            painter.drawText(QPoint(left, baseline), value)
            left += QFontMetrics(text_font, self).horizontalAdvance(value)

    def event(self, event):
        if event.type() == QEvent.Type.ToolTip:
            folder, separator, name, suffix = self.visible_text()
            offset = event.pos().x()
            metrics = self.fontMetrics()
            folder_width = metrics.horizontalAdvance(folder)
            name_start = folder_width + metrics.horizontalAdvance(separator)
            name_width = QFontMetrics(self.name_font, self).horizontalAdvance(name + suffix)
            if offset < folder_width:
                tip = self.folder
            elif name_start <= offset < name_start + name_width:
                tip = self.filename()
            else:
                return super().event(event)
            QToolTip.showText(event.globalPos(), f"<p>{escape(tip)}</p>", self)
            return True
        return super().event(event)

CAPSULE_HEIGHT = 20
CAPSULE_PADDING = 16


def draw_capsule_text(widget, painter, label, left):
    ratio = painter.device().devicePixelRatioF()
    # Center the capitals and digits instead of the font's line box.
    cap_height = QFontMetricsF(widget.font(), widget).capHeight()
    baseline = round((widget.height() + cap_height) * ratio / 2) / ratio
    painter.drawText(QPointF(left, baseline), label)


class HdrFlag(QLabel):
    LABEL = "HDR → SDR"

    def __init__(self):
        super().__init__(self.LABEL)
        self.setFixedHeight(CAPSULE_HEIGHT)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setAccessibleName(self.LABEL)
        self.hide()

    def set_summary(self, summary):
        self.setToolTip(summary)
        self.setAccessibleDescription(summary)
        self.setVisible(bool(summary))

    def set_short(self, short):
        label = "SDR" if short else self.LABEL
        if self.text() != label:
            self.setText(label)

    def label_width(self, label):
        return self.fontMetrics().horizontalAdvance(label) + CAPSULE_PADDING

    def sizeHint(self):
        return QSize(self.label_width(self.text()), self.height())

    def minimumSizeHint(self):
        return self.sizeHint()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = QColor(widget_colors(self)["hdr_label"])
        fill = QColor(color)
        fill.setAlphaF(0.14)
        painter.setPen(color)
        painter.setBrush(fill)
        radius = (self.height() - 1) / 2
        painter.drawRoundedRect(self.rect().toRectF().adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)
        width = self.fontMetrics().horizontalAdvance(self.text())
        draw_capsule_text(self, painter, self.text(), (self.width() - width) // 2)


class PictureTag(QPushButton):
    CHEVRON_SIZE = 12
    CHEVRON_GAP = 6
    CONTENT_PADDING = CAPSULE_PADDING

    availability_changed = Signal(bool)

    def __init__(self, window, *, compact=False):
        super().__init__()
        self.window = window
        self.compact = compact
        self.show_size = True
        self.ticket = None
        self.game = None
        self.picture = None
        self.choice = ORIGINAL
        self.explicit_choice = False
        self.setObjectName("sharePictureTag")
        self.setFixedHeight(CAPSULE_HEIGHT)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAutoDefault(False)
        self.clicked.connect(self.open_choices)
        self.window.picture_worker.ready.connect(self._ready)
        self.hide()

    def load(self, clip):
        if self.ticket is not None:
            self.window.picture_worker.discard(self.ticket)
        self.picture = None
        self.choice = ORIGINAL
        self.explicit_choice = False
        self.update_game(clip.get("game") if clip else None)
        self.ticket = object() if clip else None
        self.refresh()
        if clip:
            self.window.picture_worker.request(self.ticket, clip["source_path"])

    def update_game(self, name):
        game = self.window.registry.game(name)
        name = game.name if game else name
        if self.game == name:
            return
        self.game = name
        if self.picture is not None and not self.explicit_choice:
            self.choice = self.picture.initial_choice(self.game in self._remembered_games())
            self.refresh()

    def _remembered_games(self):
        games = self.window.settings.get("share_stretch_games")
        return set(games) if isinstance(games, list) and all(
            isinstance(game, str) and game for game in games
        ) else set()

    def _ready(self, ticket, picture):
        if ticket is not self.ticket:
            return
        self.ticket = None
        self.picture = picture
        self.choice = picture.initial_choice(self.game in self._remembered_games()) if picture else ORIGINAL
        self.refresh()

    def request(self):
        if self.ticket is not None:
            return PictureRequest(remember_stretch=self.game in self._remembered_games())
        return PictureRequest(self.choice, self.picture)

    @staticmethod
    def choice_label(choice):
        if choice == STRETCHED:
            return translate("browse_share", "Stretched to 16:9")
        if choice == NO_BARS:
            return translate("browse_share", "No black bars")
        return translate("browse_share", "Original")

    def size_label(self, choice):
        quality = share_quality(self.window.settings.get("share_quality"))
        width, height = self.picture.output_size(choice, quality)
        return f"{width}×{height}"

    def refresh(self):
        visible = self.picture is not None and len(self.picture.choices()) > 1
        self.setVisible(visible)
        if visible:
            label, size = self.choice_label(self.choice), self.size_label(self.choice)
            self.setText(f"{label} · {size}")
            self.setAccessibleName(f"{label} · {size}")
            self.setToolTip(translate(
                "browse_share", "Picture of the shared clip: {choice} · {size}",
            ).format(choice=label, size=size))
            self.setProperty("pictureAdjusted", self.choice != ORIGINAL)
            self.style().unpolish(self)
            self.style().polish(self)
        self.availability_changed.emit(visible)

    def minimumSizeHint(self):
        if self.compact:
            return QSize(0, self.height())
        return self.sizeHint()

    def label_width(self, *, include_size):
        label = self.text() if include_size else self.choice_label(self.choice)
        return self.fontMetrics().horizontalAdvance(label) + self._chrome_width()

    def _chrome_width(self):
        return self.CONTENT_PADDING + self.CHEVRON_GAP + self.CHEVRON_SIZE

    def set_size_visible(self, visible):
        if visible != self.show_size:
            self.show_size = visible
            self.updateGeometry()
            self.update()

    def sizeHint(self):
        return QSize(self.label_width(include_size=self.show_size), self.height())

    def paintEvent(self, event):
        painter = QStylePainter(self)
        option = QStyleOptionButton()
        self.initStyleOption(option)
        label = option.text
        option.text = ""
        painter.drawControl(QStyle.ControlElement.CE_PushButton, option)
        metrics = self.fontMetrics()
        if self.compact and (not self.show_size or self.width() < self.sizeHint().width()):
            label = metrics.elidedText(
                self.choice_label(self.choice), Qt.TextElideMode.ElideRight,
                max(0, self.width() - self._chrome_width()),
            )
        width = metrics.horizontalAdvance(label)
        start = (self.width() - width - self.CHEVRON_GAP - self.CHEVRON_SIZE) // 2
        group = QPalette.ColorGroup.Active if self.isEnabled() else QPalette.ColorGroup.Disabled
        text_color = option.palette.color(group, QPalette.ColorRole.ButtonText)
        painter.setPen(text_color)
        ratio = painter.device().devicePixelRatioF()
        draw_capsule_text(self, painter, label, start)

        size = self.CHEVRON_SIZE
        disclosure = QRect(start + width + self.CHEVRON_GAP, (self.height() - size) // 2, size, size)
        icon("chevron-down", text_color.name(), size=size, dpr=ratio, tint_stroke=True).paint(
            painter, disclosure,
        )

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.click()
            return
        super().keyPressEvent(event)

    def open_choices(self):
        if self.picture is None:
            return
        menu = QMenu(self)
        group = QActionGroup(menu)
        ticket = self.picture
        for choice in self.picture.choices():
            action = menu.addAction(f"{self.choice_label(choice)} · {self.size_label(choice)}")
            action.setCheckable(True)
            action.setChecked(choice == self.choice)
            group.addAction(action)
            action.triggered.connect(
                lambda checked, value=choice: self.choose(value) if self.picture is ticket else None
            )
        menu.aboutToHide.connect(menu.deleteLater)
        menu.popup(self.mapToGlobal(QPoint(0, self.height())))

    def choose(self, choice):
        if not self.isEnabled() or not self.picture or choice not in self.picture.choices():
            return
        self.choice = choice
        self.explicit_choice = True
        if self.game and STRETCHED in self.picture.choices():
            games = self._remembered_games()
            if choice == STRETCHED:
                games.add(self.game)
            else:
                games.discard(self.game)
            self.window.settings["share_stretch_games"] = sorted(games)
            self.window.save_settings()
        self.refresh()
