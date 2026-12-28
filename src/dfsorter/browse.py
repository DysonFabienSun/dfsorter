"""Library preview, Lite clip editing and disposable Share controls."""

from copy import deepcopy
from html import escape
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QEvent, QEventLoop, QSize, Qt
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QStyle,
    QStyleOptionFrame,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .browse_share import HdrFlag, PictureTag, ShareBarHeader, ShareBarSummary
from .color import ColorPolicy
from .config import title
from .deletion import delete_original, delete_reviewed, preview, recycle_original
from .output import safe_stem, share_clip
from .playback import Player
from .share_profiles import share_quality
from .theme import COLORS, SIZES, font, mono_font, role, title_styles, widget_colors
from .widgets import (
    PanelHeader,
    ShortcutHintButton,
    WorkAreaFrame,
    set_icon,
    success_check_icon,
    tag_prefix,
    tool,
)

translate = QCoreApplication.translate


class InlineClipTitle(QLineEdit):
    def __init__(self):
        super().__init__()
        self.setProperty("inlineTitle", True)
        self.setPlaceholderText(translate("browse", "Add a title"))
        self.setAccessibleName(translate("browse", "Clip title"))
        self.pencil = QToolButton(self)
        self.pencil.setToolTip(translate("browse", "Edit title"))
        self.pencil.setAccessibleName(translate("browse", "Edit title"))
        self.pencil.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.pencil.setFixedSize(14, 14)
        self.pencil.setIconSize(self.pencil.size())
        set_icon(self.pencil, "pencil", "text_muted", size=14)
        self.setTextMargins(0, 0, self.pencil.width() + 6, 0)
        self.pencil.clicked.connect(self.focus_at_end)
        self.textChanged.connect(self.position_pencil)

    def focus_at_end(self):
        self.setFocus(Qt.FocusReason.MouseFocusReason)
        self.end(False)

    def position_pencil(self):
        option = QStyleOptionFrame()
        self.initStyleOption(option)
        contents = self.style().subElementRect(QStyle.SubElement.SE_LineEditContents, option, self)
        # QLineEdit adds a 2 px horizontal inset inside its styled contents.
        text_rect = contents.adjusted(2, 0, -2, 0)
        text = self.displayText() or self.placeholderText()
        text_end = text_rect.x() + self.fontMetrics().horizontalAdvance(text)
        pinned_x = text_rect.x() + text_rect.width() - self.pencil.width()
        self.pencil.move(min(text_end + 6, pinned_x), (self.height() - self.pencil.height()) // 2)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.position_pencil()

    def changeEvent(self, event):
        super().changeEvent(event)
        if hasattr(self, "pencil") and event.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange):
            self.position_pencil()

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.pencil.hide()
        self.setTextMargins(0, 0, 0, 0)

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self.setTextMargins(0, 0, self.pencil.width() + 6, 0)
        self.position_pencil()
        self.pencil.show()


class BrowsePage(QWidget):
    def __init__(self, window):
        super().__init__()
        self.setObjectName("browsePanels")
        self.window = window
        self.fullscreen_state = None
        self.fullscreen_transitioning = False
        self.fullscreen_transition_cover = QWidget(
            None,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint,
        )
        self.fullscreen_transition_cover.setAttribute(
            Qt.WidgetAttribute.WA_ShowWithoutActivating
        )
        self.clip = None
        self.retained_id = None
        self.in_ms = self.out_ms = None
        self.initial_range = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SIZES["panel_gap"])
        self.player = Player(window.settings, pane="Browse")
        padding = SIZES["panel_padding"]
        self.player.layout().setContentsMargins(padding, padding, padding, padding)
        self.player.volume_changed.connect(window.set_playback_volume)
        self.player.previous.connect(lambda: window.navigate(-1))
        self.player.next.connect(lambda: window.navigate(1))
        self.preview_panel = WorkAreaFrame(
            self.player,
            header=PanelHeader(
                translate("browse", "Preview"), glyph="monitor-play"
            ),
        )
        layout.addWidget(self.preview_panel, 1)
        self.details = QWidget()
        if not window.lite:
            self.details.setObjectName("browseClipDetails")
        self.clip_panel = WorkAreaFrame(
            self.details,
            header=PanelHeader(translate("browse", "Clip"), glyph="film"),
        )
        layout.addWidget(self.clip_panel)
        layout = QVBoxLayout(self.details)
        layout.setContentsMargins(padding, padding, padding, padding)
        self.working_title = QLabel()
        self.working_title.setWordWrap(True)
        self.working_title.setObjectName("workingTitle")
        self.working_title.setTextFormat(Qt.TextFormat.RichText)
        self.filename = QLabel()
        self.filename.setTextFormat(Qt.TextFormat.PlainText)
        self.filename.setWordWrap(True)
        role(self.filename, "secondary")
        title_row = QHBoxLayout()
        title_row.setSpacing(12)
        title_row.addWidget(self.working_title, 1)
        self.working_title.setVisible(not window.lite)
        if window.lite:
            layout.setSpacing(8)
            title_row.setSpacing(6)
            self.title_code = QLabel()
            self.title_code.setObjectName("workingTitleCode")
            self.title_code.setTextFormat(Qt.TextFormat.RichText)
            title_row.addWidget(self.title_code)
            self.title_input = InlineClipTitle()
            self.title_input.editingFinished.connect(self.save_title)
            self.title_input.textChanged.connect(self.update_share)
            title_row.addWidget(self.title_input, 1)
            self.clip_actions = tool("ellipsis", translate("browse", "More clip actions"))
            self.clip_actions.setProperty("panelMenu", True)
            self.clip_actions.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            menu = QMenu(self.clip_actions)
            self.recycle_action = menu.addAction(
                translate("browse", "Move to Recycle Bin…"), self.delete_source
            )
            menu.aboutToShow.connect(self.update_clip_actions)
            self.clip_actions.setMenu(menu)
            self.clip_actions.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
            self.clip_panel.header.add_action(self.clip_actions)
        else:
            self.delete_button = tool(
                "trash-2", translate("browse", "Delete source…"), self.delete_source
            )
            role(self.delete_button, "danger")
            set_icon(self.delete_button, "trash-2", "status_danger")
            title_row.addWidget(self.delete_button, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(title_row)
        layout.addWidget(self.filename)
        if window.lite:
            self.verdict_buttons = {}
            self.verdict_group = QButtonGroup(self)
            self.verdict_switch = QWidget()
            self.verdict_switch.setObjectName("liteVerdictSwitch")
            self.verdict_switch.setMinimumHeight(SIZES["lite_verdict_height"])
            verdict_row = QHBoxLayout(self.verdict_switch)
            verdict_row.setContentsMargins(4, 4, 4, 4)
            verdict_row.setSpacing(3)
            for verdict, label, key, glyph in (
                (None, translate("browse", "Unsorted"), "U", None),
                ("keep", translate("browse", "Keep"), "K", "star"),
                ("discard", translate("browse", "Delete later"), "D", "trash-2"),
            ):
                button = ShortcutHintButton(label, key)
                button.setCheckable(True)
                button.setToolTip(f"{label} · {key}")
                role(button, verdict or "undefined")
                if glyph:
                    size = SIZES["icon_sm"]
                    set_icon(button, glyph, size=size)
                    button.setIconSize(QSize(size, size))
                button.clicked.connect(lambda checked, value=verdict: self.set_verdict(value))
                self.verdict_group.addButton(button)
                self.verdict_buttons[verdict] = button
                verdict_row.addWidget(button)
            layout.addWidget(self.verdict_switch, 0, Qt.AlignmentFlag.AlignLeft)
        self.marker_buttons = []
        for icon_name, label, callback in [
            ("list-start", translate("browse", "Set In") + " · I", lambda: self.mark("in")),
            ("list-end", translate("browse", "Set Out") + " · O", lambda: self.mark("out")),
            ("brackets", translate("browse", "Clear range"), self.clear_range),
        ]:
            control = tool(icon_name, label, callback)
            self.player.controls.addWidget(control)
            self.marker_buttons.append(control)
        self.edit_button = tool("pencil", translate("browse", "Edit clip…"), self.edit_clip)
        self.edit_button.setAccessibleName(translate("browse", "Edit clip"))
        self.edit_button.setEnabled(False)
        self.player.controls.addWidget(self.edit_button)
        self.edit_button.setVisible(not window.lite)
        self.fullscreen_share_button = tool(
            "share-2", translate("browse", "Share clip…"), self.show_share_form
        )
        self.fullscreen_share_button.hide()
        self.player.controls.addWidget(self.fullscreen_share_button)
        self.fullscreen_button = tool(
            "maximize", translate("browse", "Fullscreen") + " · F / F11", self.toggle_fullscreen
        )
        self.player.controls.addWidget(self.fullscreen_button)
        self.destination = QLineEdit(window.settings.get("share_folder", ""))
        self.destination.setAccessibleName(translate("browse", "Share output folder"))
        self.destination.textChanged.connect(self.update_share)
        choose = tool(
            "folder-open", translate("browse", "Choose output folder…"), self.choose_folder
        )
        self.mode = QComboBox()
        self.mode.setObjectName("browseShareMode")
        self.mode.addItem(translate("browse", "Whole clip"), False)
        self.mode.addItem(translate("browse", "Selected range"), True)
        self.mode.currentIndexChanged.connect(self.update_share)
        self.range_status = QLabel()
        role(self.range_status, "secondary")
        self.color_summary = QLabel()
        self.color_summary.setWordWrap(True)
        info = QLabel(translate("browse", "H.264 MP4 · All audio tracks mixed to stereo AAC"))
        self.share_button = QPushButton(translate("browse", "Share"))
        role(self.share_button, "primary")
        self.share_button.clicked.connect(self.share)
        self.picture_tag = PictureTag(window, compact=window.lite)
        self.hdr_flag = HdrFlag()
        if window.lite:
            self.build_lite_share_panel(self.layout(), choose, info)
        else:
            self.build_full_share_form(layout, choose, info)
        self.player.loading_finished.connect(self.refresh_range)
        self.player.media.durationChanged.connect(self.refresh_range)
        self.refresh_range()

    def build_lite_share_panel(self, layout, choose, info):
        container = QWidget()
        panel_layout = QVBoxLayout(container)
        panel_layout.setContentsMargins(0, 0, 0, 0)
        panel_layout.setSpacing(0)
        self.share_header = ShareBarHeader(self.share_button, self.picture_tag, self.hdr_flag)
        self.share_header.toggled.connect(lambda: self.set_share_expanded(not self.share_expanded))
        panel_layout.addWidget(self.share_header)
        self.share_body = QWidget()
        body_layout = QVBoxLayout(self.share_body)
        body_layout.setContentsMargins(*([SIZES["panel_padding"]] * 4))
        body_layout.setSpacing(8)
        self.build_lite_share_form(body_layout, choose, info)
        panel_layout.addWidget(self.share_body)
        self.share_panel = WorkAreaFrame(container)
        layout.addWidget(self.share_panel)
        self.share_expanded = False
        self.share_body.hide()

    def build_full_share_form(self, layout, choose, info):
        form = QGridLayout()
        form.setVerticalSpacing(10)
        form.setHorizontalSpacing(6)
        form.setColumnStretch(1, 1)
        self.custom_title = QLineEdit()
        self.custom_title.setPlaceholderText(translate("browse", "Required; .mp4 is appended"))
        self.custom_title.setAccessibleName(translate("browse", "Custom title"))
        self.custom_title.textChanged.connect(self.update_share)
        form.addWidget(QLabel(translate("browse", "Custom title")), 0, 0)
        form.addWidget(self.custom_title, 0, 1, 1, 4)
        self.destination.setMinimumWidth(240)
        self.destination.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        form.addWidget(QLabel(translate("browse", "Output folder")), 1, 0)
        form.addWidget(self.destination, 1, 1)
        form.addWidget(choose, 1, 2)
        self.mode.setFixedWidth(140)
        mode_label = QLabel(translate("browse", "Share"))
        mode_label.setContentsMargins(12, 0, 0, 0)
        form.addWidget(mode_label, 1, 3)
        form.addWidget(self.mode, 1, 4)
        divider = QFrame()
        divider.setFixedHeight(1)
        role(divider, "divider")
        layout.addWidget(divider)
        layout.addLayout(form)
        layout.addSpacing(10)
        layout.addWidget(self.range_status)
        role(self.color_summary, "secondary")
        layout.addWidget(self.color_summary)
        footer = QHBoxLayout()
        role(info, "secondary")
        self.encoding_summary = info
        footer.addWidget(info, 1)
        footer.addWidget(self.picture_tag, 0, Qt.AlignmentFlag.AlignVCenter)
        footer.addWidget(self.hdr_flag, 0, Qt.AlignmentFlag.AlignVCenter)
        footer.addWidget(self.share_button)
        layout.addLayout(footer)

    def build_lite_share_form(self, layout, choose, info):
        form = QGridLayout()
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(8)
        form.setColumnStretch(1, 1)
        for row, text in enumerate(
            (
                translate("browse", "Folder"),
                translate("browse", "Range"),
                translate("browse", "Saves as"),
            )
        ):
            label = QLabel(text)
            role(label, "secondary")
            form.addWidget(label, row, 0)
        folder_row = QHBoxLayout()
        folder_row.setSpacing(8)
        folder_row.addWidget(self.destination, 1)
        folder_row.addWidget(choose)
        form.addLayout(folder_row, 0, 1)
        range_row = QHBoxLayout()
        range_row.setSpacing(8)
        self.mode.setFixedWidth(150)
        range_row.addWidget(self.mode)
        self.range_status.setWordWrap(True)
        range_row.addWidget(self.range_status, 1)
        form.addLayout(range_row, 1, 1)
        self.share_override = ""
        name_row = QHBoxLayout()
        name_row.setSpacing(8)
        self.share_name_label = ShareBarSummary()
        self.share_name_label.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Preferred)
        name_row.addWidget(self.share_name_label)
        self.share_rename_input = QLineEdit()
        self.share_rename_input.setFont(mono_font())
        self.share_rename_input.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.share_rename_input.setAccessibleName(translate("browse", "Share name"))
        self.share_rename_input.installEventFilter(self)
        self.share_rename_input.hide()
        name_row.addWidget(self.share_rename_input, 1)
        self.share_rename_button = tool(
            "pencil", translate("browse", "Rename this share"), self.start_share_rename
        )
        self.share_reset_button = tool(
            "rotate-ccw", translate("browse", "Use clip title"), self.reset_share_name
        )
        for button in (self.share_rename_button, self.share_reset_button):
            button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            name_row.addWidget(button)
        name_row.addStretch()
        form.addLayout(name_row, 2, 1)
        layout.addLayout(form)
        for label in (self.color_summary, info):
            label.setFont(font("sm", base=label.font()))
            role(label, "muted")
            layout.addWidget(label)

    def effective_share_name(self):
        if self.window.lite:
            return self.share_override or self.title_input.text().strip()
        return self.custom_title.text().strip()

    def start_share_rename(self):
        self.share_rename_input.setText(self.effective_share_name())
        self.share_name_label.hide()
        self.share_rename_button.hide()
        self.share_rename_input.show()
        self.share_rename_input.setFocus()
        self.share_rename_input.selectAll()

    def finish_share_rename(self, *, commit):
        if self.share_rename_input.isHidden():
            return
        if commit:
            name = self.share_rename_input.text().strip()
            self.share_override = name if name != self.title_input.text().strip() else ""
        self.share_rename_input.hide()
        self.share_name_label.show()
        self.share_rename_button.show()
        self.update_share()

    def reset_share_name(self):
        self.share_override = ""
        self.finish_share_rename(commit=False)
        self.update_share()

    def eventFilter(self, watched, event):
        if watched is getattr(self, "share_rename_input", None):
            if event.type() == QEvent.Type.FocusOut:
                self.finish_share_rename(commit=True)
            elif event.type() == QEvent.Type.KeyPress and event.key() in (
                Qt.Key.Key_Escape, Qt.Key.Key_Return, Qt.Key.Key_Enter
            ):
                self.finish_share_rename(commit=event.key() != Qt.Key.Key_Escape)
                self.share_rename_button.setFocus()
                return True
        return super().eventFilter(watched, event)

    def set_share_expanded(self, expanded):
        if self.share_expanded == expanded:
            return
        self.share_expanded = expanded
        if not expanded:
            self.finish_share_rename(commit=True)
        self.filename.setVisible(not expanded)
        self.verdict_switch.setVisible(not expanded)
        self.share_body.setVisible(expanded)
        self.share_header.set_expanded(expanded)

    def toggle_fullscreen(self):
        self.set_fullscreen(self.fullscreen_state is None)

    def set_fullscreen(self, enabled):
        window = self.window
        if self.fullscreen_transitioning:
            return
        if enabled == (self.fullscreen_state is not None):
            return
        if enabled and window.current_panel != "Browse":
            return
        self.fullscreen_transitioning = True
        cover = self.fullscreen_transition_cover
        try:
            cover.setStyleSheet(f"background: {COLORS['surface_video']};")
            cover.setGeometry(window.screen().geometry())
            cover.show()
            cover.raise_()
            QApplication.processEvents(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents)
            window.setUpdatesEnabled(False)
            self.player.video_container.layout_paused = True
            sizes = self.fullscreen_state[2] if not enabled else None
            self._set_fullscreen(enabled)
            QApplication.processEvents(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents)
            if (
                sizes is not None
                and self.fullscreen_state is None
                and window.current_panel == "Browse"
            ):
                window.splitter.setSizes(sizes)
            window.layout().activate()
            window.central.layout().activate()
            window.splitter.parentWidget().layout().activate()
            self.layout().activate()
            self.preview_panel.layout().activate()
            self.player.layout().activate()
        finally:
            self.player.video_container.layout_paused = False
            self.player.video_container.layout_surface()
            window.setUpdatesEnabled(True)
            if enabled and self.player.chrome_enabled:
                self.player.chrome_top.setUpdatesEnabled(True)
                self.player.chrome_bottom.setUpdatesEnabled(True)
            QApplication.processEvents(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents)
            cover.hide()
            if enabled and self.player.chrome_enabled:
                self.player.show_chrome()
            self.fullscreen_transitioning = False

    def _set_fullscreen(self, enabled):
        window = self.window
        if enabled:
            if window.current_panel != "Browse":
                return
            widgets = [window.navigation_strip, window.library_panel, window.left,
                       self.clip_panel, self.details]
            if window.lite:
                widgets.append(self.share_panel)
            layouts = [window.splitter.parentWidget().layout(), self.parentWidget().layout(),
                       self.layout(), self.player.layout()]
            self.fullscreen_state = (
                window.windowState(),
                window.geometry() if window.lite and not window.isMaximized() else window.saveGeometry(),
                window.splitter.sizes(),
                [(widget, not widget.isHidden()) for widget in widgets],
                [(layout, layout.contentsMargins()) for layout in layouts],
            )
            for widget in widgets:
                widget.hide()
            for layout in layouts:
                layout.setContentsMargins(0, 0, 0, 0)
            self.preview_panel.set_framed(False)
            window.panel_ground.show_drop = False
            window.showFullScreen()
            self.fullscreen_share_button.show()
            self.player.set_fullscreen_chrome(True, self.fullscreen_title())
        else:
            self.player.set_fullscreen_chrome(False)
            self.fullscreen_share_button.hide()
            state, geometry, sizes, widgets, layouts = self.fullscreen_state
            self.fullscreen_state = None
            for widget, visible in widgets:
                widget.setVisible(visible)
            for layout, margins in layouts:
                layout.setContentsMargins(margins)
            self.preview_panel.set_framed(True)
            window.panel_ground.show_drop = True
            window.setWindowState(state)
            if window.lite and not (state & Qt.WindowState.WindowMaximized):
                window.setGeometry(geometry)
            else:
                window.restoreGeometry(geometry)
            window.splitter.setSizes(sizes)
        set_icon(
            self.fullscreen_button,
            "minimize" if enabled else "maximize",
            "player_chrome_text" if enabled else None,
        )
        label = (
            translate("browse", "Exit fullscreen") + " · Esc / F / F11"
            if enabled
            else translate("browse", "Fullscreen") + " · F / F11"
        )
        self.fullscreen_button.setToolTip(label)
        self.fullscreen_button.setAccessibleName(label)
        self.player.setFocus()
        window.update_panel_focus(None, QApplication.focusWidget())
        window.panel_ground.update()

    def show_share_form(self):
        self.set_fullscreen(False)
        if self.window.lite:
            self.set_share_expanded(True)
            focus = self.share_button if self.share_button.isEnabled() else self.share_header.chevron
            focus.setFocus()
        else:
            self.custom_title.setFocus()

    def fullscreen_title(self):
        return (
            tag_prefix(self.clip, rich=True, on_video=True) + title(
                self.clip, self.window.registry, rich=True, mainline_separator=" | ",
                lowercase=self.window.settings.get("lowercase_generated_titles", True),
                rich_styles=title_styles(on_video=True),
                underline_first_mainline_word=(self.clip.get("tag") or "").strip().casefold() == "3rd",
            ) if self.clip else ""
        )

    def load(self, clip, *, prepared=False):
        same_source = (
            clip is not None
            and self.player.loaded_clip is not None
            and self.window.clip_load_key(clip)
            == self.window.clip_load_key(self.player.loaded_clip)
        )
        if clip and self.clip and clip["clip_id"] == self.clip["clip_id"] and same_source:
            self.picture_tag.update_game(clip["game"])
            if self.window.lite:
                self.clip = deepcopy(clip)
                self.render_title()
            elif clip["game"] != self.clip["game"]:
                self.clip["game"] = clip["game"]
                self.render_title()
            return
        clip_changed = (clip and clip["clip_id"]) != (self.clip and self.clip["clip_id"])
        self.clip = deepcopy(clip)
        self.picture_tag.load(clip)
        self.window.queue_work_glass()
        self.in_ms = clip["in_ms"] if clip else None
        self.out_ms = clip["out_ms"] if clip else None
        self.initial_range = bool(clip)
        if self.window.lite:
            if clip_changed:
                self.reset_share_name()
            self.restore_title()
        else:
            self.custom_title.clear()
        self.render_title()
        if not prepared and not same_source:
            self.player.load(clip)
        self.edit_button.setEnabled(bool(clip))
        self.refresh_range(default=True)
        self.window.update_share_controls()

    def edit_clip(self):
        if self.clip:
            self.window.start_atomic_edit(self.clip["clip_id"], "Browse")

    def render_title(self):
        colors = widget_colors(self.window)
        game_color = self.window.game_prefix_color(self.clip["game"]) if self.clip else None
        styles = title_styles(colors=colors, game_color=game_color)
        if self.window.lite:
            game = self.window.registry.game(self.clip["game"]) if self.clip else None
            self.title_code.setVisible(bool(game))
            self.title_code.setText(
                f'<span style="{styles["prefix"]}">{escape(game.code)}</span>' if game else ""
            )
            if not self.title_input.hasFocus() or not self.title_input.isModified():
                self.restore_title()
            self.title_input.setEnabled(bool(self.clip))
            for button in self.verdict_buttons.values():
                button.setEnabled(bool(self.clip))
            if self.clip:
                self.verdict_buttons[self.clip["triage"]].setChecked(True)
            elif checked := self.verdict_group.checkedButton():
                self.verdict_group.setExclusive(False)
                checked.setChecked(False)
                self.verdict_group.setExclusive(True)
        self.working_title.setText(
            tag_prefix(self.clip, rich=True) + title(
                self.clip, self.window.registry, rich=True, mainline_separator=" | ",
                lowercase=self.window.settings.get("lowercase_generated_titles", True),
                rich_styles=styles,
                underline_first_mainline_word=(self.clip.get("tag") or "").strip().casefold() == "3rd",
            ) if self.clip else ""
        )
        self.filename.setText(Path(self.clip["source_path"]).name if self.clip else "")
        if self.fullscreen_state is not None:
            self.player.chrome_title.setText(self.fullscreen_title())
            self.player.update_chrome_geometry()

    def saved_title(self):
        return (self.clip["mainline"] or "") if self.clip else ""

    def restore_title(self):
        saved = self.saved_title()
        if self.title_input.text() != saved:
            self.title_input.setText(saved)
        self.title_input.setModified(False)

    def save_title(self):
        if self.clip:
            value = self.title_input.text().strip()
            if value != self.saved_title().strip():
                self.window.set_lite_fields(self.clip["clip_id"], mainline=value or None)
        self.restore_title()

    def set_verdict(self, verdict):
        if self.clip and self.clip["triage"] != verdict:
            self.window.set_lite_fields(self.clip["clip_id"], triage=verdict)
            self.render_title()

    def handle_lite_key(self, event, focus, text_editing):
        if not self.clip:
            return False
        key = event.key()
        if event.modifiers() & ~Qt.KeyboardModifier.KeypadModifier:
            return False
        enter = key in {Qt.Key.Key_Return, Qt.Key.Key_Enter}
        if focus is self.title_input and (enter or key == Qt.Key.Key_Escape):
            if enter:
                self.save_title()
            else:
                self.restore_title()
            self.player.setFocus()
            return True
        if text_editing:
            return False
        if self.fullscreen_state is None and (enter or key == Qt.Key.Key_F2):
            if not event.isAutoRepeat():
                self.title_input.setFocus()
            return True
        verdicts = {Qt.Key.Key_U: None, Qt.Key.Key_K: "keep", Qt.Key.Key_D: "discard"}
        if key in verdicts:
            if not event.isAutoRepeat():
                self.set_verdict(verdicts[key])
            return True
        return False

    def handle_key(self, event, focus):
        window = self.window
        playback = window.playback_keys
        text_editing = playback.text_editing(focus)
        key = event.key()
        modifiers = event.modifiers()
        if window.lite and focus in (
            self.share_header.chevron, self.share_button, self.share_rename_button, self.share_reset_button
        ) and not (modifiers & ~Qt.KeyboardModifier.KeypadModifier):
            if key == Qt.Key.Key_Space:
                return False
            if key in {Qt.Key.Key_Return, Qt.Key.Key_Enter}:
                if not event.isAutoRepeat():
                    focus.click()
                return True
        playback.clear_reject_enter(event, text_editing)
        if key == Qt.Key.Key_Escape and self.fullscreen_state is not None:
            self.set_fullscreen(False)
            return True
        if window.lite and self.handle_lite_key(event, focus, text_editing):
            return True
        if self.fullscreen_state is not None and not text_editing and not modifiers:
            if key in {Qt.Key.Key_Comma, Qt.Key.Key_Period}:
                self.player.media.stepFrame(key == Qt.Key.Key_Period)
                return True
            if key in {Qt.Key.Key_BracketLeft, Qt.Key.Key_BracketRight}:
                window.navigate(-1 if key == Qt.Key.Key_BracketLeft else 1)
                return True
            if key in {Qt.Key.Key_Up, Qt.Key.Key_Down}:
                volume = self.player.volume
                current = volume.value()
                if key == Qt.Key.Key_Up:
                    volume.setValue(min(100, (current // 5 + 1) * 5))
                else:
                    volume.setValue(max(0, (current - 1) // 5 * 5))
                self.player.show_fullscreen_feedback(
                    "volume-2" if key == Qt.Key.Key_Up else "volume-1",
                    volume.value(),
                )
                return True
        if (
            key in {Qt.Key.Key_F, Qt.Key.Key_F11}
            and modifiers == Qt.KeyboardModifier.NoModifier
            and not text_editing
        ):
            if not event.isAutoRepeat():
                self.toggle_fullscreen()
            return True
        if playback.space_before_text(event, text_editing):
            return True
        if focus is window.command and window.editing_page.handle_command_key(event):
            return True
        if text_editing:
            return playback.handle_text_key(event, focus)
        if playback.navigate_or_seek(event):
            return True
        return not modifiers and (playback.start_space(event) or playback.mark_range(event))

    def expected_clip(self):
        return self.window.expected_browse_clip()

    def prepare_leave(self, target):
        self.set_fullscreen(False)
        self.window.thumbnails.retain(set())

    def prepare_enter(self, previous, *, export_entry=False):
        self.retained_id = None
        self.window.browse_id = self.window.browse_selected_id
        self.window.browse_newest = True

    def leave(self, target=None):
        self.set_fullscreen(False)
        self.clip = None
        self.picture_tag.load(None)
        self.in_ms = self.out_ms = None
        if self.window.lite:
            self.reset_share_name()
            self.restore_title()
        else:
            self.custom_title.clear()
        self.render_title()
        self.refresh_range()
        self.window.update_share_controls()

    def valid_range(self):
        return (
            isinstance(self.in_ms, int) and isinstance(self.out_ms, int)
            and 0 <= self.in_ms < self.out_ms <= self.player.media.duration()
        )

    def mark(self, endpoint):
        if not self.clip or not self.player.media.duration():
            return
        if endpoint == "in":
            self.in_ms = self.player.media.position()
        else:
            self.out_ms = self.player.media.position()
        self.refresh_range(default=True)

    def clear_range(self):
        self.in_ms = self.out_ms = None
        self.refresh_range(default=True)

    def refresh_range(self, *args, default=False):
        valid = self.valid_range()
        if self.initial_range and self.player.media.duration() > 0:
            default = True
            self.initial_range = False
        slider = self.player.seek
        slider.marker_range = (self.in_ms, self.out_ms) if valid else (None, None)
        slider.pending_in = None if valid else self.in_ms
        slider.pending_out = None if valid else self.out_ms
        slider.update()
        self.mode.model().item(1).setEnabled(valid)
        if default or (self.mode.currentData() and not valid):
            self.mode.setCurrentIndex(1 if valid else 0)
        if valid:
            self.range_status.setText(
                translate(
                    "browse", "Temporary range · {start:.3f}–{end:.3f}s · {duration:.3f}s"
                ).format(
                    start=self.in_ms / 1000,
                    end=self.out_ms / 1000,
                    duration=(self.out_ms - self.in_ms) / 1000,
                )
            )
        elif self.in_ms is not None or self.out_ms is not None:
            self.range_status.setText(
                translate("browse", "I/O incomplete or invalid · correct markers to share range")
            )
        else:
            self.range_status.setText(translate("browse", "I/O changes apply to this preview only"))
        self.update_share()

    def update_share(self, *args):
        # Signals may fire while controls are still being constructed.
        if not hasattr(self, "share_button"):
            return
        hdr = bool(self.clip and self.window.media_info.get(self.clip["source_path"], {}).get("hdr"))
        self.color_summary.setVisible(hdr)
        summary = ColorPolicy.from_settings(self.window.settings).for_source(self.clip["source_path"]).summary if hdr else ""
        self.color_summary.setText(summary)
        self.hdr_flag.set_summary(summary)
        if not self.window.lite:
            self.encoding_summary.setWordWrap(hdr)
        available = bool(self.clip and Path(self.clip["source_path"]).is_file())
        sharing = bool(self.clip and self.window.activities.active_share(self.clip["clip_id"]))
        completed = bool(
            self.clip and self.window.share_completed
            and self.window.share_context == ("Browse", self.clip["clip_id"])
        )
        if hasattr(self, "picture_tag"):
            self.picture_tag.setEnabled(available and not sharing)
        if not self.window.lite:
            self.delete_button.setEnabled(available)
        name = self.effective_share_name()
        if self.window.lite:
            range_label = translate("browse", "Whole clip")
            time_span = ""
            if self.mode.currentData() and self.valid_range():
                start, end = (
                    f"{ms // 60000:02d}:{ms // 1000 % 60:02d}" for ms in (self.in_ms, self.out_ms)
                )
                range_label = translate("browse", "Selected range · {start}–{end}").format(
                    start=start, end=end
                )
                time_span = f"{start}–{end}"
            self.share_header.set_range(range_label, time_span)
            self.share_header.summary.set_summary(self.destination.text().strip(), name)
            self.share_name_label.set_summary("", name)
            self.share_reset_button.setVisible(bool(self.share_override))
            self.share_rename_button.setEnabled(available)
        self.fullscreen_share_button.setEnabled(available and not sharing and not completed)
        share_label = (
            translate("browse", "Share in progress")
            if sharing
            else translate("browse", "Shared")
            if completed
            else translate("browse", "Share")
        )
        if self.share_button.text() != share_label:
            self.share_button.setText(share_label)
        hint = (
            translate("browse", "Share in progress · Open Output Jobs for progress")
            if sharing
            else translate("browse", "Shared")
            if completed
            else translate("browse", "Share")
        )
        self.share_button.setToolTip(
            translate("browse", "Add a title or rename")
            if self.window.lite and not name and not sharing and not completed
            else hint
        )
        self.fullscreen_share_button.setToolTip(hint)
        self.fullscreen_share_button.setAccessibleName(hint)
        for control in (self.share_button, self.fullscreen_share_button):
            if control.property("shareCompleted") != completed:
                control.setProperty("shareCompleted", completed)
                control.style().unpolish(control)
                control.style().polish(control)
        self.share_button.setLayoutDirection(
            Qt.LayoutDirection.RightToLeft if completed else Qt.LayoutDirection.LeftToRight
        )
        if completed:
            self.share_button.setIcon(success_check_icon(16))
            self.fullscreen_share_button.setIcon(success_check_icon(20))
        for control in self.marker_buttons:
            control.setEnabled(available and self.player.media.duration() > 0)
        self.share_button.setEnabled(
            available and not sharing and not completed and bool(name)
            and bool(self.destination.text().strip())
            and (not self.mode.currentData() or self.valid_range())
        )

    def update_clip_actions(self):
        self.recycle_action.setEnabled(
            bool(self.clip and Path(self.clip["source_path"]).is_file())
            and not self.window.activities.busy()
        )

    def delete_source(self):
        if not self.clip or self.window.worker is not None or self.window.atomic_edit:
            return
        if self.window.lite and self.window.activities.busy():
            self.window.error(translate("browse", "Wait for the current operation to finish"))
            return
        candidates = preview(self.window.catalogue, self.window.media_info, clip_id=self.clip["clip_id"])
        if not candidates:
            return
        candidate = candidates[0]
        if candidate.problem:
            self.window.error(candidate.problem)
            return
        path = candidate.display_path or candidate.path
        title, message = (
            (
                translate("browse", "Move to Recycle Bin…"),
                translate(
                    "browse",
                    "Move this video to the Recycle Bin?\n{path}\n\nThe catalog record remains as unavailable.",
                ).format(path=path),
            )
            if self.window.lite
            else (
                translate("browse", "Delete source permanently?"),
                translate(
                    "browse",
                    "Permanently delete this video?\n{path}\n\nBypasses the Recycle Bin and cannot be undone. Catalog records and references from projects and reviews remain as unavailable.",
                ).format(path=path),
            )
        )
        answer = QMessageBox.warning(
            self, title, message,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.player.load(None)
        self.window.player.load(None)
        self.window.export_player.load(None)

        def done(results):
            self.leave()
            self.window.refresh_library()
            status = results[0][1]
            if status == "Deleted":
                status = (
                    translate("browse", "Moved to Recycle Bin")
                    if self.window.lite
                    else translate("deletion", "Deleted")
                )
                self.window.notifications.message(status)
            else:
                self.window.notifications.report(f"error:{status}", status)

        self.window.background(
            lambda cancelled, progress: delete_reviewed(
                self.window.catalogue, candidates,
                remove=recycle_original if self.window.lite else delete_original, cancelled=cancelled,
                progress=progress, require_discard=False, lite=self.window.lite,
            ), done,
        )

    def choose_folder(self):
        folder = QFileDialog.getExistingDirectory(
            self, translate("browse", "Share folder"), self.destination.text()
        )
        if folder:
            self.destination.setText(folder)

    def share(self):
        if self.window.lite and self.title_input.isModified():
            self.save_title()
        self.update_share()
        if not self.share_button.isEnabled():
            return
        clip = deepcopy(self.clip)
        clip.update(in_ms=self.in_ms, out_ms=self.out_ms)
        custom = self.effective_share_name()
        destination = self.destination.text().strip()
        selected_range = self.mode.currentData()
        quality = share_quality(self.window.settings.get("share_quality", "native"))
        color_policy = ColorPolicy.from_settings(self.window.settings).for_source(clip["source_path"])
        folders = self.window.catalogue.folders()
        picture_request = self.picture_tag.request()
        self.window.settings["share_folder"] = destination
        self.window.save_settings()
        self.window.activities.submit(
            "Share",
            translate("browse", "Share · {game}").format(
                game=clip["game"] or translate("browse", "Unassigned")
            ),
            lambda cancelled, progress: share_clip(
                clip, self.window.registry, destination, folders, custom=custom,
                selected_range=selected_range, cancelled=cancelled,
                detailed_progress=progress,
                quality=quality,
                color_policy=color_policy,
                picture_request=picture_request, catalogue=self.window.catalogue,
            ),
            clip_id=clip["clip_id"],
            subtitle=f"{safe_stem(custom)}.mp4",
            destination=destination,
        )
        if self.window.lite:
            self.set_share_expanded(False)
        self.window.flash_share(self.share_button)
        if self.fullscreen_state is not None:
            self.window.flash_share(self.fullscreen_share_button)
