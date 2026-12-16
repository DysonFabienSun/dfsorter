from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from itertools import groupby

from PySide6.QtCore import QCoreApplication, QEvent, QLocale, QPoint, QRect, Qt, Signal
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPainterPath
from PySide6.QtWidgets import QSizePolicy, QToolTip, QWidget

from .i18n import active_language
from .theme import COLORS, font, paint_game_color, widget_colors
from .widgets import centered_baseline

translate = QCoreApplication.translate


@dataclass(frozen=True)
class QueueRun:
    start: int
    count: int
    game: str
    first: datetime | None
    last: datetime | None


@dataclass(frozen=True)
class QueueSegment:
    start: int
    count: int
    first: datetime | None
    last: datetime | None
    game: str | None = None
    runs: tuple[QueueRun, ...] = ()


def _dated_bounds(dates):
    dated = [value for value in dates if value is not None]
    return min(dated, default=None), max(dated, default=None)


def _merge_runs(runs, minimum):
    contiguous = []
    for run in runs:
        if contiguous and contiguous[-1].game == run.game:
            before = contiguous.pop()
            first, last = _dated_bounds((before.first, before.last, run.first, run.last))
            run = QueueRun(before.start, before.count + run.count, run.game, first, last)
        contiguous.append(run)

    for short, group in groupby(contiguous, key=lambda run: run.count < minimum):
        if short:
            parts = tuple(group)
            if len(parts) == 1:
                run = parts[0]
                yield QueueSegment(run.start, run.count, run.first, run.last, game=run.game)
                continue
            first, last = _dated_bounds(date for run in parts for date in (run.first, run.last))
            yield QueueSegment(
                parts[0].start, sum(run.count for run in parts), first, last,
                runs=parts,
            )
        else:
            for run in group:
                yield QueueSegment(run.start, run.count, run.first, run.last, game=run.game)


def queue_segments(clips):
    """Build segments from (game, captured) pairs in pending library order."""
    runs = []
    start = 0
    for game, clips_of_game in groupby(clips, key=lambda clip: clip[0] or ""):
        dates = [captured for _game, captured in clips_of_game]
        first, last = _dated_bounds(dates)
        runs.append(QueueRun(start, len(dates), game, first, last))
        start += len(dates)
    return tuple(_merge_runs(runs, minimum=4))


def game_name(game):
    return game or translate("session_queue", "Uncategorized")


def date_span(first, last, format_date, separator):
    labels = [format_date(value.astimezone()) for value in (first, last) if value is not None]
    return separator.join(dict.fromkeys(labels))


def capture_date_label(value, english_format, *, month_only=False):
    if active_language() == "zh_CN":
        pattern = "yyyy年M月" if month_only else "yyyy年M月d日"
        return QLocale("zh_CN").toString(value.date(), pattern)
    return value.strftime(english_format)


class GameSwatch(QWidget):
    def __init__(self, game, palette):
        super().__init__()
        self.game = game
        self.palette_tokens = palette
        self.setFixedSize(10, 10)

    def paintEvent(self, event):
        painter = QPainter(self)
        paint_game_color(painter, self.rect(), self.game, self.palette_tokens)


class QueueCompositionBar(QWidget):
    def __init__(self):
        super().__init__()
        self.counts = ()
        self.total = 0
        self.palette_tokens = {}
        self.setFixedHeight(10)

    def set_counts(self, counts, palette):
        self.counts = counts
        self.total = sum(count for _, count in counts)
        self.palette_tokens = palette
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        left = cumulative = 0
        for game, count in self.counts:
            cumulative += count
            right = round(self.width() * cumulative / self.total)
            if right > left:
                paint_game_color(painter, QRect(left, 0, right - left, self.height()), game, self.palette_tokens)
            left = right


class SessionQueueStack(QWidget):
    firstCountRequested = Signal(int)
    BAR_WIDTH = 44
    BAR_INSET = 10

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(160)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMouseTracking(True)
        self.segments = ()
        self.palette_tokens = {}
        self.pending_count = 0
        self.scope_count = 0
        self.selected_indices = ()
        self.mode = "first"
        self._dragging = False
        self._drag_offset = 0
        self.set_scope("first", 0)

    def set_queue(self, clips):
        self.segments = queue_segments(clips)
        self.pending_count = len(clips)
        self.update()

    def set_scope(self, mode, count, selected_indices=()):
        self.mode = mode
        self.scope_count = count
        self.selected_indices = tuple(selected_indices)
        self.setAccessibleName(translate("session_queue", '{pending} pending clips in queue, {count} in scope').format(pending=self.pending_count, count=count))
        self.update()

    def position_at(self, index):
        span = self.height() - 2 * self.BAR_INSET
        offset = round(index * span / self.pending_count) if self.pending_count else 0
        return self.BAR_INSET + offset

    def cut_position(self):
        return self.position_at(self.scope_count)

    def _bar_rect(self):
        return QRect(0, self.BAR_INSET, self.BAR_WIDTH, self.height() - 2 * self.BAR_INSET)

    def _chip_rect(self, y, label):
        metrics = QFontMetrics(font("sm", "semibold", base=self.font()))
        width = metrics.horizontalAdvance(label) + 16
        return QRect(self.width() - width, y - 10, width, 20)

    def _scope_label(self):
        label = {
            "all": translate("session_queue", "All ({count})"),
            "first": translate("session_queue", "First N ({count})"),
            "selected": translate("session_queue", "Selected ({count})"),
        }[self.mode]
        return label.format(count=self.scope_count)

    def _scope_position(self):
        if self.mode == "selected":
            return self.position_at(self.selected_indices[-1] + 1)
        return self.cut_position()

    def _can_drag(self, point):
        return bool(self.pending_count) and (
            self._bar_rect().contains(point)
            or (
                self.mode != "selected" and self.scope_count
                and (
                    abs(point.y() - self.cut_position()) <= 4
                    or self._chip_rect(self.cut_position(), self._scope_label()).contains(point)
                )
            )
        )

    def _request_count_at(self, y):
        span = self.height() - 2 * self.BAR_INSET
        count = round((y - self.BAR_INSET) * self.pending_count / span)
        self.firstCountRequested.emit(max(1, min(count, self.pending_count)))

    def mousePressEvent(self, event):
        point = event.position().toPoint()
        if event.button() == Qt.MouseButton.LeftButton and self._can_drag(point):
            self._dragging = True
            bar = self._bar_rect()
            self._drag_offset = 0
            if not bar.contains(point):
                cut = bar.top() + self.scope_count * bar.height() / self.pending_count
                self._drag_offset = point.y() - cut
            self.setCursor(Qt.CursorShape.SizeVerCursor)
            self._request_count_at(point.y() - self._drag_offset)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        point = event.position().toPoint()
        if self._dragging or self._can_drag(point):
            self.setCursor(Qt.CursorShape.SizeVerCursor)
        else:
            self.unsetCursor()
        if self._dragging:
            self._request_count_at(point.y() - self._drag_offset)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._dragging and event.button() == Qt.MouseButton.LeftButton:
            self._dragging = False
            if not self._can_drag(event.position().toPoint()):
                self.unsetCursor()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def event(self, event):
        if event.type() == QEvent.Type.ToolTip:
            y = event.pos().y()
            for segment in self.segments:
                if self.position_at(segment.start) <= y < self.position_at(segment.start + segment.count):
                    QToolTip.showText(event.globalPos(), self._tooltip(segment), self)
                    return True
            QToolTip.hideText()
            event.ignore()
            return True
        return super().event(event)

    @staticmethod
    def _tooltip(segment):
        if segment.runs:
            counts = Counter()
            for run in segment.runs:
                counts[game_name(run.game)] += run.count
            games = ", ".join(
                translate("session_queue", "{game}: {count}").format(game=game, count=count)
                for game, count in counts.items()
            )
            name = translate("session_queue", "Mixed ({games})").format(games=games)
        else:
            name = game_name(segment.game)
        dates = date_span(
            segment.first, segment.last,
            lambda value: capture_date_label(value, "%d %b %Y"), " – ",
        )
        return translate("session_queue", "{name} · {count} clips\n{dates}").format(
            name=name, count=segment.count,
            dates=dates or translate("session_queue", "Capture dates unavailable"),
        )

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self._bar_rect(), QColor(widget_colors(self)["surface_pressed"]))
        if not self.pending_count:
            painter.setFont(font("md", base=self.font()))
            painter.setPen(QColor(COLORS["text_muted"]))
            painter.drawText(
                self.rect().adjusted(self.BAR_WIDTH + 12, 0, 0, 0),
                Qt.AlignmentFlag.AlignVCenter, translate("session_queue", "No pending clips in the library results."),
            )
            return

        chip = None
        if self.scope_count:
            chip = self._chip_rect(self._scope_position(), self._scope_label())
        for segment in self.segments:
            top = self.position_at(segment.start)
            bottom = self.position_at(segment.start + segment.count)
            for run in segment.runs or (segment,):
                y = self.position_at(run.start)
                height = self.position_at(run.start + run.count) - y
                if segment.runs or height:
                    paint_game_color(
                        painter, QRect(0, y, self.BAR_WIDTH, max(1, height)),
                        run.game, self.palette_tokens,
                    )
            if segment.start and bottom - top > 1:
                painter.fillRect(0, top, self.BAR_WIDTH, 1, QColor(COLORS["surface_panel"]))
            if bottom - top >= 13:
                self._paint_label(painter, segment, top, bottom, chip)
        if chip is not None:
            self._paint_scope(painter, chip)

    def _paint_label(self, painter, segment, top, bottom, chip):
        dates = date_span(
            segment.first, segment.last,
            lambda value: capture_date_label(value, "%b %Y", month_only=True), " – ",
        )
        title_font = font("md", "semibold", base=self.font())
        baseline = top + centered_baseline(QFontMetrics(title_font, self), bottom - top)
        painter.setFont(font("sm", base=self.font()))
        painter.setPen(QColor(COLORS["text_muted"]))
        right = self.width() - 2
        center = (top + bottom) // 2
        if chip is not None and abs(center - chip.center().y()) < 17:
            right = chip.left() - 10
        if dates:
            date_width = painter.fontMetrics().horizontalAdvance(dates)
            painter.drawText(QPoint(right - date_width, baseline), dates)
            right -= date_width + 8
        left = self.BAR_WIDTH + 12
        extra = f" · {segment.count}"
        if segment.runs:
            games = len({run.game for run in segment.runs})
            if games == 1:
                extra = translate("session_queue", " · 1 game · {count}").format(count=segment.count)
            else:
                extra = translate("session_queue", " · {games} games · {count}").format(
                    games=games, count=segment.count,
                )
        painter.setFont(font("md", base=self.font()))
        extra_width = painter.fontMetrics().horizontalAdvance(extra)
        painter.setFont(title_font)
        metrics = painter.fontMetrics()
        name = translate("session_queue", "Mixed") if segment.runs else game_name(segment.game)
        name = metrics.elidedText(name, Qt.TextElideMode.ElideRight, max(0, right - left - extra_width))
        name_width = metrics.horizontalAdvance(name)
        painter.setPen(QColor(COLORS["text_primary"]))
        painter.drawText(QPoint(left, baseline), name)
        painter.setFont(font("md", base=self.font()))
        painter.setPen(QColor(COLORS["text_secondary"]))
        painter.drawText(QPoint(left + name_width, baseline), extra)

    def _paint_scope(self, painter, chip):
        cyan = QColor(COLORS["session_scope_outline"])
        y = self._scope_position()
        if self.mode == "selected":
            for index in self.selected_indices:
                top = self.position_at(index)
                height = max(2, self.position_at(index + 1) - top)
                painter.fillRect(self.BAR_WIDTH + 3, top, 4, height, cyan)
        else:
            tint = QColor(cyan)
            tint.setAlphaF(0.06)
            painter.fillRect(0, self.BAR_INSET, self.width(), y - self.BAR_INSET, tint)
            painter.fillRect(0, self.BAR_INSET, 2, y - self.BAR_INSET, cyan)
            painter.fillRect(0, y - 1, self.width(), 2, cyan)
        label = self._scope_label()
        pointer = QPainterPath()
        pointer.moveTo(chip.left(), y - 5)
        pointer.lineTo(chip.left() - 6, y)
        pointer.lineTo(chip.left(), y + 5)
        pointer.closeSubpath()
        accent = QColor(COLORS["accent_default"])
        painter.fillRect(chip, accent)
        painter.fillPath(pointer, accent)
        painter.setFont(font("sm", "semibold", base=self.font()))
        painter.setPen(QColor(COLORS["text_inverse"]))
        painter.drawText(chip, Qt.AlignmentFlag.AlignCenter, label)
