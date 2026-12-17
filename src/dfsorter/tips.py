"""Editable Editing tips and their per-run rotation state."""

import random
from math import ceil

import yaml
from PySide6.QtCore import QCoreApplication, QPointF, QSize, Qt
from PySide6.QtGui import QPainter, QTextLayout, QTextOption
from PySide6.QtWidgets import QSizePolicy, QWidget

from .theme import COLORS, font
from .widgets import icon

translate = QCoreApplication.translate


class TipLibrary:
    def __init__(self, directory, *, language="en"):
        self.tips = []
        self.shown = set()
        self.errors = []
        for path in sorted(directory.glob("*.yaml")):
            localized = directory / "zh_CN" / path.name
            if language == "zh_CN" and localized.is_file():
                path = localized
            try:
                data = yaml.safe_load(path.read_text(encoding="utf-8"))
                if not isinstance(data, dict) or not isinstance(data.get("tips"), list):
                    raise ValueError(translate("tips", 'expected a mapping with a tips list'))
                game = data.get("game")
                if path.name == "default.yaml":
                    if game is not None:
                        raise ValueError(translate("tips", 'default tips cannot specify a game'))
                elif not isinstance(game, str) or not game.strip():
                    raise ValueError(translate("tips", 'game tips require a game name'))
                entries = []
                for index, message in enumerate(data["tips"]):
                    if not isinstance(message, str) or not message.strip():
                        raise ValueError(translate("tips", 'tip {number} must be nonempty text').format(number=index + 1))
                    entries.append((path.name, index, game, message.strip()))
                self.tips.extend(entries)
            except (OSError, ValueError, yaml.YAMLError) as error:
                self.errors.append(
                    translate("tips", "Tips {filename}: {error}").format(filename=path.name, error=error)
                )

    def next(self, game):
        available = [tip for tip in self.tips if tip[2] is None or tip[2] == game]
        if not available:
            return None
        unseen = [tip for tip in available if tip[:2] not in self.shown]
        if not unseen:
            self.shown.difference_update(tip[:2] for tip in available)
            unseen = available
        chosen = random.choice(unseen)
        self.shown.add(chosen[:2])
        return chosen[3]


class TipWidget(QWidget):
    icon_gap = 4

    def __init__(self, parent=None, size=12, icon_name="info-tip", color_role="accent_default"):
        super().__init__(parent)
        self.message = ""
        self.word_wrap = False
        self.icon_name = icon_name
        self.color_role = color_role
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.set_tip_size(size)

    def set_tip_size(self, size):
        self.tip_size = size
        self.setFont(font({11: "xs", 12: "sm", 13: "md"}[size]))
        self.refresh_theme()
        self.update_wrap_height()
        self.updateGeometry()

    def set_message(self, message):
        self.message = message or ""
        self.setAccessibleName(self.message)
        self.setToolTip(self.message)
        self.update_wrap_height()
        self.update()

    def set_word_wrap(self, enabled):
        self.word_wrap = enabled
        self.update_wrap_height()
        self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if event.size().width() != event.oldSize().width():
            self.update_wrap_height()

    def update_wrap_height(self):
        height = self.required_height(self.width()) if self.word_wrap else 0
        if height != self.minimumHeight():
            self.setMinimumHeight(height)

    def required_width(self, text):
        return self.tip_size + self.icon_gap + self.fontMetrics().horizontalAdvance(text)

    def wrapped_text(self, width):
        layout = QTextLayout(self.message, self.font(), self)
        option = QTextOption()
        option.setAlignment(Qt.AlignmentFlag.AlignRight)
        option.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        layout.setTextOption(option)
        layout.beginLayout()
        height = 0.0
        while (line := layout.createLine()).isValid():
            line.setLineWidth(max(1, width - self.tip_size - self.icon_gap))
            line.setPosition(QPointF(0, height))
            height += line.height()
        layout.endLayout()
        return layout, ceil(height)

    def required_height(self, width):
        if self.word_wrap and width < self.required_width(self.message):
            return max(self.sizeHint().height(), self.wrapped_text(width)[1])
        return self.sizeHint().height()

    def refresh_theme(self):
        self.symbol_dpr = self.devicePixelRatioF()
        self.symbol = icon(
            self.icon_name, COLORS[self.color_role], size=self.tip_size, dpr=self.symbol_dpr
        ).pixmap(QSize(self.tip_size, self.tip_size), self.symbol_dpr)
        self.update()

    def sizeHint(self):
        result = super().sizeHint()
        result.setHeight(max(self.tip_size, self.fontMetrics().height()))
        return result

    def paintEvent(self, event):
        if not self.message:
            return
        if self.symbol_dpr != self.devicePixelRatioF():
            self.refresh_theme()
        painter = QPainter(self)
        painter.setPen(COLORS[self.color_role])
        icon_width = self.tip_size
        spacing = self.icon_gap
        available_text = max(0, self.width() - icon_width - spacing)
        wrapped = self.word_wrap and self.width() < self.required_width(self.message)
        if wrapped:
            text_layout, _ = self.wrapped_text(self.width())
            first_line = text_layout.lineAt(0)
            left = max(0, available_text - first_line.naturalTextWidth())
            icon_center = first_line.height() / 2
        else:
            display = self.fontMetrics().elidedText(
                self.message, Qt.TextElideMode.ElideRight, available_text
            )
            text_width = self.fontMetrics().horizontalAdvance(display)
            left = max(0, available_text - text_width)
            icon_center = self.height() / 2
        transform = painter.deviceTransform()
        origin = transform.map(
            QPointF(left, icon_center - self.symbol.deviceIndependentSize().height() / 2)
        )
        inverse, _ = transform.inverted()
        origin = inverse.map(QPointF(round(origin.x()), round(origin.y())))
        painter.drawPixmap(origin, self.symbol)
        if wrapped:
            text_layout.draw(painter, QPointF(icon_width + spacing, 0))
        else:
            painter.drawText(
                left + icon_width + spacing, 0, text_width, self.height(),
                Qt.AlignmentFlag.AlignVCenter, display,
            )
