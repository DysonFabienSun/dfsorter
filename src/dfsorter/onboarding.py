from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtCore import QCoreApplication, QEvent, QPoint, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen, QPolygon
from PySide6.QtMultimedia import QMediaPlayer
from PySide6.QtWidgets import QApplication, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from .folder_preview_dialog import FolderPathLabel
from .theme import RADII, font, role, widget_colors
from .widgets import button, paint_panel_corner_ticks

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
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        paint_panel_corner_ticks(painter, self.width(), self.height(), QColor(colors["accent_default"]))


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


BLOCKED_INPUT = (
    QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease, QEvent.Type.MouseButtonDblClick,
    QEvent.Type.Wheel, QEvent.Type.ContextMenu, QEvent.Type.KeyPress, QEvent.Type.KeyRelease,
    QEvent.Type.Shortcut,
)


class WelcomeFolderRow(QWidget):
    def __init__(self, on_add, recorder=None, path=None):
        super().__init__()
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        role(self, "onboardingFolder")
        folder_row = QHBoxLayout(self)
        folder_row.setContentsMargins(12, 12, 12, 12)
        folder_row.setSpacing(12)
        summary = QVBoxLayout()
        summary.setContentsMargins(0, 0, 0, 0)
        summary.setSpacing(2)
        path_row = QHBoxLayout()
        path_row.setSpacing(8)
        self.path = FolderPathLabel("")
        self.path.setTextFormat(Qt.TextFormat.PlainText)
        self.path.setProperty("onboardingText", True)
        self.path.setFont(font("md", "semibold", QApplication.font()))
        self.path.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.path.hide()
        self.badge = card_label(recorder.display_name if recorder else "", style="onboardingAccent")
        self.badge.setVisible(recorder is not None)
        path_row.addWidget(self.path, 1)
        path_row.addWidget(self.badge)
        path_row.addStretch(0)
        summary.addLayout(path_row)
        self.folder_prompt = card_label(
            translate("onboarding", "Choose the folder where recordings are saved."),
            style="onboardingBody", wrap=True,
        )
        self.folder_prompt.setVisible(recorder is None)
        summary.addWidget(self.folder_prompt)
        self.folder_hint = card_label(
            translate("widgets", recorder.found_hint) if recorder else "",
            "sm", style="secondary", wrap=True,
        )
        self.folder_hint.setVisible(recorder is not None)
        summary.addWidget(self.folder_hint)
        folder_row.addLayout(summary, 1)
        self.add = button(
            translate("onboarding", "Add folder")
            if recorder
            else translate("onboarding", "Choose folder…"), on_add
        )
        self.add.setMinimumWidth(100)
        role(self.add, "primary")
        folder_row.addWidget(self.add)
        if path is not None:
            self.set_path(path)

    def set_path(self, path):
        directory = str(path)
        self.path.directory = directory
        self.path.setToolTip(directory)
        self.path.setMaximumWidth(self.path.fontMetrics().horizontalAdvance(directory))
        self.path.update_text()
        self.folder_prompt.hide()
        self.path.show()

    def mark_added(self, path):
        self.set_path(path)
        self.add.setText(translate("onboarding", "Added"))
        self.add.setEnabled(False)


class WelcomeOverlay(QWidget):
    def __init__(self, window, start_tour):
        super().__init__(window)
        self.host = window
        self.start_tour = start_tour
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.card = OnboardingCard(self)
        self.card.setFixedWidth(520)
        layout = QVBoxLayout(self.card)
        layout.setContentsMargins(CARD_INSET - 6, CARD_INSET, CARD_INSET - 6, CARD_INSET)
        layout.setSpacing(0)
        text = QVBoxLayout()
        text.setContentsMargins(6, 0, 6, 0)
        text.setSpacing(10)
        text.addWidget(card_label(
            translate("onboarding", "Welcome to DFSorter"), "welcome_title", weight="semibold"
        ))
        text.addWidget(card_label(
            translate(
                "onboarding",
                "Add the folder where recordings are saved. Clips are read in place; source files are never modified.",
            ),
            style="onboardingBody", wrap=True,
        ))
        layout.addLayout(text)
        layout.addSpacing(14)

        self.folder_rows = {}
        suggestions = window.folder_controller.suggested_roots(window.catalogue.folders())
        for recorder, root in suggestions:
            kind = recorder.kind
            row = WelcomeFolderRow(lambda *, kind=kind: self.add_detected(kind), recorder, root)
            if self.folder_rows:
                layout.addSpacing(6)
            self.folder_rows[kind] = row
            layout.addWidget(row)
        if not suggestions:
            self.folder_rows[None] = WelcomeFolderRow(self.choose_folder)
            layout.addWidget(self.folder_rows[None])
        layout.addSpacing(12)

        footer = QVBoxLayout()
        footer.setContentsMargins(6, 0, 6, 0)
        footer.setSpacing(0)
        self.other = text_button(
            translate("onboarding", "Add another folder…"), self.choose_folder, link=True
        )
        footer.addWidget(self.other, alignment=Qt.AlignmentFlag.AlignLeft)
        footer.addSpacing(8)
        footer.addWidget(card_label(
            translate("onboarding", "Language, theme and Full mode can be changed later in Settings."),
            "sm", style="secondary", wrap=True,
        ))
        footer.addSpacing(18)
        actions = QHBoxLayout()
        self.skip = text_button(translate("onboarding", "Skip setup"), self.skip_setup)
        self.start = button(translate("onboarding", "Start the tour"), self.begin_tour)
        self.start.setMinimumWidth(120)
        role(self.start, "primary")
        actions.addWidget(self.skip)
        actions.addStretch()
        actions.addWidget(self.start)
        footer.addLayout(actions)
        layout.addLayout(footer)

        self.reposition()
        self.show()
        self.raise_()
        self.setFocus()
        QApplication.instance().installEventFilter(self)

    def add_detected(self, kind):
        path = self.host.folder_controller.add_source_folder(kind)
        if path is not None and self.isVisible():
            self.folder_rows[kind].mark_added(path)
            self.reposition()

    def choose_folder(self):
        self.host.folder_controller.add_folder(dialog_parent=self.card, on_added=self.folder_added)

    def folder_added(self, path):
        if not self.isVisible():
            return
        row = self.folder_rows.get(None)
        if row is None:
            row = next(
                (row for row in self.folder_rows.values() if row.path.directory == str(path)),
                None,
            )
        if row is not None:
            row.mark_added(path)
            self.reposition()

    def reposition(self):
        self.setGeometry(self.host.rect())
        layout = self.card.layout()
        layout.activate()
        size = self.card.width()
        height = layout.totalHeightForWidth(size)
        self.card.setGeometry((self.width() - size) // 2, (self.height() - height) // 2, size, height)

    def dismiss(self):
        QApplication.instance().removeEventFilter(self)
        self.hide()
        self.deleteLater()

    def skip_setup(self):
        mark_tour_seen(self.host, "lite")
        self.dismiss()

    def begin_tour(self):
        self.dismiss()
        self.start_tour()

    def eventFilter(self, watched, event):
        if not isinstance(watched, QWidget) or QWidget.window(watched) is not self.host:
            return False
        kind = event.type()
        if watched is self.host and kind == QEvent.Type.Resize:
            self.reposition()
        if kind == QEvent.Type.ShortcutOverride:
            event.accept()
            return True
        if kind == QEvent.Type.KeyPress:
            if event.key() == Qt.Key.Key_Escape:
                self.skip_setup()
                return True
            if event.key() in (Qt.Key.Key_Tab, Qt.Key.Key_Backtab):
                buttons = [row.add for row in self.folder_rows.values()]
                actions = [control for control in (*buttons, self.other, self.skip, self.start)
                           if control.isEnabled()]
                move_focus(actions, event.key())
                return True
        return watched is not self and not self.isAncestorOf(watched) and kind in BLOCKED_INPUT

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), DIM)


def move_focus(actions, key):
    focus = QApplication.focusWidget()
    delta = -1 if key == Qt.Key.Key_Backtab else 1
    index = actions.index(focus) if focus in actions else (0 if delta < 0 else -1)
    actions[(index + delta) % len(actions)].setFocus()


@dataclass(frozen=True)
class TourStep:
    page: str
    # A rectangle in host coordinates can identify a control painted inside a widget.
    target: Callable[[], QWidget | list[QWidget] | QRect | None]
    title: str
    body: str
    note: str = ""


def command_widgets(window):
    if window.field_reminder.isVisible():
        return [window.command, window.field_reminder]
    return window.command


def review_verdict_body():
    return translate(
        "onboarding",
        "Keep, Discard or Pending sets the verdict. With the command bar empty, "
        "Shift+Enter keeps an eligible clip or retains Discard, then moves to the next pending clip.",
    )


def closing_step(window, page):
    body = (
        translate("onboarding", "Settings → Guided tour replays this tour at any time.")
        if window.lite else translate(
            "onboarding",
            "Settings → Guided tour replays this tour at any time. While Editing is open, it opens the Editing tour.",
        )
    )
    return TourStep(
        page, lambda: window.settings_button, translate("onboarding", "Revisit any time"), body
    )


def lite_tour_steps(window):
    return (
        TourStep(
            "Home", lambda: window.library_panel,
            translate("onboarding", "Library"),
            translate(
                "onboarding",
                "Every clip from the capture folders appears here. Filter by verdict and game, or search by name.",
            ),
        ),
        TourStep(
            "Browse", lambda: window.browse.preview_panel,
            translate("onboarding", "Preview"),
            translate("onboarding", "Select a clip to play it here. Space plays and pauses."),
        ),
        TourStep(
            "Browse", lambda: window.browse.verdict_switch,
            translate("onboarding", "Sort as clips play"),
            translate(
                "onboarding",
                "Press U, K or D: Unsorted, Keep or Delete later. Marked clips are deleted only after Delete marked… is confirmed.",
            ),
        ),
        TourStep(
            "Browse", lambda: window.browse.share_panel,
            translate("onboarding", "Share"),
            translate("onboarding", "Share saves the clip as an MP4 ready to post, named after its title."),
        ),
        TourStep(
            "Config", lambda: window.nav["Config"],
            translate("onboarding", "Games"),
            translate(
                "onboarding",
                "Games lists every game DFSorter recognizes, built in or learned from capture folders. "
                "A game's code is the prefix on its clips, such as VAL. "
                "A learned game's code can be changed, or the game merged into another.",
            ),
        ),
        TourStep(
            "Home", lambda: window.interface_mode_switch,
            translate("onboarding", "More in Full"),
            translate(
                "onboarding",
                "Full adds the Review Queue, the Editing command bar and Export projects. Switch here at any time.",
            ),
        ),
        closing_step(window, "Home"),
    )


def full_tour_steps(window):
    def review_button():
        if window.session_page.end_button.isVisible():
            return window.session_page.end_button
        return window.session_create_button

    def fields_tab():
        editor = window.config_editor
        tabs = editor.tabs.tabBar()
        if tabs.isVisible() and editor.tabs.isTabVisible(editor.fields_tab):
            rect = tabs.tabRect(editor.fields_tab)
            return rect.translated(tabs.mapTo(window, QPoint()))
        return None

    reviewing = bool(window.catalogue.state("session"))
    command_title = translate("onboarding", "Command bar")
    editing_note = translate("onboarding", "A detailed Editing tour opens the first time Editing is used.")
    command = (
        TourStep(
            "Editing", lambda: command_widgets(window), command_title,
            translate(
                "onboarding",
                "Type fields and a title in one line, for example 1v4 3k jett vandal -- mainline. "
                "The chips below show which fields are still missing.",
            ),
            note=editing_note,
        ) if reviewing else TourStep(
            "Session", lambda: window.nav["Editing"], command_title,
            translate(
                "onboarding",
                "Editing opens once a review starts. Its command bar takes fields and a title in one line.",
            ),
            note=editing_note,
        )
    )
    return (
        TourStep(
            "Session", lambda: window.content_panel,
            translate("ui", "Review Queue"),
            translate(
                "onboarding",
                "Review Queue shows progress for each game. The library filters on the left choose which clips go into the next review.",
            ),
        ),
        TourStep(
            "Session", review_button,
            translate("onboarding", "Start a review"),
            translate(
                "onboarding",
                "Choose a scope (Selected, First N or All pending clips), then Start review sends those clips to Editing, one at a time. End review closes the queue; verdicts already given are kept.",
            ),
        ),
        command,
        TourStep(
            "Editing" if reviewing else "Session",
            lambda: list(window.triage_buttons.values()) if reviewing else None,
            translate("onboarding", "Verdicts"),
            review_verdict_body(),
            note=editing_note,
        ),
        TourStep(
            "Export", lambda: [window.workspace.selector, window.workspace.export_button],
            translate("ui", "Export"),
            translate(
                "onboarding",
                "Export copies a project's clips into its folder, named after their titles. Choose a project here, then select Export….",
            ),
        ),
        TourStep(
            "Config", fields_tab,
            translate("onboarding", "Game fields"),
            translate(
                "onboarding",
                "Each game's fields set what the command bar accepts, such as agent or map, with their values and short prefixes. "
                "They are edited here and saved in configs/games. "
                "Edit with agent (external) hands the same changes to a coding agent.",
            ),
        ),
        closing_step(window, "Home"),
    )


def editing_tour_steps(window):
    single_clip = bool(window.atomic_edit)
    verdict_body = (
        translate(
            "onboarding",
            "Keep, Discard or Pending sets the verdict. Shift+Enter saves the selected verdict "
            "and returns to the original page.",
        ) if single_clip else review_verdict_body()
    )
    projects_body = (
        translate("onboarding", "Projects adds the clip to projects for Export. Membership changes are saved with the clip.")
        if single_clip else translate(
            "onboarding",
            "Projects adds the clip to projects for Export. "
            "Right-click a project to collect newly kept clips into it automatically.",
        )
    )
    steps = [
        TourStep(
            "Editing", lambda: window.player, translate("onboarding", "Player"),
            translate("onboarding", "Space plays and pauses. I and O set the In and Out points of the clip."),
        ),
        TourStep(
            "Editing", lambda: command_widgets(window), translate("onboarding", "Command bar"),
            translate(
                "onboarding",
                "Type fields first, such as 3k jett vandal, then -- and the working title, and optionally another -- "
                "and a description. Enter saves the command; the chips show which fields are still missing.",
            ),
        ),
        TourStep(
            "Editing", lambda: list(window.triage_buttons.values()), translate("onboarding", "Verdicts"), verdict_body,
        ),
        TourStep(
            "Editing", lambda: window.rating, translate("onboarding", "Rating"),
            translate(
                "onboarding",
                "Click a star to rate the clip from 1 to 5, or type R1 to R5 in the command bar. Right-click or x clears the rating.",
            ),
        ),
        TourStep("Editing", lambda: window.membership_button, translate("editing", "Projects"), projects_body),
    ]
    if not single_clip:
        steps.append(TourStep(
            "Editing", lambda: window.library_panel, translate("editing", "Review queue"),
            translate("onboarding", "The queue lists the clips in this review and the current position."),
        ))
    steps.append(closing_step(window, "Editing"))
    return steps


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
        self.players = tuple(player for player in (
            getattr(getattr(window, "browse", None), "player", None),
            getattr(window, "player", None),
            getattr(window, "export_player", None),
        ) if player is not None)
        self.frames = {}
        self.thumbnails = getattr(window, "thumbnails", None)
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
        self.step_note = card_label("", "sm", style="muted", wrap=True)
        self.step_note.hide()
        content.addWidget(self.step_note)
        self.thumbnail_note = card_label(
            translate("onboarding", "Thumbnails are still being generated and appear one by one."),
            "sm", style="muted", wrap=True,
        )
        self.thumbnail_note.hide()
        content.addWidget(self.thumbnail_note)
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
        for player in self.players:
            player.loading_started.connect(self.schedule_refresh)
            player.loading_finished.connect(self.schedule_refresh)
            player.media.frameReady.connect(self.schedule_refresh)
        if self.thumbnails is not None:
            self.thumbnails.pending_changed.connect(self.schedule_refresh)

    def schedule_refresh(self):
        if self.active and not self.refresh.isActive():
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
        hole = self.target_rect(target)
        if hole.isEmpty():
            if self.direction < 0 and self.index == 0:
                self.advance(1)
            else:
                self.advance(self.direction)
            return
        visible_players = [player for player in self.players if player.isVisible()]
        self.update_frames(visible_players)
        if any(player.awaiting_frame for player in visible_players):
            return
        if target != self.target:
            self.target = target
            self.title.setText(step.title)
            self.body.setText(step.body)
            self.step_note.setText(step.note)
            self.step_note.setVisible(bool(step.note))
            self.count.setText(f"{self.index + 1} / {len(self.steps)}")
            self.back.setEnabled(self.index > 0)
            self.next.setText(
                translate("onboarding", "Done") if self.index == len(self.steps) - 1
                else translate("onboarding", "Next")
            )
        self.setGeometry(self.host.rect())
        self.hole = hole.adjusted(-4, -4, 4, 4)
        self.thumbnail_note.setVisible(
            self.thumbnails is not None and bool(self.thumbnails.pending)
            and (step.page == "Browse" or target is getattr(self.host, "library_panel", None))
        )
        self.card.setFixedWidth(min(400, self.width() - 2 * TOUR_MARGIN))
        self.card.layout().activate()
        self.card.setFixedHeight(self.card.layout().totalHeightForWidth(self.card.width()))
        side, geometry = callout_placement(self.rect(), self.hole, self.card.size())
        self.card.setGeometry(geometry)
        self.pointer = callout_pointer(side, geometry, self.hole.center())
        self.raise_()
        self.update()

    def widget_rect(self, widget):
        return QRect(self.mapFromGlobal(widget.mapToGlobal(QPoint())), widget.size())

    def target_rect(self, target):
        if isinstance(target, QRect):
            return target
        widgets = target if isinstance(target, list) else [target]
        rect = QRect()
        for widget in widgets:
            if widget is None or not widget.isVisible() or widget.size().isEmpty():
                return QRect()
            rect = rect.united(self.widget_rect(widget))
        return rect

    def update_frames(self, players):
        for player in tuple(self.frames):
            if player not in players:
                del self.frames[player]
        for player in players:
            media = player.media
            cached = self.frames.get(player)
            if media.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
                media.pause()
                cached = None
            if player.awaiting_frame or player.loaded_clip is None:
                self.frames.pop(player, None)
            elif cached is None or cached[0] != media.generation:
                frame = media.frame_image()
                if not frame.isNull():
                    # mpv's RGB32 padding byte is undefined. Use an opaque format
                    # when painting into the translucent overlay's backing store.
                    self.frames[player] = (media.generation, frame.convertToFormat(QImage.Format.Format_RGB888))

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
        if not self.active or not isinstance(watched, QWidget) or QWidget.window(watched) is not self.host:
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
                move_focus(actions, key)
            else:
                return not inside
            return True
        if not inside and kind in (
            QEvent.Type.Resize, QEvent.Type.Move, QEvent.Type.Show, QEvent.Type.Hide,
            QEvent.Type.LayoutRequest,
        ):
            self.schedule_refresh()
        return not inside and kind in BLOCKED_INPUT

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        # The overlay sits above the native mpv child window. Paint its real
        # paused frame at the surface geometry before dimming the workspace.
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        for player, (generation, frame) in self.frames.items():
            if player.video.isVisible() and player.media.generation == generation:
                painter.drawImage(self.widget_rect(player.video), frame)
        dim = QPainterPath()
        dim.addRect(QRectF(self.rect()))
        hole = card_path(self.hole) if not self.hole.isEmpty() else QPainterPath()
        painter.fillPath(dim.subtracted(hole), DIM)
        colors = widget_colors(self)
        painter.strokePath(hole, QPen(QColor(colors["accent_default"]), 2))
        painter.setBrush(QColor(colors["surface_panel"]))
        painter.setPen(QPen(card_edge(colors), 1))
        painter.drawPolygon(self.pointer)
