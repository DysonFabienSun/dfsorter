"""Hand game configuration changes to an external coding agent."""

import ctypes
import os
from ctypes import wintypes
from pathlib import Path

from PySide6.QtCore import (
    QCoreApplication,
    QEasingCurve,
    QEvent,
    QRect,
    QRectF,
    QSize,
    Qt,
    QUrl,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import QColor, QDesktopServices, QFontMetrics, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractButton,
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
)

from .theme import RADII, SIZES, font, role, widget_colors
from .widgets import icon

translate = QCoreApplication.translate

NO_REQUEST = 'None given. Follow "Coach the user" in the guide.'


def build_agent_prompt(root, version, guide, request="", *, name=None, path=None, code=None):
    """Return the English prompt. A name alone means a draft that is not saved yet."""
    root = Path(root).resolve()
    configs = root / "configs"
    lines = [
        "Update DFSorter game configurations.",
        "",
        f"DFSorter folder: {root}",
        f"DFSorter version: {version}",
        f"Guide (read first): {Path(guide).resolve()}",
        f"Editable game files: {configs / 'games'}",
        f"Validation report: {configs / 'validation-report.txt'}",
        f"Backups: {configs / 'agent-backups'}",
    ]
    if name is not None:
        if path is not None:
            detail = str(Path(path).resolve())
            lines.append(f"Selected game: {name} ({detail})")
        elif code is not None:
            lines.append(f"Selected game: {name} (code {code}), no YAML file yet")
        else:
            lines.append(f"Selected game: {name}, not saved yet")
    lines += [
        "",
        "Rules:",
        "- Edit only YAML files in the editable folder.",
        "- Before the first edit, copy each file to be changed into a new timestamped folder"
        " under Backups.",
        "- DFSorter must be running to refresh the report. After each save, check the report's"
        " time and fix every problem it lists.",
        "- Reply in the language the user writes in. Finish with a short summary and examples"
        " of what to type in the command bar.",
        "",
        "Requested change:",
        request.strip() or NO_REQUEST,
    ]
    return "\n".join(lines)


def windows_animations_enabled():
    """Report the Windows "Animation effects" setting. Animate if it cannot be read."""
    if os.name != "nt":
        return True
    try:
        enabled = wintypes.BOOL()
        # SPI_GETCLIENTAREAANIMATION
        if not ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(enabled), 0):
            return True
    except (AttributeError, OSError):
        return True
    return bool(enabled.value)


class AgentEditButton(QAbstractButton):
    """A gradient outline that breathes a soft glow until the feature is first used."""

    _PADDING = 11
    _ICON = 14
    _GAP = 6
    _STILL_GLOW = 0.6

    def __init__(self, text, parent=None, *, used=False):
        super().__init__(parent)
        self.used = used
        self.glow = 0.0 if used else self._STILL_GLOW
        self.setText(text)
        self.setAccessibleName(text)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.animation = QVariantAnimation(self)
        self.animation.setDuration(3000)
        self.animation.setStartValue(0.25)
        self.animation.setKeyValueAt(0.5, 1.0)
        self.animation.setEndValue(0.25)
        self.animation.setEasingCurve(QEasingCurve.Type.InOutSine)
        self.animation.setLoopCount(-1)
        self.animation.valueChanged.connect(self.set_glow)

    def set_glow(self, glow):
        self.glow = glow
        self.update()

    def set_used(self):
        self.used = True
        self.animation.stop()
        self.set_glow(0.0)

    def label_font(self):
        return font("md", "semibold", base=self.font())

    def sizeHint(self):
        text = QFontMetrics(self.label_font()).horizontalAdvance(self.text())
        margin = SIZES["agent_glow"]
        width = 2 * (margin + self._PADDING) + self._ICON + self._GAP + text
        return QSize(width, SIZES["agent_button"] + 2 * margin)

    def minimumSizeHint(self):
        return self.sizeHint()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.FontChange:
            self.updateGeometry()

    def showEvent(self, event):
        super().showEvent(event)
        if self.used:
            return
        if windows_animations_enabled():
            self.animation.start()
        else:
            self.animation.stop()
            self.set_glow(self._STILL_GLOW)

    def hideEvent(self, event):
        self.animation.stop()
        super().hideEvent(event)

    def paintEvent(self, _event):
        colors = widget_colors(self)
        margin = SIZES["agent_glow"]
        face = QRectF(self.rect()).adjusted(margin, margin, -margin, -margin)
        radius = RADII["control"]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        start, end = QColor(colors["agent_start"]), QColor(colors["agent_end"])

        def gradient(alpha):
            result = QLinearGradient(face.left(), 0, face.right(), 0)
            for position, source in ((0, start), (1, end)):
                color = QColor(source)
                color.setAlphaF(alpha)
                result.setColorAt(position, color)
            return result

        if self.glow:
            for step in range(1, margin + 1):
                strength = 0.5 * self.glow * (1 - (step - 1) / margin) ** 1.5
                painter.setPen(QPen(gradient(strength), 1.0))
                painter.drawRoundedRect(
                    face.adjusted(-step + 0.5, -step + 0.5, step - 0.5, step - 0.5),
                    radius + step, radius + step,
                )
        fill = "surface_pressed" if self.isDown() else (
            "surface_hover" if self.underMouse() else "surface_raised"
        )
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(colors[fill]))
        painter.drawRoundedRect(face, radius, radius)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if self.hasFocus():
            painter.setPen(QPen(QColor(colors["focus"]), 2))
        else:
            painter.setPen(QPen(gradient(1.0), 1.5))
        painter.drawRoundedRect(face.adjusted(0.75, 0.75, -0.75, -0.75), radius, radius)
        text = QColor(colors["text_primary"])
        left = margin + self._PADDING
        icon("sparkles", text.name(), size=self._ICON).paint(
            painter, QRect(left, (self.height() - self._ICON) // 2, self._ICON, self._ICON),
        )
        painter.setPen(text)
        painter.setFont(self.label_font())
        painter.drawText(
            self.rect().adjusted(left + self._ICON + self._GAP, 0, 0, 0),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            self.text(),
        )


def _label(text, style=None):
    label = QLabel(text)
    label.setWordWrap(True)
    if style:
        role(label, style)
    return label


class AgentEditDialog(QDialog):
    """Explain the hand-off, take the request and copy the prompt."""

    request_changed = Signal(str)
    prompt_copied = Signal()

    def __init__(self, parent, *, build_prompt, guide, request="", dirty=False):
        super().__init__(parent)
        self.build_prompt = build_prompt
        self.guide = Path(guide)
        self.setWindowTitle(translate("agent_edit", "Edit with agent"))
        self.setWindowModality(Qt.WindowModality.WindowModal)
        self.setFixedWidth(520)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(8)
        layout.addWidget(_label(translate("agent_edit", "Edit with agent"), "paneHeading"))
        layout.addWidget(_label(translate(
            "agent_edit",
            "A coding agent such as Codex or Claude Code can edit game fields, values and "
            "aliases. It runs outside DFSorter and needs access to files on this computer.",
        ), "secondary"))
        layout.addSpacing(8)
        heading = _label(translate("agent_edit", "Requested change"), "formHeading")
        layout.addWidget(heading)
        self.request = QPlainTextEdit()
        self.request.setPlainText(request)
        self.request.setPlaceholderText(translate(
            "agent_edit", "Example: add the new Valorant agent and shorter weapon aliases"
        ))
        self.request.setAccessibleName(heading.text())
        self.request.setTabChangesFocus(True)
        self.request.setFixedHeight(84)
        heading.setBuddy(self.request)
        layout.addWidget(self.request)
        layout.addWidget(_label(translate(
            "agent_edit", "Leave it empty for suggestions based on the games played."
        ), "helper"))
        layout.addSpacing(8)
        steps = (
            translate("agent_edit", "Copy the prompt."),
            translate("agent_edit", "Paste it into the agent."),
            translate(
                "agent_edit",
                "Keep DFSorter open. Saved changes load by themselves, and problems are "
                "listed for the agent to fix.",
            ),
        )
        for number, step in enumerate(steps, 1):
            row = QHBoxLayout()
            row.setSpacing(8)
            row.addWidget(QLabel(f"{number}."), 0, Qt.AlignmentFlag.AlignTop)
            row.addWidget(_label(step), 1)
            layout.addLayout(row)
        self.warning = _label(translate(
            "agent_edit",
            "Unsaved edits delay changes made by the agent. Save or revert them first.",
        ), "warning")
        self.warning.setVisible(dirty)
        layout.addWidget(self.warning)
        layout.addSpacing(8)
        footer = QHBoxLayout()
        self.guide_button = QPushButton(translate("agent_edit", "Open agent guide"))
        self.guide_button.setProperty("onboardingText", True)
        role(self.guide_button, "link")
        self.guide_button.setEnabled(self.guide.is_file())
        if not self.guide_button.isEnabled():
            self.guide_button.setToolTip(translate("agent_edit", "Agent guide not found"))
        self.guide_button.clicked.connect(self.open_guide)
        footer.addWidget(self.guide_button)
        footer.addStretch()
        self.close_button = QPushButton(translate("agent_edit", "Close"))
        self.close_button.clicked.connect(self.reject)
        footer.addWidget(self.close_button)
        self.copy_button = QPushButton(translate("agent_edit", "Copy prompt"))
        role(self.copy_button, "primary")
        self.copy_button.clicked.connect(self.copy_prompt)
        footer.addWidget(self.copy_button)
        layout.addLayout(footer)
        for button in (self.guide_button, self.close_button):
            button.setAutoDefault(False)
        self.copy_button.setDefault(True)
        self.request.textChanged.connect(self.request_edited)
        self.request.setFocus()

    def showEvent(self, event):
        # The dialog's own size hint ignores how the labels wrap at this width.
        self.setFixedHeight(self.layout().totalHeightForWidth(self.width()))
        super().showEvent(event)

    def request_edited(self):
        self.copy_button.setText(translate("agent_edit", "Copy prompt"))
        self.request_changed.emit(self.request.toPlainText())

    def copy_prompt(self):
        QApplication.clipboard().setText(self.build_prompt(self.request.toPlainText()))
        self.copy_button.setText(translate("agent_edit", "Copied"))
        self.prompt_copied.emit()

    def open_guide(self):
        if self.guide.is_file():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.guide)))
