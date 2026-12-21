import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QPoint, QRect, QSignalBlocker, QSize, Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .config import title
from .overview import (
    PERIOD_DAYS,
    capture_period_bounds,
    compact_capture_time,
    relative_capture_time,
)
from .parsing import query_clips
from .theme import SIZES, game_palette, role, title_styles, widget_colors
from .ui_menus import ChoiceFilterButton, FilterMenuButton
from .widgets import (
    CLIP_ROLE,
    ClipDelegate,
    ClipList,
    ClipScrollFade,
    FlowLayout,
    add_search_icon,
    page,
    set_icon,
    tag_prefix,
    tool,
)

translate = QCoreApplication.translate


class LibraryFilterLayout(FlowLayout):
    """Wrap visible filters per page while sharing the library minimum width."""

    def __init__(self, shared, browse, captured, actions):
        super().__init__()
        self.page_buttons = (shared + (captured,), browse)
        self.actions = actions
        self.first_row = shared[:2] + browse[:2]
        self.second_row = shared[2:] + browse[2:] + (captured,) + actions
        self.all_buttons = shared + browse + (captured,) + actions
        for button in self.all_buttons:
            self.addWidget(button)

    @staticmethod
    def button_size(button):
        return button.sizeHint().expandedTo(button.minimumSizeHint()).expandedTo(button.minimumSize())

    def row_width(self, buttons):
        return sum(self.button_size(button).width() for button in buttons) + self.spacing() * (len(buttons) - 1)

    def single_line_width(self):
        return max(self.row_width(buttons + self.actions) for buttons in self.page_buttons)

    def minimumSize(self):
        width = max(self.row_width(row) for buttons in self.page_buttons
                    for row in (buttons[:2], buttons[2:] + self.actions))
        return QSize(width, self.heightForWidth(width))

    def _arrange(self, rect, *, measure=False):
        visible = tuple(button for button in self.all_buttons if not button.isHidden())
        wrapped = rect.width() < self.row_width(visible)
        rows = (self.first_row, self.second_row) if wrapped else (self.all_buttons,)
        y = rect.y()
        for row in rows:
            height = max(self.button_size(button).height() for button in row)
            if not measure:
                self.place_row(row, rect, y, height)
            y += height + self.spacing()
        return y - rect.y() - self.spacing()

    def place_row(self, buttons, rect, y, height):
        x = rect.x()
        for index in range(self.count()):
            item = self.itemAt(index)
            button = item.widget()
            if item.isEmpty() or button not in buttons:
                continue
            if button is self.actions[0]:
                x = rect.right() + 1 - self.row_width(self.actions)
            size = self.button_size(button)
            item.setGeometry(QRect(x, y + (height - size.height()) // 2, size.width(), size.height()))
            x += size.width() + self.spacing()


class ClipLibrary:
    def __init__(self, window):
        self.window = window

    def make_library_filter_buttons(self):
        options = (
            [
                (translate("clip_library", "Unsorted"), None),
                (translate("clip_library", "Keep"), "keep"),
                (translate("clip_library", "Delete later"), "discard"),
            ]
            if self.window.lite
            else [
                (translate("clip_library", "Pending"), None),
                (translate("clip_library", "Keep"), "keep"),
                (translate("clip_library", "Discard"), "discard"),
            ]
        )
        buttons = (
            FilterMenuButton(
                translate("clip_library", "Clips"),
                translate("clip_library", "All clips"),
                options,
                selected={None, "keep"},
                summarize_verdicts=True,
            ),
            FilterMenuButton(
                translate("clip_library", "Games"),
                translate("clip_library", "All games"),
                [(translate("clip_library", "Uncategorized"), "")],
            ),
        )
        if self.window.lite:
            return buttons
        return (
            *buttons,
            FilterMenuButton(
                translate("clip_library", "Projects"),
                translate("clip_library", "All clips"),
                empty_text=translate("clip_library", "No projects"),
            ),
        )

    def library_filter_buttons(self, panel):
        window = self.window
        return window.browse_filter_buttons if panel == "Browse" else window.shared_filter_buttons

    def update_minimum_width(self):
        window = self.window
        common = (window.unavailable_toggle, window.time_sort)
        if window.lite:
            minimum = max(
                max(button.minimumWidth(), button.minimumSizeHint().width())
                for button in window.shared_filter_buttons + window.browse_filter_buttons + common
            )
        else:
            minimum = self.filter_row.minimumSize().width()
            self.filter_row.invalidate()
        inset = 0
        for layout in (window.library_panel.layout(), window.left.layout(), window.library_toolbar.layout(),
                       window.filters.layout(), self.filter_row):
            margins = layout.contentsMargins()
            inset += margins.left() + margins.right()
        window.library_panel.setMinimumWidth(minimum + inset)
        if not window.lite:
            self.single_line_width = self.filter_row.single_line_width() + inset

    def show_clip_context_menu(self, position):
        window = self.window
        item = window.library.itemAt(position)
        if item is None or window.current_panel == "Editing":
            return
        window.context_clip_id = item.data(Qt.ItemDataRole.UserRole)
        window.clip_context_menu.popup(window.library.viewport().mapToGlobal(position))

    def highlight_home_clip(self, item):
        window = self.window
        window.library.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
        window.library.blockSignals(True)
        window.library.clearSelection()
        window.library.setCurrentItem(item)
        item.setSelected(True)
        window.library.blockSignals(False)
        window.library.viewport().update()

    def browse_library_clip(self, item):
        window = self.window
        if window.current_panel not in {"Home", "Session"}:
            return
        clip_id = item.data(Qt.ItemDataRole.UserRole)
        window.browse_selected_id = clip_id
        widened = window.current_panel == "Home" and self.widen_browse_filters(clip_id)
        if window.browse_search.text():
            with QSignalBlocker(window.browse_search):
                window.browse_search.clear()
        window.panel("Browse")
        for index in range(window.library.count()):
            candidate = window.library.item(index)
            if candidate.data(Qt.ItemDataRole.UserRole) == clip_id:
                window.library.setCurrentItem(candidate)
                window.library.scrollToItem(candidate)
                if widened:
                    window.notifications.message(
                        translate("clip_library", "Filters widened to show this clip")
                    )
                break

    def widen_browse_filters(self, clip_id):
        window = self.window
        clip = window.catalogue.clip(clip_id)
        clips, games, *project_filters = window.browse_filter_buttons
        changed = False
        for control, value in ((clips, clip["triage"]), (games, clip["game"] or "")):
            selected = control.selected_values()
            if value not in selected:
                with QSignalBlocker(control):
                    control.set_selected_values(selected | {value})
                changed = True
        for projects in project_filters:
            if projects.all_selected():
                continue
            selected = projects.selected_values()
            memberships = window.catalogue.memberships(clip_id)
            if not selected.intersection(memberships):
                choice = next((
                    project["project_id"] for project in window.catalogue.projects()
                    if project["project_id"] in memberships
                ), None)
                with QSignalBlocker(projects):
                    projects.set_selected_values(selected | {choice} if choice else ())
                changed = True
        if changed:
            self.update_minimum_width()
        return changed

    def edit_context_clip(self):
        window = self.window
        if window.context_clip_id:
            window.start_atomic_edit(window.context_clip_id, window.current_panel)

    def open_context_file_location(self):
        window = self.window
        clip = window.catalogue.clip(window.context_clip_id) if window.context_clip_id else None
        if clip is None:
            return
        source = Path(clip["source_path"])
        try:
            if not source.parent.is_dir():
                raise OSError(
                    translate("clip_library", "Source folder is unavailable: {parent}").format(
                        parent=source.parent
                    )
                )
            if source.is_file() and sys.platform == "win32":
                subprocess.Popen(["explorer.exe", "/select,", str(source)])
            elif not QDesktopServices.openUrl(QUrl.fromLocalFile(str(source.parent))):
                raise OSError(
                    translate("clip_library", "Could not open source folder: {parent}").format(
                        parent=source.parent
                    )
                )
        except OSError as error:
            QMessageBox.warning(window, translate("clip_library", "Open file location"), str(error))

    def restore_library_scroll(self, position):
        window = self.window
        horizontal, vertical = position
        window.library.horizontalScrollBar().setValue(horizontal)
        window.library.verticalScrollBar().setValue(vertical)

    def refresh_references(self):
        window = self.window
        if not window._navigating:
            window.source_stats.clear()
        window.library_items_cache.clear()
        window.update_history_controls()
        window.refreshing = True
        clips = {clip["clip_id"]: clip for clip in window.catalogue.clips()}
        window.game_palette = game_palette(clips.values())
        projects = window.catalogue.projects()
        window.update_collection_controls(projects)
        for _clips, games, *project_filters in (
            window.shared_filter_buttons, window.browse_filter_buttons
        ):
            for project_filter in project_filters:
                project_filter.set_options([
                    (project["name"], project["project_id"]) for project in projects
                ])
            games.set_options(
                [
                    (translate("clip_library", "Uncategorized"), ""),
                    *((name, name) for name in window.registry.games),
                ]
            )
        if not window.lite:
            window.workspace.refresh_references()
        window.folder_controller.refresh_folders(clips)
        window.refresh_session_games(list(clips.values()))
        window.refresh_session_status(clips)
        window.refreshing = False
        window.reference_stamp = window.catalogue_stamp()
        window.schedule_preload()

    def render_card(self, item, clip):
        window = self.window
        previous = item.data(CLIP_ROLE) or {}
        compact_card = window.current_panel in {"Home", "Session", "Editing", "Export"}
        available = (
            ""
            if window.source_available(clip["source_path"])
            else translate("clip_library", " [unavailable]")
        )
        selected = ["mainline"] if window.lite else None
        card_title = tag_prefix(clip) + title(
            {**clip, "mainline": (clip.get("mainline") or "").strip()},
            window.registry,
            selected=selected,
            prefix_separator=" " if window.lite else "_",
            lowercase=window.settings.get("lowercase_generated_titles", True),
            mainline_separator=" | ",
        )
        browse_details = None
        compact_time = None
        captured = None
        if window.current_panel == "Browse":
            captured = window.capture_datetime(clip)
            capture_label = relative_capture_time(captured)
            folder_name = window.clip_folder_names.get(clip["clip_id"], "Unlinked")
            browse_details = f"{capture_label} · {folder_name}"
        elif window.current_panel in {"Home", "Session"}:
            captured = window.capture_datetime(clip)
            compact_time = compact_capture_time(captured)
        rating = f" · R{clip['rating']}" if clip["rating"] is not None else ""
        folder_name = window.clip_folder_names.get(clip["clip_id"], "Unlinked")
        hdr = bool(window.media_info.get(clip["source_path"], {}).get("hdr"))
        details = browse_details or (
            translate("clip_library", "{game}{rating} · {folder}").format(
                game=clip["game"] or translate("clip_library", "Unassigned"),
                rating=rating,
                folder=folder_name,
            )
        )
        item.setText(f"{card_title}\n{details}{' HDR' if hdr else ''}{available}")
        tooltip = item.text()
        if window.current_panel in {"Browse", "Home", "Session"} and captured is not None:
            tooltip += translate("clip_library", "\nCaptured: {timestamp}").format(
                timestamp=captured.astimezone().strftime("%Y-%m-%d %H:%M:%S")
            )
        item.setToolTip(tooltip + "\n" + clip["source_path"])
        item.setData(Qt.ItemDataRole.UserRole, clip["clip_id"])
        game_color = window.game_prefix_color(clip["game"])
        item.setData(
            CLIP_ROLE,
            {
                "title": card_title,
                "rich_title": tag_prefix(
                    clip,
                    rich=True,
                    size_role="md" if window.current_panel == "Browse" or compact_card else "base",
                )
                + title(
                    {**clip, "mainline": (clip.get("mainline") or "").strip()},
                    window.registry,
                    selected=selected,
                    prefix_separator=" " if window.lite else "_",
                    rich=True,
                    lowercase=window.settings.get("lowercase_generated_titles", True),
                    rich_styles=title_styles(
                        card=True,
                        library=False,
                        compact_card=compact_card,
                        colors=widget_colors(window),
                        game_color=game_color,
                    ),
                    mainline_separator=" | ",
                    underline_first_mainline_word=(clip.get("tag") or "").strip().casefold()
                    == "3rd",
                ),
                "browse_details": browse_details,
                "compact_time": compact_time,
                "compact_card": compact_card,
                "game": clip["game"],
                "game_color": game_color,
                "rating": clip["rating"],
                "folder": folder_name,
                "hdr": hdr,
                "triage": clip["triage"],
                "verdict_glyph": (
                    {"keep": "star", "discard": "trash-2"}.get(clip["triage"], "dot")
                    if window.lite else None
                ),
                "unavailable": bool(available),
                "thumbnail": previous.get("thumbnail") if window.current_panel == "Browse" else None,
                "thumbnail_key": previous.get("thumbnail_key") if window.current_panel == "Browse" else None,
            },
        )

    def schedule_thumbnails(self, *_args):
        window = self.window
        if window.current_panel == "Browse" and hasattr(window, "thumbnail_timer"):
            window.thumbnail_timer.start(30)

    def resume_thumbnails(self):
        window = self.window
        if (window.current_panel != "Browse" or window.thumbnail_timer.isActive()
                or window.browse.player.awaiting_frame):
            return
        item = window.library.currentItem()
        first = None
        if item is not None and window.library.visualItemRect(item).intersects(
            window.library.viewport().rect()
        ):
            first = (item.data(CLIP_ROLE) or {}).get("thumbnail_key")
        window.thumbnails.resume(first)

    def request_visible_thumbnails(self):
        window = self.window
        if window.current_panel != "Browse" or not window.library.count():
            window.thumbnails.retain(set())
            return
        viewport = window.library.viewport()
        top = window.library.indexAt(QPoint(4, 0)).row()
        bottom = window.library.indexAt(QPoint(4, max(0, viewport.height() - 1))).row()
        top = max(0, top)
        bottom = window.library.count() - 1 if bottom < 0 else bottom
        screen = max(1, bottom - top + 1)
        clips = {clip["clip_id"]: clip for clip in window.catalogue.clips()}
        visible = list(range(top, bottom + 1))
        selected = window.library.currentRow()
        if selected in visible:
            visible.remove(selected)
            visible.insert(0, selected)
        nearby = [
            row
            for distance in range(1, screen + 1)
            for row in (top - distance, bottom + distance)
            if 0 <= row < window.library.count()
        ]
        needed = []
        for row in visible + nearby:
            item = window.library.item(row)
            clip = clips.get(item.data(Qt.ItemDataRole.UserRole))
            if clip is None:
                continue
            media = window.media_info.get(clip["source_path"])
            duration = media["duration"] if media is not None and "duration" in media.keys() else None
            request_clip = {**clip, "duration": duration, "hdr": media.get("hdr") if media else None}
            key, image = window.thumbnails.request(request_clip, dispatch=False)
            window.thumbnail_status(item, key)
            if key is not None:
                needed.append(key)
            data = item.data(CLIP_ROLE) or {}
            if data.get("thumbnail_key") != key or data.get("thumbnail") is not image:
                data["thumbnail_key"] = key
                data["thumbnail"] = image
                item.setData(CLIP_ROLE, data)
        window.thumbnails.retain(
            needed, paused=window.transition_pending or window.browse.player.awaiting_frame
        )

    def thumbnail_status(self, item, key):
        window = self.window
        tooltip = item.toolTip().split("\nThumbnail unavailable:", 1)[0]
        failure = window.thumbnails.errors.get(key)
        item.setToolTip(
            tooltip
            + (
                translate("clip_library", "\nThumbnail unavailable: {failure}").format(
                    failure=failure
                )
                if failure
                else ""
            )
        )

    def thumbnail_ready(self, clip_id, key, image):
        window = self.window
        if window.current_panel != "Browse":
            return
        clip = window.catalogue.clip(clip_id)
        if clip is None:
            return
        hdr = window.media_info.get(clip["source_path"], {}).get("hdr")
        if window.thumbnails.signature({**clip, "hdr": hdr}) != key:
            return
        for row in range(window.library.count()):
            item = window.library.item(row)
            if item.data(Qt.ItemDataRole.UserRole) != clip_id:
                continue
            data = item.data(CLIP_ROLE) or {}
            if data.get("thumbnail_key") == key:
                window.thumbnail_status(item, key)
                data["thumbnail"] = image
                item.setData(CLIP_ROLE, data)
            break

    def refresh_browse_times(self):
        window = self.window
        if window.current_panel != "Browse":
            return
        clips = {clip["clip_id"]: clip for clip in window.catalogue.clips()}
        for index in range(window.library.count()):
            item = window.library.item(index)
            clip = clips.get(item.data(Qt.ItemDataRole.UserRole))
            if clip is not None:
                window.render_card(item, clip)

    def refresh_library_times(self):
        window = self.window
        if window.current_panel not in {"Home", "Session"}:
            return
        clips = {clip["clip_id"]: clip for clip in window.catalogue.clips()}
        for index in range(window.library.count()):
            item = window.library.item(index)
            clip = clips.get(item.data(Qt.ItemDataRole.UserRole))
            if clip is not None:
                window.render_card(item, clip)

    def browse_sort_key(self, clip):
        window = self.window
        captured = window.capture_datetime(clip)
        return captured.isoformat() if captured else "", clip["source_path"]

    def filtered_clips(self, clips, panel):
        window = self.window
        if panel == "Browse":
            hidden = window.catalogue.hidden_deleted_ids()
            clips = [clip for clip in clips if clip["clip_id"] not in hidden]
            clips = query_clips(clips, window.browse_search.text(), window.registry)
        else:
            clips = query_clips(clips, window.search.text(), window.registry)
            if panel == "Session":
                excluded = window.catalogue.session_excluded_ids()
                clips = [clip for clip in clips if clip["clip_id"] not in excluded]
                bounds = capture_period_bounds(window.captured_filter.selected)
                if bounds is not None:
                    clips = [
                        clip for clip in clips
                        if (captured := window.capture_datetime(clip)) is not None
                        and bounds[0] <= captured <= bounds[1]
                    ]
        if not window.settings.get(window.unavailable_setting_key(panel), False):
            clips = [clip for clip in clips if window.source_available(clip["source_path"])]
        clip_filter, game_filter, *project_filters = window.library_filter_buttons(panel)
        triage = clip_filter.selected_values()
        clips = [clip for clip in clips if clip["triage"] in triage]
        games = game_filter.selected_values()
        clips = [clip for clip in clips if (clip["game"] or "") in games]
        for project_filter in project_filters:
            if project_filter.all_selected():
                continue
            project_ids = set()
            for project_id in project_filter.selected_values():
                project_ids.update(window.catalogue.member_ids(project_id))
            clips = [clip for clip in clips if clip["clip_id"] in project_ids]
        clips.sort(
            key=window.browse_sort_key,
            reverse=window.browse_newest if panel == "Browse" else window.library_newest,
        )
        return clips

    def expected_browse_clip(self):
        window = self.window
        clips = window.filtered_clips(window.catalogue.clips(), "Browse")
        if not clips:
            return None
        candidate = window.browse_id if window.current_panel == "Browse" else window.browse_selected_id
        return next((clip for clip in clips if clip["clip_id"] == candidate), clips[0])

    def update_time_sort_control(self):
        window = self.window
        newest = window.browse_newest if window.current_panel == "Browse" else window.library_newest
        label = (
            translate("clip_library", "Newest first · Switch to oldest first")
            if newest
            else translate("clip_library", "Oldest first · Switch to newest first")
        )
        window.time_sort.setToolTip(label)
        window.time_sort.setAccessibleName(label)

    def toggle_time_sort(self):
        window = self.window
        if window.current_panel == "Browse":
            window.browse_newest = not window.browse_newest
        else:
            window.library_newest = not window.library_newest
        window.update_time_sort_control()
        window.refresh_library(reset_selection=True)

    def toggle_browse_sort(self):
        window = self.window
        window.toggle_time_sort()

    def unavailable_setting_key(self, panel):
        return "browse_show_unavailable_clips" if panel == "Browse" else "show_unavailable_clips"

    def update_unavailable_control(self):
        window = self.window
        checked = bool(window.settings.get(window.unavailable_setting_key(window.current_panel), False))
        window.unavailable_toggle.setChecked(checked)
        set_icon(window.unavailable_toggle, "eye" if checked else "eye-off")
        label = (
            translate("clip_library", "Unavailable clips shown · Hide unavailable clips")
            if checked
            else translate("clip_library", "Unavailable clips hidden · Show unavailable clips")
        )
        window.unavailable_toggle.setToolTip(label)
        window.unavailable_toggle.setAccessibleName(label)

    def toggle_unavailable(self, checked):
        window = self.window
        window.settings[window.unavailable_setting_key(window.current_panel)] = checked
        window.update_unavailable_control()
        window.save_settings()
        window.refresh_library(reset_selection=True)

    def update_browse_navigation(self):
        window = self.window
        row = window.library.currentRow()
        window.browse.player.previous_button.setEnabled(row > 0)
        window.browse.player.next_button.setEnabled(0 <= row < window.library.count() - 1)

    def remember_library_page(self, panel=None):
        window = self.window
        panel = panel or window.current_panel
        window.library_page_states[panel] = {
            "current": window.selected_id(window.library),
            "selected": {
                item.data(Qt.ItemDataRole.UserRole) for item in window.library.selectedItems()
            },
            "scroll": (
                window.library.horizontalScrollBar().value(),
                window.library.verticalScrollBar().value(),
            ),
        }

    def position_selected_clip(self):
        window = self.window
        row = window.library.currentRow()
        if row < 0:
            return
        window.library.doItemsLayout()
        scrollbar = window.library.verticalScrollBar()
        offset = scrollbar.value()
        anchor = window.library.item(max(0, row - 1))
        anchor_rect = window.library.visualItemRect(anchor)
        target = anchor_rect.top() + offset
        if row > 0:
            target += round(anchor_rect.height() * 2 / 3)
        scrollbar.setValue(target)

    def position_clip_page_once(self, panel):
        window = self.window
        if panel == "Export":
            return
        if panel != window.current_panel or panel in window.positioned_clip_pages:
            return
        window.positioned_clip_pages.add(panel)
        if window.library.currentRow() >= 0:
            window.position_selected_clip()

    def update_library_scroll_fades(self, *_args):
        window = self.window
        viewport = window.library.viewport()
        fade_height = 16
        window.library_top_fade.setGeometry(0, 0, viewport.width(), fade_height)
        window.library_bottom_fade.setGeometry(
            0, max(0, viewport.height() - fade_height), viewport.width(), fade_height
        )
        first = window.library.item(0)
        last = window.library.item(window.library.count() - 1)
        window.library_top_fade.setVisible(
            first is not None and window.library.visualItemRect(first).top() < 0
        )
        window.library_bottom_fade.setVisible(
            last is not None
            and window.library.visualItemRect(last).bottom() > viewport.rect().bottom()
        )
        window.library_top_fade.raise_()
        window.library_bottom_fade.raise_()

    def refresh_library_from_controls(self, *_args):
        window = self.window
        window.refresh_library(reset_selection=True)

    def update_library_bottom_padding(self):
        window = self.window
        name = window.current_panel
        padding = SIZES["panel_padding"]
        footer = getattr(window, "browse_deletion_footer", None)
        footer_shown = name == "Browse" and footer is not None and not footer.isHidden()
        # A list that ends the panel runs to its border; the bottom fade marks more rows.
        flush = name in {"Home", "Browse", "Export"} and not footer_shown
        window.left_layout.setContentsMargins(
            padding, padding if name == "Editing" else 0, padding, 0 if flush else padding,
        )

    def update_browse_deletion_footer(self, clips):
        window = self.window
        deleted = window.catalogue.hidden_deleted_ids()
        count = sum(
            clip["triage"] == "discard" and clip["clip_id"] not in deleted for clip in clips
        )
        window.browse_deletion_count.setText(
            translate("clip_library", "{count} marked for deletion").format(count=count)
        )
        window.browse_deletion_footer.setVisible(count > 0)
        self.update_library_bottom_padding()

    def refresh_library(self, *, reset_selection=False):
        window = self.window
        if window.current_panel == "Export":
            window.workspace.refresh(reset=reset_selection, restore=window.library_page_switch)
            window.library_page_switch = False
            return
        if not window._navigating:
            window.source_stats.clear()
            window.library_items_cache.clear()
        window.update_history_controls()
        if window.refreshing:
            return
        if window.current_panel == "Config":
            window.library_page_switch = False
            return
        try:
            window.clip_folder_names = window.catalogue.clip_folder_names()
            clips = window.catalogue.clips()
            if window.lite and window.current_panel == "Browse":
                self.update_browse_deletion_footer(clips)
            if window.current_panel == "Editing":
                if window.atomic_edit:
                    clips = [window.atomic_edit.draft[0]]
                else:
                    session = window.catalogue.state("session")
                    mapping = {clip["clip_id"]: clip for clip in clips}
                    clips = [mapping[clip_id] for clip_id in session["ids"]] if session else []
            else:
                all_clips = clips
                clips = window.filtered_clips(all_clips, window.current_panel)
                if window.current_panel == "Browse":
                    if reset_selection:
                        window.browse.retained_id = None
                    retained = window.browse.retained_id
                    if retained:
                        if any(clip["clip_id"] == retained for clip in clips):
                            window.browse.retained_id = None
                        else:
                            clip = next((clip for clip in all_clips if clip["clip_id"] == retained), None)
                            if clip and retained not in window.catalogue.hidden_deleted_ids() and (
                                window.settings.get("browse_show_unavailable_clips", False)
                                or window.source_available(clip["source_path"])
                            ):
                                clips.append(clip)
                                clips.sort(key=window.browse_sort_key, reverse=window.browse_newest)
                            else:
                                window.browse.retained_id = None
            if window.current_panel == "Session":
                window.update_session_queue(clips)
            signature = tuple(
                (
                    clip["clip_id"], clip["catalogue_modified_at"],
                    clip["source_path"],
                    (stamp.st_size, stamp.st_mtime_ns) if (
                        stamp := window.source_stat(clip["source_path"])
                    ) else None,
                    window.media_info.get(clip["source_path"], {}).get("created"),
                )
                for clip in clips
            )
            cached = window.library_items_cache.pop(window.current_panel, None)
            reusable_items = cached[1] if cached and cached[0] == signature else None
            page_state = (
                window.library_page_states.get(window.current_panel)
                if window.library_page_switch
                else None
            )
            selected = (
                set(page_state["selected"])
                if page_state
                else getattr(window, "_library_prior_selected", set()) if window.library_page_switch
                else {
                    item.data(Qt.ItemDataRole.UserRole)
                    for item in window.library.selectedItems()
                }
            )
            current = (
                page_state["current"] if page_state
                else getattr(window, "_library_prior_current", None) if window.library_page_switch
                else window.selected_id(window.library)
            )
            if reset_selection and window.current_panel in {"Home", "Browse", "Session"}:
                current = clips[0]["clip_id"] if clips else None
                selected = {current} if current else set()
                if window.current_panel == "Browse":
                    window.browse_selected_id = current
            elif window.current_panel == "Browse":
                current = window.browse_id
                if current not in {clip["clip_id"] for clip in clips}:
                    current = clips[0]["clip_id"] if clips else None
                selected = {current}
            if window.current_panel == "Editing" and window.atomic_edit:
                current = window.atomic_edit.clip_id
            elif window.current_panel == "Editing" and window.catalogue.state("session"):
                session = window.catalogue.state("session")
                current = session["ids"][session["index"]]
            horizontal_scroll = (
                page_state["scroll"][0]
                if page_state
                else window._library_prior_scroll[0] if window.library_page_switch
                else window.library.horizontalScrollBar().value()
            )
            scroll = (
                page_state["scroll"][1]
                if page_state
                else window._library_prior_scroll[1] if window.library_page_switch
                else window.library.verticalScrollBar().value()
            )
            if reset_selection:
                horizontal_scroll = scroll = 0
            anchor = window.library.itemAt(1, 1)
            anchor_id = anchor.data(Qt.ItemDataRole.UserRole) if anchor else None
            anchor_offset = window.library.visualItemRect(anchor).top() if anchor else 0
            window.library.blockSignals(True)
            window.library.clear()
            for index, clip in enumerate(clips):
                item = reusable_items[index] if reusable_items is not None else QListWidgetItem()
                if reusable_items is None:
                    window.render_card(item, clip)
                window.library.addItem(item)
                if clip["clip_id"] == current:
                    window.library.setCurrentItem(item)
                item.setSelected(clip["clip_id"] in selected or clip["clip_id"] == current)
            window.library.doItemsLayout()
            window.update_library_panel_count()
            if not page_state and not reset_selection:
                for index in range(window.library.count()):
                    item = window.library.item(index)
                    if item.data(Qt.ItemDataRole.UserRole) == anchor_id:
                        scroll = (
                            window.library.verticalScrollBar().value()
                            + window.library.visualItemRect(item).top()
                            - anchor_offset
                        )
                        break
            window.library.horizontalScrollBar().setValue(horizontal_scroll)
            window.library.verticalScrollBar().setValue(scroll)
            window.schedule_thumbnails()
            window.library.blockSignals(False)
            if window.current_panel == "Session":
                window.update_session_scope_outline()
            window.library_page_switch = False
            window.active_library_signature = signature
            if window.current_panel == "Browse":
                window.browse_id = current
                clip = window.catalogue.clip(current) if current else None
                window.browse.load(clip, prepared=window.take_prepared_clip("Browse", clip))
                window.update_browse_navigation()
                if window.lite:
                    window.update_history_controls()
                window.schedule_thumbnails()
            window.library_error.clear()
            window.library_error.hide()
        except ValueError as error:
            window.library_error.setText(str(error))
            window.library_error.show()
        window.schedule_preload()

    def select_clip(self, item, previous=None):
        window = self.window
        if not item:
            return
        clip_id = item.data(Qt.ItemDataRole.UserRole)
        if window.current_panel == "Browse":
            window.cancel_space()
            previous_retained = window.browse.retained_id
            if previous_retained != clip_id:
                window.browse.retained_id = None
            window.browse_id = clip_id
            window.browse_selected_id = clip_id
            window.browse.load(window.catalogue.clip(clip_id))
            window.update_browse_navigation()
            if window.lite:
                window.update_history_controls()
            if previous_retained and previous_retained != clip_id:
                window.refresh_library()
        elif window.current_panel == "Editing":
            window.switch_editing_clip(clip_id)
        elif window.current_panel == "Export":
            loaded = window.export_player.loaded_clip
            if loaded and loaded["clip_id"] != clip_id and not window.ensure_range_complete():
                window.workspace.restore_selection()
                return
            window.workspace.preview()
            window.workspace.remember()

    def navigate(self, offset):
        window = self.window
        if window.atomic_edit:
            return
        if window.current_panel == "Export":
            window.workspace.navigate(offset, select_current=True)
            return
        with window.active_player().continue_playback_on_navigation():
            if window.current_panel == "Browse":
                index = window.library.currentRow() + offset
                if 0 <= index < window.library.count():
                    window.library.setCurrentRow(index)
                return
            session = window.catalogue.state("session")
            if not session:
                return
            index = max(0, min(len(session["ids"]) - 1, session["index"] + offset))
            window.switch_editing_clip(session["ids"][index])

    def update_library_hover_row(self, hovered=None):
        window = self.window
        row = window.library.row(hovered) if hovered is not None else -1
        if row == window.library.library_hover_row:
            return
        previous = window.library.library_hover_row
        window.library.library_hover_row = row
        for changed in {previous, previous + 1, row, row + 1}:
            item = window.library.item(changed) if changed >= 0 else None
            if item is not None:
                window.library.viewport().update(window.library.visualItemRect(item))

    def build(self):
        window = self.window
        window.left, outer_left_layout = page()
        window.left.setObjectName("clipLibraryPane")
        outer_left_layout.setContentsMargins(0, 0, 0, 0)
        outer_left_layout.setSpacing(0)
        role(window.left, "sidebar")
        window.library_toolbar = QWidget()
        window.library_toolbar.setObjectName("libraryToolbar")
        toolbar_layout = QVBoxLayout(window.library_toolbar)
        padding = SIZES["panel_padding"]
        toolbar_layout.setContentsMargins(padding, padding, padding, 8)
        toolbar_layout.setSpacing(8)
        outer_left_layout.addWidget(window.library_toolbar)
        library_body = QWidget()
        role(library_body, "transparent")
        left_layout = QVBoxLayout(library_body)
        left_layout.setSpacing(8)
        window.left_layout = left_layout
        outer_left_layout.addWidget(library_body, 1)
        window.search = QLineEdit()
        window.search.setProperty("librarySearch", True)
        if window.lite:
            add_search_icon(window.search)
        window.search.setPlaceholderText(
            translate("clip_library", "Search clips")
            if window.lite
            else translate("clip_library", "Search or game:VAL agent:Jett kill:>=4")
        )
        window.search.textChanged.connect(window.refresh_library_from_controls)
        toolbar_layout.addWidget(window.search)
        window.filters, filter_layout = page()
        filter_layout.setContentsMargins(0, 0, 0, 0)
        filter_layout.setSpacing(4)
        role(window.filters, "transparent")
        window.shared_filter_buttons = window.make_library_filter_buttons()
        window.browse_filter_buttons = window.make_library_filter_buttons()
        window.clip_filter, window.game_filter = window.shared_filter_buttons[:2]
        window.project_filter = None if window.lite else window.shared_filter_buttons[2]
        for controls in (window.shared_filter_buttons, window.browse_filter_buttons):
            for control in controls:
                control.labelChanged.connect(self.update_minimum_width)
                control.selectionChanged.connect(window.refresh_library_from_controls)
        if not window.lite:
            window.captured_filter = ChoiceFilterButton(
                translate("clip_library", "Captured"),
                {
                    period: translate("clip_library", "All time") if period == "All time"
                    else translate("overview", period)
                    for period in PERIOD_DAYS
                },
                "All time",
            )
            window.captured_filter.hide()
            window.captured_filter.labelChanged.connect(self.update_minimum_width)
            window.captured_filter.selectionChanged.connect(window.session_page.change_capture_period)
        window.unavailable_toggle = tool(
            "eye-off",
            translate("clip_library", "Unavailable clips hidden · Show unavailable clips"),
            window.toggle_unavailable,
        )
        window.unavailable_toggle.setCheckable(True)
        window.update_unavailable_control()
        window.time_sort = tool(
            "arrow-down-up",
            translate("clip_library", "Oldest first · Switch to newest first"),
            window.toggle_time_sort,
        )
        actions = (window.unavailable_toggle, window.time_sort)
        if window.lite:
            filter_row = FlowLayout()
            for button in window.shared_filter_buttons + window.browse_filter_buttons + actions:
                filter_row.addWidget(button)
        else:
            filter_row = LibraryFilterLayout(
                window.shared_filter_buttons, window.browse_filter_buttons, window.captured_filter, actions,
            )
        self.filter_row = filter_row
        filter_row.setSpacing(4)
        filter_layout.addLayout(filter_row)
        toolbar_layout.addWidget(window.filters)
        window.browse_filters, browse_filters_layout = page()
        browse_filters_layout.setContentsMargins(0, 0, 0, 0)
        browse_filters_layout.setSpacing(8)
        role(window.browse_filters, "transparent")
        window.browse_search = QLineEdit()
        window.browse_search.setProperty("librarySearch", True)
        if window.lite:
            add_search_icon(window.browse_search)
        window.browse_search.setPlaceholderText(translate("clip_library", "Search clips"))
        window.browse_search.textChanged.connect(window.refresh_library_from_controls)
        browse_filters_layout.addWidget(window.browse_search)
        toolbar_layout.insertWidget(1, window.browse_filters)
        window.library_error = QLabel()
        role(window.library_error, "error")
        window.library_error.setWordWrap(True)
        window.library_error.hide()
        left_layout.addWidget(window.library_error)
        window.library = ClipList()
        window.library.library_hover_row = -1
        window.library.setObjectName("clipLibrary")
        window.library.setMouseTracking(True)
        window.library.setUniformItemSizes(True)
        window.library.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        window.library.setItemDelegate(ClipDelegate(window.library))
        window.library.viewport().installEventFilter(window)
        window.library.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        window.library.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        window.library_top_fade = ClipScrollFade("top", window.library.viewport())
        window.library_top_fade.setObjectName("clipScrollTopFade")
        window.library_bottom_fade = ClipScrollFade("bottom", window.library.viewport())
        window.library_bottom_fade.setObjectName("clipScrollBottomFade")
        window.library_top_fade.hide()
        window.library_bottom_fade.hide()
        scrollbar = window.library.verticalScrollBar()
        scrollbar.rangeChanged.connect(window.update_library_scroll_fades)
        scrollbar.valueChanged.connect(window.update_library_scroll_fades)
        scrollbar.valueChanged.connect(window.schedule_thumbnails)
        scrollbar.rangeChanged.connect(window.schedule_thumbnails)
        window.library.currentItemChanged.connect(window.select_clip)
        window.library.itemSelectionChanged.connect(window.library.viewport().update)
        window.library.itemSelectionChanged.connect(window.update_session_scope_outline)
        window.library.itemEntered.connect(window.update_library_hover_row)
        window.library.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        window.library.customContextMenuRequested.connect(window.show_clip_context_menu)
        window.clip_context_menu = QMenu(window.library)
        if not window.lite:
            window.edit_clip_action = window.clip_context_menu.addAction(
                translate("clip_library", "Edit clip…")
            )
            window.edit_clip_action.triggered.connect(window.edit_context_clip)
        window.open_file_location_action = window.clip_context_menu.addAction(
            translate("clip_library", "Open file location")
        )
        window.open_file_location_action.triggered.connect(window.open_context_file_location)
        window.context_clip_id = None
        left_layout.addWidget(window.library, 1)
        if window.lite:
            window.browse_deletion_footer = QWidget()
            footer = QHBoxLayout(window.browse_deletion_footer)
            footer.setContentsMargins(8, 0, 0, 0)
            window.browse_deletion_count = QLabel()
            role(window.browse_deletion_count, "muted")
            footer.addWidget(window.browse_deletion_count, 1)
            delete_marked = QPushButton(translate("clip_library", "Delete marked…"))
            role(delete_marked, "danger")
            delete_marked.clicked.connect(window.delete_rejected)
            footer.addWidget(delete_marked)
            left_layout.addWidget(window.browse_deletion_footer)
            window.browse_deletion_footer.hide()
        window.editing_page.build_footer(left_layout)
