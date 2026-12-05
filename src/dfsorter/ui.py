import html
import logging
import os
import sqlite3
import stat
import subprocess
import sys
import threading
import time
from collections import Counter, defaultdict
from copy import deepcopy
from dataclasses import dataclass
from dataclasses import field as dataclass_field
from functools import wraps
from pathlib import Path

os.environ.setdefault("QT_MEDIA_BACKEND", "ffmpeg")

import yaml
from PySide6.QtCore import (
    QCoreApplication,
    QEvent,
    QLockFile,
    QObject,
    QPoint,
    QRect,
    QSize,
    Qt,
    QThread,
    QTimer,
    QUrl,
    Signal,
)
from PySide6.QtGui import (
    QAction,
    QColor,
    QDesktopServices,
    QIcon,
    QPainter,
    QPixmap,
    QRegion,
    QTextDocument,
)
from PySide6.QtMultimedia import QMediaPlayer
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QProgressDialog,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QStyleOptionMenuItem,
    QTextEdit,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .activities import Activities
from .app_paths import ROOT, prepare_game_configs, prepare_tip_configs
from .browse import BrowsePage
from .catalogue import Catalogue
from .clip_actions import ClipActions
from .clip_library import ClipLibrary
from .color import ColorPolicy
from .command_input import CommandInput
from .config import Registry, has_review_metadata, source_fallback, title
from .config_editor import ConfigEditor
from .config_store import GameFile
from .deletion import delete_reviewed, preview
from .deletion_dialog import DeletionDialog
from .editing import EditingPage
from .folder_assignment import assignment_summary, validate_assignment
from .folder_controller import FolderController
from .history import EditHistory
from .output import run_export_manifest, safe_stem, share_clip
from .page_transitions import PageTransitions
from .overview import (
    PERIOD_DAYS,
    capture_datetime,
    compact_capture_time,
    library_overview,
    relative_capture_time,
)
from .parsing import (
    parse_command_details,
    preview_command_details,
    query_clips,
)
from .playback import Player, playback_start_settings, playback_volume
from .playback_keys import PlaybackKeys
from .project_export_dialog import ProjectExportDialog
from .project_workspace import ProjectWorkspace
from .ranges import RangeController
from .release_update import installed_release
from .scanning import ScanCoordinator
from .session_page import SessionPage
from .settings_dialog import SettingsDialog
from .share_controller import ShareController
from .theme import (
    COLORS,
    SIZES,
    apply_theme,
    font,
    game_color,
    resolved_scheme,
    role,
    symbol_text,
    title_styles,
)
from .thumbnails import ThumbnailCache
from .tips import TipLibrary, TipWidget
from .unavailable_dialog import UnavailableClipsDialog
from .update_ui import UpdateController
from .widgets import (
    CLIP_ROLE,
    FOLDER_ROLE,
    CaptureFolderDelegate,
    ClipDelegate,
    ClipList,
    ClipScrollFade,
    Rating,
    SessionGameBar,
    SessionProgressBar,
    VerdictBar,
    heading,
    icon,
    refresh_icons,
    set_icon,
    storage_gb,
    success_check_icon,
    tag_prefix,
    tool,
)


def editing_action(function):
    """Record one user action, including nested edits and navigation after a verdict."""
    @wraps(function)
    def record(self, *args, **kwargs):
        enabled = self.current_panel == "Editing" and self.current_id is not None
        outer = enabled and self._editing_action_depth == 0
        if outer and function.__name__ != "advance_review":
            self.completed_session_armed = False
        if outer:
            clip_id, atomic = self.current_id, self.atomic_edit
            history = self.editing_history()
            before = self.editing_state(clip_id, atomic)
            command = self.command.text() if function.__name__ == "submit" else None
        self._editing_action_depth += 1
        try:
            return function(self, *args, **kwargs)
        finally:
            self._editing_action_depth -= 1
            if outer:
                after = self.editing_state(clip_id, atomic)
                previous = history.pending()
                if previous and previous.after != before:
                    history.undo_stack.clear()
                    history.redo_stack.clear()
                history.record(before, after, command=command)
                self.update_history_controls()
    return record


@dataclass
class AtomicEditState:
    clip_id: str
    origin: str
    baseline: tuple
    draft: tuple
    scroll_position: tuple[int, int]
    history: list[str | tuple[str, list[tuple[str, object]]]] = dataclass_field(
        default_factory=list
    )
    edits: EditHistory = dataclass_field(default_factory=EditHistory)


class Worker(QThread):
    succeeded = Signal(object)
    failed = Signal(str)
    progress = Signal(str)

    def __init__(self, function):
        super().__init__()
        self.function = function
        self.cancelled = threading.Event()

    def run(self):
        try:
            self.succeeded.emit(self.function(self.cancelled.is_set, self.progress.emit))
        except Exception as error:
            logging.exception("Background operation failed")
            self.failed.emit(str(error))


class FieldReminder(QLabel):
    def sizeHint(self):
        result = super().sizeHint()
        if self.text():
            document = QTextDocument()
            document.setDefaultFont(self.font())
            document.setHtml(self.text())
            document.setTextWidth(-1)
            result.setWidth(round(document.idealWidth() + 1))
        return result


def folder_storage(paths, cancelled):
    sizes = {}
    for path in paths:
        total = 0
        failed = False

        def walk_error(error):
            nonlocal failed
            failed = True

        try:
            if not Path(path).is_dir():
                sizes[path] = None
                continue
            for directory, subdirectories, filenames in os.walk(
                path, followlinks=False, onerror=walk_error
            ):
                if cancelled():
                    return sizes
                subdirectories[:] = [
                    name for name in subdirectories
                    if not (Path(directory) / name).is_symlink()
                ]
                for filename in filenames:
                    if cancelled():
                        return sizes
                    try:
                        info = (Path(directory) / filename).stat(follow_symlinks=False)
                        if stat.S_ISREG(info.st_mode):
                            total += info.st_size
                    except OSError:
                        failed = True
                        continue
            sizes[path] = None if failed else total
        except OSError:
            sizes[path] = None
    return sizes


class CheckMenu(QMenu):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setProperty("checkMenu", True)

    def mouseReleaseEvent(self, event):
        action = self.activeAction()
        if action is not None and action.isCheckable() and action.isEnabled():
            action.trigger()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        gap = SIZES["menu_gap"]
        check_size = SIZES["menu_check"]
        check_column = SIZES["menu_check_column"]
        for action in self.actions():
            if not action.isCheckable() or not action.isVisible():
                continue
            rect = self.actionGeometry(action)
            option = QStyleOptionMenuItem()
            self.initStyleOption(option, action)
            # Keep native action geometry and interaction, but draw an explicit
            # check column instead of combining Qt's gutter with stylesheet padding.
            selected = action == self.activeAction() and action.isEnabled()
            painter.fillRect(rect, QColor(COLORS["accent_selection" if selected else "surface_panel"]))
            text_color = COLORS["text_primary" if action.isEnabled() else "text_disabled"]
            if action.isChecked():
                icon("check", text_color, size=check_size).paint(
                    painter, QRect(rect.left() + (check_column - check_size) // 2,
                                   rect.center().y() - check_size // 2 + SIZES["menu_icon_y_offset"],
                                   check_size, check_size)
                )
            label_rect = rect.adjusted(check_column + gap, 0, -self.trailing_inset(), 0)
            painter.setFont(option.font)
            painter.setPen(QColor(text_color))
            label = option.fontMetrics.elidedText(action.text(), Qt.TextElideMode.ElideRight,
                                                 max(0, label_rect.width()))
            painter.drawText(label_rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                             label)
            self.paint_action_decoration(painter, action, rect)

    def trailing_inset(self):
        return SIZES["menu_gap"]

    def paint_action_decoration(self, painter, action, rect):
        pass


class ProjectMembershipMenu(CheckMenu):
    collectionRequested = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.collection_changes_enabled = True
        self.setObjectName("projectMembershipMenu")
        self.setToolTipsVisible(True)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.RightButton:
            action = self.actionAt(event.position().toPoint())
            if self.collection_changes_enabled and action and action.isEnabled() and action.data():
                self.collectionRequested.emit(action.data())
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Menu:
            action = self.activeAction()
            if self.collection_changes_enabled and action and action.isEnabled() and action.data():
                self.collectionRequested.emit(action.data())
            event.accept()
            return
        super().keyPressEvent(event)

    def trailing_inset(self):
        return SIZES["icon_md"] + 2 * SIZES["menu_gap"]

    def paint_action_decoration(self, painter, action, rect):
        size = SIZES["icon_md"]
        gap = SIZES["menu_gap"]
        divider = rect.left() + SIZES["menu_check_column"]
        painter.setPen(QColor(COLORS["border_subtle"]))
        painter.drawLine(divider, rect.top(), divider, rect.bottom())
        if action.property("autoCollection"):
            color = COLORS["accent_default" if self.collection_changes_enabled else "text_disabled"]
            icon("refresh-cw", color, size=size).paint(
                painter, QRect(rect.right() + 1 - size - gap,
                               rect.center().y() - size // 2 + SIZES["menu_cycle_y_offset"],
                               size, size)
            )


class FilterMenuButton(QPushButton):
    selectionChanged = Signal()

    def __init__(self, label, all_label, options=(), selected=None, empty_text=None):
        super().__init__(label)
        self.label = label
        self.all_label = all_label
        self.empty_text = empty_text
        self._all_selected = selected is None or not selected
        self._selected = set(selected or ())
        self._options = []
        self._option_actions = {}
        self._menu = CheckMenu(self)
        self.setMenu(self._menu)
        self.setAccessibleName(f"{label} filter")
        self._all_action = self._menu.addAction(all_label)
        self._all_action.setCheckable(True)
        self._all_action.triggered.connect(self._toggle_all)
        self._separator = QAction(self._menu)
        self._separator.setSeparator(True)
        self._empty_action = QAction(empty_text or "", self._menu)
        self._empty_action.setEnabled(False)
        self.set_options(options)

    def set_options(self, options):
        options = list(options)
        changed = options != self._options
        self._options = options
        values = {value for _label, value in options}
        self._selected.intersection_update(values)
        if not self._selected:
            self._all_selected = True
        if changed or len(self._menu.actions()) == 1:
            for value in self._option_actions.keys() - values:
                action = self._option_actions.pop(value)
                self._menu.removeAction(action)
                action.deleteLater()
            desired = [self._all_action]
            if options or self.empty_text:
                desired.append(self._separator)
            for label, value in options:
                action = self._option_actions.get(value)
                if action is None:
                    action = QAction(self._menu)
                    action.setCheckable(True)
                    action.triggered.connect(
                        lambda checked=False, value=value: self._toggle_value(value, checked)
                    )
                    self._option_actions[value] = action
                action.setText(label)
                desired.append(action)
            if not options and self.empty_text:
                desired.append(self._empty_action)
            for action in self._menu.actions():
                if action not in desired:
                    self._menu.removeAction(action)
            for index, action in enumerate(desired):
                current = self._menu.actions()
                if index >= len(current) or current[index] is not action:
                    before = current[index] if index < len(current) else None
                    self._menu.insertAction(before, action)
        self._update_selection()

    def selected_values(self):
        if self._all_selected:
            return {value for _label, value in self._options}
        return set(self._selected)

    def set_selected_values(self, selected):
        values = {value for _label, value in self._options}
        self._selected = set(selected).intersection(values)
        self._all_selected = not self._selected
        self._update_selection()
        self.selectionChanged.emit()

    def all_selected(self):
        return self._all_selected

    def _update_selection(self):
        selected = self.selected_values()
        if self.label == "Clips":
            choices = (
                "all" if self._all_selected
                else ", ".join(label.lower() for label, value in self._options if value in selected)
            )
            self.setText(f"Clips: {choices}")
        else:
            self.setText(f"{self.label} ({len(selected)})")
        self.setMinimumWidth(self.sizeHint().width())
        self._all_action.setChecked(self._all_selected)
        for value, action in self._option_actions.items():
            action.setChecked(not self._all_selected and value in self._selected)

    def _toggle_all(self, checked):
        changed = not self._all_selected
        self._all_selected = True
        self._selected.clear()
        self._update_selection()
        if changed:
            self.selectionChanged.emit()

    def _toggle_value(self, value, checked):
        if checked:
            self._selected.add(value)
        else:
            self._selected.discard(value)
        self._all_selected = not self._selected
        self._update_selection()
        self.selectionChanged.emit()


def button(text, callback):
    result = QPushButton(text)
    result.clicked.connect(callback)
    result.setMaximumWidth(260)
    if text in {"Create Session", "Export project"}:
        role(result, "primary")
    elif text in {"Purge folder catalogue entries", "Delete project"}:
        role(result, "danger")
    return result


def page():
    widget = QWidget()
    layout = QVBoxLayout(widget)
    layout.setContentsMargins(*([SIZES["panel_padding"]] * 4))
    layout.setSpacing(8)
    return widget, layout


class CurrentPageStack(QStackedWidget):
    def minimumSizeHint(self):
        page = self.currentWidget()
        return page.minimumSizeHint() if page else super().minimumSizeHint()


class BlockedCloseBell:
    def __init__(self, window):
        self.window = window
        if sys.platform != "win32":
            return
        import ctypes

        self.handle = int(window.winId())
        self.subclass_id = id(self)
        self.comctl32 = ctypes.windll.comctl32
        self.comctl32.SetWindowSubclass.argtypes = (
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_size_t
        )
        self.comctl32.SetWindowSubclass.restype = ctypes.c_int
        self.comctl32.DefSubclassProc.argtypes = (
            ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t
        )
        self.comctl32.DefSubclassProc.restype = ctypes.c_ssize_t
        self.comctl32.RemoveWindowSubclass.argtypes = (
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t
        )
        self.user32 = ctypes.windll.user32
        self.user32.IsWindowEnabled.argtypes = (ctypes.c_void_p,)
        self.user32.IsWindowEnabled.restype = ctypes.c_int
        self.callback = ctypes.WINFUNCTYPE(
            ctypes.c_ssize_t, ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t,
            ctypes.c_ssize_t, ctypes.c_size_t, ctypes.c_size_t,
        )(self.window_proc)
        if not self.comctl32.SetWindowSubclass(self.handle, self.callback, self.subclass_id, 0):
            raise ctypes.WinError()

    def window_proc(self, handle, message, wparam, lparam, subclass_id, reference):
        close_requested = message == 0x0010 or (
            message == 0x0112 and wparam & 0xFFF0 == 0xF060
        )
        if close_requested and getattr(self.window, "settings_dialog", None) is None:
            modal = QApplication.activeModalWidget()
            if not self.user32.IsWindowEnabled(handle) or (
                modal is not None
                and (modal is self.window or self.window.isAncestorOf(modal))
            ):
                self.window.defer_close_until_unblocked()
                self.user32.MessageBeep(0xFFFFFFFF)
                if modal is not None:
                    modal.raise_()
                    modal.activateWindow()
                return 0
        return self.comctl32.DefSubclassProc(handle, message, wparam, lparam)

    def remove(self):
        if sys.platform == "win32":
            self.comctl32.RemoveWindowSubclass(self.handle, self.callback, self.subclass_id)


class Window(QMainWindow):
    def __init__(self, root=ROOT):
        super().__init__()
        self.editing_page = EditingPage(self)
        self.clip_actions = ClipActions(self)
        self.clip_library = ClipLibrary(self)
        self.session_page = SessionPage(self)
        self.named_value_registration = None
        self.suppressed_named_values = set()
        self.named_value_additions = Counter()
        self.named_value_error = ""
        self.close_requested = False
        self.deferred_close_requested = False
        self.root = Path(root)
        self.registry = Registry(self.root / "configs/games")
        self.tips = TipLibrary(self.root / "configs/tips")
        self.registry.errors.extend(self.tips.errors)
        self.catalogue = Catalogue(self.root / "data/dfsorter.db")
        self.settings_path = self.root / "data/settings.yaml"
        self.settings = {}
        if self.settings_path.exists():
            try:
                self.settings = yaml.safe_load(self.settings_path.read_text(encoding="utf-8")) or {}
                if not isinstance(self.settings, dict):
                    raise ValueError("Settings must be a mapping")
            except (OSError, ValueError, yaml.YAMLError) as error:
                self.registry.errors.append(f"Settings: {error}")
                self.settings = {}
        if "playback_volume" in self.settings:
            stored_volume = self.settings["playback_volume"]
            normalized_volume = playback_volume(self.settings)
            if type(stored_volume) is not int or stored_volume != normalized_volume:
                self.settings["playback_volume"] = normalized_volume
                self.save_settings()
        if self.settings.get("theme") not in {"system", "light", "dark"}:
            self.settings["theme"] = "light"
        apply_theme(QApplication.instance(), self.settings["theme"])
        self.opening_clip_ids = {clip["clip_id"] for clip in self.catalogue.clips()}
        self.deleted_clip_counts = Counter()
        self.current_id = None
        self.current_panel = "Home"
        self.library_newest = False
        self.browse_newest = True
        self.browse_id = None
        self.browse_selected_id = None
        self.library_page_states = {}
        self.library_page_switch = False
        self.atomic_edit = None
        self.history = defaultdict(list)
        self.editing_histories = defaultdict(EditHistory)
        self._editing_action_depth = 0
        self.restored_command = None
        self.drafts = {}
        self.space_down = False
        self.submit_resume = False
        self.consume_resume_space = False
        self.reject_enter_armed = False
        self.completed_session_armed = False
        self.space_timer = QTimer(self)
        self.space_timer.setSingleShot(True)
        self.space_timer.setInterval(200)
        self.space_timer.timeout.connect(lambda: self.active_player().fast(True))
        self.media_info = self.catalogue.media_cache()
        self.source_stats = {}
        self.reference_stamp = None
        self._panel_initialized = False
        self._navigating = False
        self.pending_page = None
        self.pending_page_generation = 0
        self.library_items_cache = {}
        self.active_library_signature = None
        self.folder_controller = FolderController(self)
        self.folder_sizes = {}
        self.folder_size_paths = ()
        self.folder_size_updated_at = 0.0
        self.folder_size_worker = None
        self.folder_size_pending = False
        self.clip_folder_names = self.catalogue.clip_folder_names()
        self.thumbnails = ThumbnailCache(self.root, self, settings=self.settings)
        self.thumbnails.ready.connect(self.thumbnail_ready)
        self.thumbnail_timer = QTimer(self)
        self.thumbnail_timer.setSingleShot(True)
        self.thumbnail_timer.timeout.connect(self.request_visible_thumbnails)
        self.range_controller = RangeController(self)
        self.pending_in = None
        self.pending_out = None
        self.range_block_message = ""
        self.worker = None
        self.share_controller = ShareController(self)
        self.refreshing = False
        self.positioned_clip_pages = set()
        self.prepared_clips = {}
        self.setWindowTitle("DFSorter")
        self.setWindowIcon(QIcon(str(ROOT / "resources/mascot/dfsorter.ico")))
        self.resize(1400, 918)
        self.status_bar = self.statusBar()
        central, outer = page()
        self.central = central
        self.setCentralWidget(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.navigation_strip = QWidget()
        self.navigation_strip.setObjectName("navigationStrip")
        navigation = QHBoxLayout(self.navigation_strip)
        navigation.setContentsMargins(SIZES["panel_padding"], 0, 4, 0)
        navigation.setSpacing(0)
        self.nav = {}
        for name in ["Home", "Browse", "Session", "Editing", "Export", "Config"]:
            self.nav[name] = button(name, lambda checked=False, name=name: self.navigate_panel(name))
            self.nav[name].setObjectName("navigation")
            self.nav[name].setCheckable(True)
            self.nav[name].setFocusPolicy(Qt.FocusPolicy.NoFocus)
            navigation.addWidget(self.nav[name])
        navigation.addStretch()
        self.undo_button = tool("undo-2", "Undo · Ctrl+Z", lambda: self.undo(False))
        self.redo_button = tool("redo-2", "Redo · Ctrl+Shift+Z", lambda: self.undo(True))
        set_icon(self.undo_button, "undo-2", y_offset=-2)
        set_icon(self.redo_button, "redo-2", y_offset=-2)
        self.undo_button.setProperty("navUtilityStyle", "ghost")
        self.redo_button.setProperty("navUtilityStyle", "ghost")
        self.update_history_controls()
        navigation.addWidget(self.undo_button, 0, Qt.AlignmentFlag.AlignVCenter)
        navigation.addSpacing(4)
        navigation.addWidget(self.redo_button, 0, Qt.AlignmentFlag.AlignVCenter)
        navigation.addSpacing(16)
        self.activities_button = tool("list-todo", "Output Jobs", lambda: None)
        self.activities_button.setFixedSize(26, 26)
        self.activities_button.setObjectName("activitiesButton")
        self.activities_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        self.activities_button.setProperty("navUtilityStyle", "ghost")
        self.activities_button.setProperty("navUtility", True)
        self.activities = Activities(self, self.activities_button)
        self.activities.idle.connect(
            lambda: QTimer.singleShot(0, self.close) if self.close_requested else None
        )
        navigation.addWidget(self.activities_button, 0, Qt.AlignmentFlag.AlignVCenter)
        navigation.addSpacing(12)
        self.theme_button = tool("moon", "Switch to dark mode", self.toggle_theme)
        self.theme_button.setProperty("navUtility", True)
        self.theme_button.setProperty("navUtilityStyle", "ghost")
        navigation.addWidget(self.theme_button, 0, Qt.AlignmentFlag.AlignVCenter)
        navigation.addSpacing(4)
        self.settings_button = tool("settings", "Settings and actions", lambda: None)
        set_icon(self.settings_button, "settings", y_offset=-2)
        self.settings_button.setProperty("navUtilityStyle", "ghost")
        for control in (
            self.undo_button,
            self.redo_button,
            self.theme_button,
            self.settings_button,
        ):
            control.setProperty("navUtility", True)
        navigation.addWidget(self.settings_button, 0, Qt.AlignmentFlag.AlignVCenter)
        navigation.addSpacing(8)
        outer.addWidget(self.navigation_strip)
        self.splitter = QSplitter()
        self.splitter.setObjectName("workspaceSplitter")
        self.splitter.setHandleWidth(5)
        workspace, workspace_layout = page()
        workspace_layout.setContentsMargins(
            13, SIZES["panel_padding"], SIZES["panel_padding"], SIZES["panel_padding"]
        )
        workspace_layout.setSpacing(0)
        workspace_layout.addWidget(self.splitter)
        outer.addWidget(workspace, 1)
        self.clip_library.build()
        self.center_column = QWidget()
        center_layout = QVBoxLayout(self.center_column)
        center_layout.setContentsMargins(0, 0, 0, 0)
        center_layout.setSpacing(0)
        self.center = CurrentPageStack()
        center_layout.addWidget(self.center, 1)
        self.splitter.addWidget(self.center_column)
        self.pages = {}
        self.build_pages()
        self.playback_keys = PlaybackKeys(self)
        self.page_lifecycle = {
            "Browse": self.browse, "Editing": self.editing_page,
            "Export": self.workspace, "Config": self.config_editor,
        }
        self.share_controller.build_spinner()
        self.activities.changed.connect(self.update_share_controls)
        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setSizes([420, 980])
        self.editing_page.build_command_area(center_layout)
        self.page_transitions = PageTransitions(self)
        self.transition_generation = 0
        self.prepared_reveal_generation = 0
        self.prepared_reveal_attempt = 0
        self.transition_pending = False
        self.transition_scope = "page"
        self.transition_cover = QWidget(central)
        self.transition_cover.setObjectName("pageLoading")
        cover_layout = QVBoxLayout(self.transition_cover)
        cover_layout.addStretch()
        self.transition_image = QLabel(self.transition_cover)
        self.transition_image.setScaledContents(True)
        self.transition_image.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.transition_image.hide()
        self.loading_label = QLabel("Loading…")
        self.loading_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        role(self.loading_label, "secondary")
        cover_layout.addWidget(self.loading_label)
        cover_layout.addStretch()
        self.transition_cover.hide()
        self.loading_indicator_timer = QTimer(self)
        self.loading_indicator_timer.setSingleShot(True)
        self.loading_indicator_timer.setInterval(1000)
        self.loading_indicator_timer.timeout.connect(self.loading_label.show)
        self.pending_navigation_timer = QTimer(self)
        self.pending_navigation_timer.setSingleShot(True)
        self.pending_navigation_timer.setInterval(1000)
        self.pending_navigation_timer.timeout.connect(self.show_pending_navigation_status)
        self.command_cover = QWidget(self.command_area)
        self.command_cover.setObjectName("commandCover")
        self.command_cover.hide()
        for player in (self.player, self.export_player, self.browse.player):
            player.loading_started.connect(lambda player=player: self.player_loading(player))
            player.preview_render_ready.connect(
                lambda player=player: self.player_render_ready(player)
            )
            player.loading_finished.connect(lambda player=player: self.player_ready(player))
        self.build_settings_menu()
        self.update_theme_button()
        QApplication.instance().styleHints().colorSchemeChanged.connect(self.system_theme_changed)
        self.scan_timer = QTimer(self)
        self.scan_timer.setInterval(30_000)
        self.scan_timer.timeout.connect(self.request_auto_scan)
        self.scan_on_reactivation = False
        self.scan_retry_timer = QTimer(self)
        self.scan_retry_timer.setSingleShot(True)
        self.scan_retry_timer.setInterval(1000)
        self.scan_retry_timer.timeout.connect(self.auto_scan)
        self.scan_timer.start()
        self.browse_time_timer = QTimer(self)
        self.browse_time_timer.setInterval(60_000)
        self.browse_time_timer.timeout.connect(self.refresh_browse_times)
        self.library_time_timer = QTimer(self)
        self.library_time_timer.setInterval(60_000)
        self.library_time_timer.timeout.connect(self.refresh_library_times)
        QApplication.instance().installEventFilter(self)
        self.blocked_close_bell = BlockedCloseBell(self)
        QApplication.instance().focusChanged.connect(self.command_focus_changed)
        self.player.media.playbackStateChanged.connect(self.command_playback_changed)
        self.player.loading_finished.connect(self.update_command_state)
        self.preload_timer = QTimer(self)
        self.preload_timer.setSingleShot(True)
        self.preload_timer.setInterval(150)
        self.preload_timer.timeout.connect(self.prepare_inactive_clips)
        self.refresh_references()
        self.panel("Home")
        self.reset_layout()
        self.schedule_preload()
        self.restore_export_jobs()
        if self.registry.errors:
            self.statusBar().showMessage("Configuration errors — see Config panel")
        QTimer.singleShot(0, self.rescan)
        if installed_release():
            QTimer.singleShot(0, lambda: self.check_for_updates(quiet=True))

    def build_pages(self):
        for name in ["Home", "Browse", "Session", "Editing", "Export", "Config"]:
            widget, layout = page()
            self.pages[name] = (widget, layout)
            self.center.addWidget(widget)
        self.browse = BrowsePage(self)
        self.pages["Browse"][1].addWidget(self.browse)
        self.folder_controller.build_home()
        self.session_page.build()
        self.editing_page.build()
        self.workspace = ProjectWorkspace(self, self.pages["Export"][1])
        self.export_project = self.workspace.selector
        self.export_player = self.workspace.player
        self.export_button = self.workspace.export_button
        self.config_editor = ConfigEditor(self)
        self.pages["Config"][1].setContentsMargins(
            SIZES["panel_padding"], 4, SIZES["panel_padding"], SIZES["panel_padding"]
        )
        self.pages["Config"][1].addWidget(self.config_editor)
        self.left.layout().insertWidget(2, self.config_editor.sidebar_header)
        self.config_editor.sidebar_header.hide()
        self.left_layout.addWidget(self.config_editor.sidebar, 1)
        self.config_editor.sidebar.hide()

    def make_library_filter_buttons(self):
        return self.clip_library.make_library_filter_buttons()

    def library_filter_buttons(self, panel):
        return self.clip_library.library_filter_buttons(panel)

    def build_settings_menu(self):
        self.settings_menu = QMenu(self)
        self.browse_write_actions = []
        actions = [
            ("Settings…", self.open_settings, None),
            ("Check for updates…", self.check_for_updates, None),
            ("Capture folders…", lambda: self.panel("Home"), None),
            None,
            ("Reset clip metadata…", self.reset_metadata, None),
            ("Edit tag…", self.edit_tag, None),
            None,
            ("Delete rejected originals…", self.delete_rejected, None),
            ("Manage unavailable clips…", self.manage_unavailable_clips, None),
            ("Reset window and panes", self.reset_layout, None),
            None,
            ("Exit", self.close, "Ctrl+Q"),
        ]
        for entry in actions:
            if entry is None:
                self.settings_menu.addSeparator()
                continue
            name, callback, shortcut = entry
            action = QAction(name, self)
            action.triggered.connect(callback)
            if name in {
                "Reset clip metadata…",
                "Edit tag…",
                "Delete rejected originals…",
            }:
                self.browse_write_actions.append(action)
            if shortcut:
                action.setShortcut(shortcut)
            self.addAction(action)
            self.settings_menu.addAction(action)
        for name, callback, shortcut in [
            ("Undo", lambda: self.undo(False), "Ctrl+Z"),
            ("Redo", lambda: self.undo(True), "Ctrl+Shift+Z"),
        ]:
            action = QAction(name, self)
            action.triggered.connect(callback)
            action.setShortcut(shortcut)
            self.addAction(action)
        self.settings_button.setMenu(self.settings_menu)
        self.settings_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.settings_button.setObjectName("settingsMenuButton")
        self.settings_button.ensurePolished()
        self.settings_button.setFixedSize(SIZES["toolbar"], SIZES["toolbar"])

    def error(self, message):
        logging.error("%s", message)
        self.statusBar().showMessage(str(message), 12000)
        self.command_error.setText(str(message))
        self.command_error.setVisible(bool(str(message)))

    def open_settings(self):
        if getattr(self, "settings_dialog", None) is not None:
            self.settings_dialog.raise_()
            self.settings_dialog.activateWindow()
            return
        dialog = SettingsDialog(self)
        self.settings_dialog = dialog
        dialog.finished.connect(lambda: self.close_settings_dialog(dialog))
        dialog.show()

    def close_settings_dialog(self, dialog):
        if self.settings_dialog is dialog:
            self.settings_dialog = None
        dialog.deleteLater()

    def check_for_updates(self, *, quiet=False):
        if not hasattr(self, "update_controller"):
            self.update_controller = UpdateController(self)
        self.update_controller.check(quiet=quiet)

    def update_theme_button(self):
        scheme = resolved_scheme(QApplication.instance(), self.settings.get("theme", "light"))
        target = "dark" if scheme == "light" else "light"
        icon_name = "moon" if target == "dark" else "sun"
        label = f"Switch to {target} mode"
        set_icon(self.theme_button, icon_name, y_offset=-2)
        self.theme_button.setToolTip(label)
        self.theme_button.setAccessibleName(label)

    def toggle_theme(self):
        scheme = resolved_scheme(QApplication.instance(), self.settings.get("theme", "light"))
        self.set_theme("dark" if scheme == "light" else "light")

    def set_theme(self, mode, *, persist=True):
        if mode not in {"system", "light", "dark"}:
            raise ValueError(f"Unknown theme: {mode}")
        self.settings["theme"] = mode
        if persist:
            self.save_settings()
        apply_theme(QApplication.instance(), mode)
        refresh_icons(self)
        if self.share_spinner.isActive():
            self.advance_share_spinner()
        self.update_share_controls()
        for glyph in self.findChildren(QLabel):
            name = glyph.property("headingIcon")
            if name:
                size = glyph.property("headingIconSize") or 20
                color_role = glyph.property("headingIconColorRole")
                glyph.setPixmap(
                    icon(
                        name,
                        COLORS[color_role] if color_role else None,
                        size=size,
                    ).pixmap(size, size)
                )
        self.range_warning_icon.setPixmap(
            icon("triangle-alert", COLORS["status_danger"], size=12).pixmap(12, 12)
        )
        self.editing_tip.refresh_theme()
        self.atomic_edit_notice.refresh_theme()
        self.update_theme_button()
        self.refresh_references()
        self.refresh_title_presentation()
        if self.config_editor.source is not None:
            self.config_editor.refresh_presentation_previews()
        self.refresh_shortcut_hint()
        self.update_command_state()
        self.command.update()
        clip = self.effective_clip() if self.current_id else None
        if clip:
            self.render_field_reminder(clip, self.registry.game(clip["game"]))
            self.render_command_history()
        for player in (self.player, self.export_player, self.browse.player):
            player.seek.update()
            player.fast_indicator.update()
        self.rating.update()
        for bar in self.findChildren(VerdictBar):
            bar.update()
        self.update()

    def system_theme_changed(self, _scheme):
        if self.settings.get("theme") == "system":
            self.set_theme("system", persist=False)

    def delete_rejected(self):
        return self.clip_actions.delete_rejected()

    def manage_unavailable_clips(self):
        return self.clip_actions.manage_unavailable_clips()

    def review_deletion(self, candidates):
        return self.clip_actions.review_deletion(candidates)

    def confirm(self, message):
        return (
            QMessageBox.question(self, "Confirm catalogue operation", message)
            == QMessageBox.StandardButton.Yes
        )

    def selected_id(self, listing):
        item = listing.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def source_stat(self, path):
        if path not in self.source_stats:
            try:
                self.source_stats[path] = Path(path).stat()
            except OSError:
                self.source_stats[path] = None
        return self.source_stats[path]

    def source_available(self, path):
        stamp = self.source_stat(path)
        return stamp is not None and stat.S_ISREG(stamp.st_mode)

    def capture_datetime(self, clip):
        return capture_datetime(clip, self.media_info, self.source_stat)

    def catalogue_stamp(self):
        try:
            return self.catalogue.path.stat().st_mtime_ns
        except OSError:
            return None

    def player_loading(self, player):
        return self.page_transitions.player_loading(player)

    def player_render_ready(self, player):
        return self.page_transitions.player_render_ready(player)

    def player_ready(self, player):
        return self.page_transitions.player_ready(player)

    def capture_inactive_frame(self, player, generation):
        return self.page_transitions.capture_inactive_frame(player, generation)

    def position_transition_covers(self):
        return self.page_transitions.position_transition_covers()

    def begin_page_transition(self, scope="page"):
        return self.page_transitions.begin_page_transition(scope)

    def queue_page_reveal(self):
        return self.page_transitions.queue_page_reveal()

    def reveal_page(self, generation):
        return self.page_transitions.reveal_page(generation)

    def cancel_page_transition(self):
        return self.page_transitions.cancel_page_transition()

    def page_needs_cover(self, name, clip=None):
        return self.page_transitions.page_needs_cover(name, clip)

    def player_has_clip(self, player, clip):
        return self.page_transitions.player_has_clip(player, clip)

    def cancel_prepared_video_reveal(self):
        return self.page_transitions.cancel_prepared_video_reveal()

    def prepared_video_is_current(self, panel, player, media_generation, reveal_generation):
        return self.page_transitions.prepared_video_is_current(panel, player, media_generation, reveal_generation)

    def show_ready_video(self, panel, player, media_generation, reveal_generation):
        return self.page_transitions.show_ready_video(panel, player, media_generation, reveal_generation)

    def finish_ready_video(
        self, panel, player, media_generation, reveal_generation, attempt, geometry
    ):
        return self.page_transitions.finish_ready_video(panel, player, media_generation, reveal_generation, attempt, geometry)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "transition_cover"):
            self.position_transition_covers()

    def effective_snapshot(self):
        return self.editing_page.effective_snapshot()

    def effective_clip(self):
        return self.editing_page.effective_clip()

    def effective_memberships(self):
        return self.editing_page.effective_memberships()

    def editing_history(self):
        return self.editing_page.editing_history()

    def editing_state(self, clip_id, atomic=None):
        return self.editing_page.editing_state(clip_id, atomic)

    def show_clip_context_menu(self, position):
        return self.clip_library.show_clip_context_menu(position)

    def highlight_home_clip(self, item):
        return self.clip_library.highlight_home_clip(item)

    def browse_library_clip(self, item):
        return self.clip_library.browse_library_clip(item)

    def edit_context_clip(self):
        return self.clip_library.edit_context_clip()

    def open_context_file_location(self):
        return self.clip_library.open_context_file_location()

    def start_atomic_edit(self, clip_id, origin=None):
        return self.editing_page.start_atomic_edit(clip_id, origin)

    def atomic_changed(self):
        return self.editing_page.atomic_changed()

    def can_save_atomic(self):
        return self.editing_page.can_save_atomic()

    def save_atomic_edit(self):
        return self.editing_page.save_atomic_edit()

    def discard_atomic_edit(self):
        return self.editing_page.discard_atomic_edit()

    def confirm_revert_atomic(self):
        return self.editing_page.confirm_revert_atomic()

    def revert_atomic_edit(self):
        return self.editing_page.revert_atomic_edit()

    def return_from_atomic_edit(self, origin, clip_id, scroll_position):
        return self.editing_page.return_from_atomic_edit(origin, clip_id, scroll_position)

    def restore_library_scroll(self, position):
        return self.clip_library.restore_library_scroll(position)

    def navigation_target(self, name):
        if name == "Browse":
            return self.expected_browse_clip(), self.browse.player
        if name == "Editing":
            return self.expected_editing_clip(), self.player
        if name == "Export":
            return self.workspace.expected_clip(self.workspace.entry_view()), self.export_player
        return None, None

    def cancel_pending_navigation(self):
        if self.pending_page is None:
            return
        self.pending_page_generation += 1
        self.pending_page = None
        self.pending_navigation_timer.stop()
        if self.statusBar().currentMessage() == "Loading…":
            self.statusBar().clearMessage()
        for destination, control in self.nav.items():
            control.setChecked(destination == self.current_panel)

    def show_pending_navigation_status(self):
        if self.pending_page is not None:
            self.statusBar().showMessage("Loading…")

    def navigate_panel(self, name):
        if name == self.current_panel:
            self.cancel_pending_navigation()
            self.panel(name, export_entry=name == "Export")
            return
        if name not in {"Browse", "Editing", "Export"} or (
            self.current_panel == "Config" or self.atomic_edit or self.has_pending_range()
        ):
            self.cancel_pending_navigation()
            self.panel(name, export_entry=name == "Export")
            return
        clip, player = self.navigation_target(name)
        if clip is None or self.player_has_clip(player, clip):
            self.cancel_pending_navigation()
            self.panel(name, export_entry=name == "Export")
            return
        key = self.clip_load_key(clip, name)
        if (
            self.pending_page is not None
            and self.pending_page["name"] == name
            and self.pending_page["key"] == key
        ):
            return
        self.cancel_pending_navigation()
        self.pending_page_generation += 1
        self.pending_page = {
            "name": name, "key": key, "player": player,
            "generation": self.pending_page_generation,
        }
        for destination, control in self.nav.items():
            control.setChecked(destination == self.current_panel)
        self.pending_navigation_timer.start()
        if player.loaded_clip is None or self.clip_load_key(player.loaded_clip, name) != key:
            if name in {"Browse", "Editing"}:
                self.prepared_clips[name] = key
            player.load(clip)

    def finish_pending_navigation(self, generation, media_generation):
        pending = self.pending_page
        if pending is None or pending["generation"] != generation:
            return
        player = pending["player"]
        if player.media.generation != media_generation or player.awaiting_frame:
            return
        name = pending["name"]
        clip, _ = self.navigation_target(name)
        if clip is None or self.clip_load_key(clip, name) != pending["key"]:
            self.cancel_pending_navigation()
            self.navigate_panel(name)
            return
        self.capture_inactive_frame(player, media_generation)
        self.cancel_pending_navigation()
        self.panel(name, export_entry=name == "Export")

    def call_page_hook(self, panel, hook, *args, **kwargs):
        method = getattr(self.page_lifecycle.get(panel), hook, None)
        if method is not None:
            return method(*args, **kwargs)

    def panel(self, name, *, export_entry=False):
        self.cancel_pending_navigation()
        stamp = self.catalogue_stamp()
        previous = self.current_panel
        changing_panel = name != previous
        if not changing_panel and self._panel_initialized:
            if stamp != self.reference_stamp:
                self.source_stats.clear()
                self.refresh_references()
                self.refresh_library()
            if export_entry:
                self.workspace.reenter(export_entry=True)
            return
        if changing_panel and self.call_page_hook(previous, "can_leave", name) is False:
            return
        if self.atomic_edit and self.current_panel == "Editing" and name != "Editing":
            if not self.confirm_revert_atomic():
                return
            self.discard_atomic_edit()
        if not self.ensure_range_complete():
            return
        if export_entry:
            self.workspace.prepare_entry_view()
        self.submit_resume = False
        if name == "Editing" and not self.atomic_edit and not self.catalogue.state("session"):
            self.error("Create a session before entering Editing")
            return
        self._navigating = True
        if stamp != self.reference_stamp:
            self.source_stats.clear()
        for player in (self.player, self.export_player, self.browse.player):
            if player.loaded_clip is not None:
                self.source_stats.pop(player.loaded_clip["source_path"], None)
        self.cancel_prepared_video_reveal()
        target_clip = (
            self.expected_browse_clip() if name == "Browse"
            else self.expected_editing_clip() if name == "Editing"
            else self.expected_export_clip() if name == "Export"
            else None
        )
        needs_cover = self.page_needs_cover(name, target_clip)
        if needs_cover:
            self.begin_page_transition()
        else:
            self.cancel_page_transition()
        ready_player = self.page_transitions.prepare_ready_player(name, target_clip, needs_cover)
        self.cancel_space()
        for player in (self.player, self.export_player, self.browse.player):
            player.play_on_ready = False
            player.end_space_press.invalidate()
            player.media.pause()
        if changing_panel:
            self.call_page_hook(previous, "prepare_leave", name)
            self.share_controller.reset_for_panel_change()
            self.remember_library_page(self.current_panel)
        if changing_panel:
            self.call_page_hook(name, "prepare_enter", previous, export_entry=export_entry)
        # Hiding focused filters can select an item from the outgoing page's list.
        # That automatic focus change must not become a manual Browse selection.
        library_signals_blocked = self.library.blockSignals(True)
        if changing_panel and self._panel_initialized:
            self._library_prior_selected = {
                item.data(Qt.ItemDataRole.UserRole) for item in self.library.selectedItems()
            }
            self._library_prior_current = self.selected_id(self.library)
            self._library_prior_scroll = (
                self.library.horizontalScrollBar().value(),
                self.library.verticalScrollBar().value(),
            )
            self.library_items_cache[self.current_panel] = (
                self.active_library_signature,
                [self.library.takeItem(0) for _ in range(self.library.count())],
            )
        self.current_panel = name
        active_filters = self.library_filter_buttons(name)
        self.clip_filter, self.game_filter, self.project_filter = active_filters
        for controls in (self.shared_filter_buttons, self.browse_filter_buttons):
            for control in controls:
                control.setVisible(controls is active_filters)
        self.update_unavailable_control()
        self.completed_session_armed = False
        if name != "Editing":
            self.tip_timer.stop()
        if name == "Browse":
            self.browse_time_timer.start()
        else:
            self.browse_time_timer.stop()
        if name in {"Home", "Session"}:
            self.library_time_timer.start()
        else:
            self.library_time_timer.stop()
        self.reject_enter_armed = False
        if name != "Editing":
            self.rating.command_preview = None
            self.rating.update()
        self.center.setCurrentWidget(self.pages[name][0])
        if changing_panel:
            # Clearing the player changes Browse's layout; do it after the page is hidden.
            self.call_page_hook(previous, "leave", name)
        for destination, control in self.nav.items():
            control.setChecked(destination == name)
        self.editing_page.update_visibility(name == "Editing")
        self.search.setVisible(name not in {"Browse", "Editing", "Export", "Config"})
        self.filters.setVisible(name not in {"Editing", "Export", "Config"})
        self.browse_filters.setVisible(name == "Browse")
        self.library_toolbar.setVisible(name not in {"Editing", "Export", "Config"})
        self.workspace.controls.setVisible(name == "Export")
        self.workspace.list_footer.setVisible(name == "Export")
        self.update_collection_controls()
        self.left_layout.setContentsMargins(
            0, 0 if name in {"Home", "Browse", "Session", "Config"} else 4,
            0 if name == "Config" else 8, 4,
        )
        self.library.setVisible(name != "Config")
        self.library_error.setVisible(name != "Config" and bool(self.library_error.text()))
        self.config_editor.sidebar_header.setVisible(name == "Config")
        self.config_editor.sidebar.setVisible(name == "Config")
        self.update_time_sort_control()
        self.library.setSelectionMode(
            QListWidget.SelectionMode.SingleSelection
            if name in {"Home", "Browse", "Editing"}
            else QListWidget.SelectionMode.ExtendedSelection
        )
        self.library.membership_selection = name == "Export"
        self.library.selectionModel().member_type = None
        self.library.blockSignals(library_signals_blocked)
        if stamp != self.reference_stamp:
            self.refresh_references()
        else:
            self.session_counts.setVisible(
                bool(self.catalogue.state("session")) and name == "Editing" and not self.atomic_edit
            )
            if name == "Session":
                self.refresh_session_status()
        self.library_page_switch = changing_panel
        self.refresh_library()
        QTimer.singleShot(0, lambda panel=name: self.position_clip_page_once(panel))
        self.call_page_hook(name, "enter", previous, export_entry=export_entry)
        self.page_transitions.reveal_ready_player(name, ready_player)
        self.queue_page_reveal()
        self.schedule_preload()
        self._navigating = False
        self._panel_initialized = True

    def refresh_references(self):
        return self.clip_library.refresh_references()

    def update_folder_size_row(self, item, data):
        return self.folder_controller.update_folder_size_row(item, data)

    def request_folder_sizes(self, folders=None, *, force=False):
        return self.folder_controller.request_folder_sizes(folders, force=force)

    def refresh_session_status(self, clips=None):
        return self.editing_page.refresh_session_status(clips)

    def update_session_game_bar(self, clips=None):
        return self.session_page.update_session_game_bar(clips)

    def set_overview_period(self, period):
        return self.session_page.set_overview_period(period)

    def refresh_library_overview(self, clips=None):
        return self.session_page.refresh_library_overview(clips)

    def add_overview_row(self, name, counts, size, *, emphasized=False, reference_total=None):
        return self.session_page.add_overview_row(name, counts, size, emphasized=emphasized, reference_total=reference_total)

    def render_card(self, item, clip):
        return self.clip_library.render_card(item, clip)

    def schedule_thumbnails(self, *_args):
        return self.clip_library.schedule_thumbnails(*_args)

    def resume_thumbnails(self):
        return self.clip_library.resume_thumbnails()

    def request_visible_thumbnails(self):
        return self.clip_library.request_visible_thumbnails()

    def thumbnail_status(self, item, key):
        return self.clip_library.thumbnail_status(item, key)

    def thumbnail_ready(self, clip_id, key, image):
        return self.clip_library.thumbnail_ready(clip_id, key, image)

    def refresh_browse_times(self):
        return self.clip_library.refresh_browse_times()

    def refresh_library_times(self):
        return self.clip_library.refresh_library_times()

    def browse_sort_key(self, clip):
        return self.clip_library.browse_sort_key(clip)

    def filtered_clips(self, clips, panel):
        return self.clip_library.filtered_clips(clips, panel)

    def expected_browse_clip(self):
        return self.clip_library.expected_browse_clip()

    def expected_editing_clip(self):
        return self.editing_page.expected_editing_clip()

    def expected_export_clip(self):
        return self.workspace.expected_clip()

    def clip_load_key(self, clip, pane="Editing"):
        return self.page_transitions.clip_load_key(clip, pane)

    def refresh_video_preferences(self):
        return self.page_transitions.refresh_video_preferences()

    def schedule_preload(self):
        return self.page_transitions.schedule_preload()

    def prepare_inactive_clips(self):
        return self.page_transitions.prepare_inactive_clips()

    def take_prepared_clip(self, panel, clip):
        return self.page_transitions.take_prepared_clip(panel, clip)

    def update_time_sort_control(self):
        return self.clip_library.update_time_sort_control()

    def toggle_time_sort(self):
        return self.clip_library.toggle_time_sort()

    def toggle_browse_sort(self):
        return self.clip_library.toggle_browse_sort()

    def unavailable_setting_key(self, panel):
        return self.clip_library.unavailable_setting_key(panel)

    def update_unavailable_control(self):
        return self.clip_library.update_unavailable_control()

    def toggle_unavailable(self, checked):
        return self.clip_library.toggle_unavailable(checked)

    def update_browse_navigation(self):
        return self.clip_library.update_browse_navigation()

    def remember_library_page(self, panel=None):
        return self.clip_library.remember_library_page(panel)

    def position_selected_clip(self):
        return self.clip_library.position_selected_clip()

    def position_clip_page_once(self, panel):
        return self.clip_library.position_clip_page_once(panel)

    def update_library_scroll_fades(self, *_args):
        return self.clip_library.update_library_scroll_fades(*_args)

    def refresh_library_from_controls(self, *_args):
        return self.clip_library.refresh_library_from_controls(*_args)

    def refresh_library(self, *, reset_selection=False):
        return self.clip_library.refresh_library(reset_selection=reset_selection)

    def select_clip(self, item, previous=None):
        return self.clip_library.select_clip(item, previous)

    def switch_editing_clip(self, clip_id):
        return self.editing_page.switch_editing_clip(clip_id)

    def load_clip(self, clip_id, *, prepared=False):
        return self.editing_page.load_clip(clip_id, prepared=prepared)

    def refresh_title_presentation(self):
        return self.editing_page.refresh_title_presentation()

    def render_working_title(self, clip, label=None):
        return self.editing_page.render_working_title(clip, label)

    def render_clip(self):
        return self.editing_page.render_clip()

    def render_command_history(self):
        return self.editing_page.render_command_history()

    def field_reminder_hovered(self, link):
        return self.editing_page.field_reminder_hovered(link)

    @staticmethod
    def field_options_tooltip(game, key, state):
        return EditingPage.field_options_tooltip(game, key, state)

    def render_field_reminder(self, clip, game):
        return self.editing_page.render_field_reminder(clip, game)

    @editing_action
    def edit(self, patch, **kwargs):
        return self.editing_page.edit(patch, **kwargs)

    @editing_action
    def submit(self):
        return self.editing_page.submit()

    @editing_action
    def add_to_project_next(self):
        return self.editing_page.add_to_project_next()

    @editing_action
    def advance_review(self, *, finish_completed=False):
        return self.editing_page.advance_review(finish_completed=finish_completed)

    def show_session_complete(self):
        return self.editing_page.show_session_complete()

    def remove_from_session(self):
        return self.editing_page.remove_from_session()

    def navigate_next_undefined(self):
        return self.editing_page.navigate_next_undefined()

    def navigate(self, offset):
        return self.clip_library.navigate(offset)

    def active_player(self):
        if self.current_panel == "Browse":
            return self.browse.player
        return self.export_player if self.current_panel == "Export" else self.player

    def remember_draft(self, text):
        return self.editing_page.remember_draft(text)

    def editing_paused(self):
        return self.editing_page.editing_paused()

    def command_focus_changed(self, old, new):
        return self.editing_page.command_focus_changed(old, new)

    def command_playback_changed(self, state):
        return self.editing_page.command_playback_changed(state)

    def update_command_state(self):
        return self.editing_page.update_command_state()

    def named_value_candidate(self, result, clip):
        return self.editing_page.named_value_candidate(result, clip)

    def cancel_named_value_registration(self):
        return self.editing_page.cancel_named_value_registration()

    def command_registration_changed(self, *_):
        return self.editing_page.command_registration_changed(*_)

    def register_named_value(self):
        return self.editing_page.register_named_value()

    def check_named_value_draft(self, source):
        return self.editing_page.check_named_value_draft(source)

    def review_mode(self):
        return self.editing_page.review_mode()

    def insert_command_separator(self):
        return self.editing_page.insert_command_separator()

    def refresh_shortcut_hint(self):
        return self.editing_page.refresh_shortcut_hint()

    def cancel_space(self):
        self.space_timer.stop()
        self.space_down = False
        if hasattr(self, "player"):
            self.active_player().fast(False)

    def choose_session_mode(self, mode):
        return self.session_page.choose_session_mode(mode)

    def update_session_scope_outline(self, *_args):
        return self.session_page.update_session_scope_outline(*_args)

    def update_session_scope_label(self, clips=None):
        return self.session_page.update_session_scope_label(clips)

    @editing_action
    def edit_tag(self):
        return self.clip_actions.edit_tag()

    def show_shortcuts(self):
        return self.editing_page.show_shortcuts()

    def update_library_hover_row(self, hovered=None):
        return self.clip_library.update_library_hover_row(hovered)

    def eventFilter(self, watched: QObject, event):
        if self.deferred_close_requested and (
            watched is self and event.type() == QEvent.Type.WindowUnblocked
            or isinstance(watched, QDialog) and event.type() in {
                QEvent.Type.Hide, QEvent.Type.Destroy,
            }
        ):
            QTimer.singleShot(0, self.resume_deferred_close)

        if hasattr(self, "named_value_registration") and self.named_value_registration and (
            event.type() == QEvent.Type.ApplicationDeactivate
            or event.type() == QEvent.Type.FocusOut and watched is self.command
        ):
            self.cancel_named_value_registration()
        if (
            getattr(self, "settings_dialog", None) is not None
            and self.settings_dialog.isVisible()
            and isinstance(watched, QWidget)
            and (watched is self or self.isAncestorOf(watched))
            and watched is not self.settings_dialog
            and not self.settings_dialog.isAncestorOf(watched)
            and event.type() in {
                QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease,
                QEvent.Type.MouseButtonDblClick, QEvent.Type.Wheel,
                QEvent.Type.KeyPress, QEvent.Type.KeyRelease, QEvent.Type.Shortcut,
            }
        ):
            return True
        if (
            event.type() == QEvent.Type.MouseButtonPress
            and isinstance(watched, QWidget)
            and not QApplication.activePopupWidget()
        ):
            focus = QApplication.focusWidget()
            if isinstance(focus, (QLineEdit, QPlainTextEdit, QTextEdit, QAbstractSpinBox)) or (
                isinstance(focus, QComboBox) and focus.isEditable()
            ):
                field = focus
                if isinstance(focus.parentWidget(), (QAbstractSpinBox, QComboBox)):
                    field = focus.parentWidget()
                if (
                    watched.window() is field.window()
                    and not field.rect().contains(
                        field.mapFromGlobal(event.globalPosition().toPoint())
                    )
                ):
                    if focus is self.command and self.current_panel == "Editing":
                        self.review_mode()
                    else:
                        focus.clearFocus()
        if watched == self.library.viewport() and event.type() in {
            QEvent.Type.Leave, QEvent.Type.HoverLeave,
        }:
            self.update_library_hover_row()
        if (
            watched is self.library.viewport()
            and self.current_panel in {"Home", "Session"}
            and event.type() == QEvent.Type.MouseButtonDblClick
            and event.button() == Qt.MouseButton.LeftButton
        ):
            item = self.library.itemAt(event.position().toPoint())
            if item is not None:
                self.browse_library_clip(item)
                return True
        if (
            watched is self.library.viewport()
            and self.current_panel == "Home"
        ):
            if (
                event.type() == QEvent.Type.MouseButtonPress
                and event.button() == Qt.MouseButton.LeftButton
            ):
                item = self.library.itemAt(event.position().toPoint())
                if item is not None:
                    self.highlight_home_clip(item)
                return True
            if (
                event.type() == QEvent.Type.MouseButtonRelease
                and event.button() == Qt.MouseButton.LeftButton
            ):
                return True
        if event.type() == QEvent.Type.ApplicationDeactivate:
            self.scan_on_reactivation = True
        elif event.type() == QEvent.Type.ApplicationActivate and self.scan_on_reactivation:
            self.scan_on_reactivation = False
            self.request_auto_scan()
        if (
            event.type() == QEvent.Type.Resize
            and hasattr(self, "library")
            and watched is self.library.viewport()
        ):
            self.update_library_scroll_fades()
        if (
            event.type() in {QEvent.Type.Resize, QEvent.Type.Move}
            and watched in (self.center, self.command_area, self.export_player.video_container)
            and self.transition_pending
        ):
            self.position_transition_covers()
        if event.type() == QEvent.Type.ShortcutOverride:
            focus = QApplication.focusWidget()
            if (
                isinstance(focus, (QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox))
                and event.modifiers() & Qt.KeyboardModifier.ControlModifier
                and event.key() in {Qt.Key.Key_Z, Qt.Key.Key_Y}
            ):
                event.accept()
                return True
        if event.type() in {QEvent.Type.MouseButtonPress, QEvent.Type.Wheel}:
            self.completed_session_armed = False
            self.command_separator_range = None
            self.reject_enter_armed = False
            self.submit_resume = False
            self.update_command_state()
            self.cancel_space()
        if event.type() in {QEvent.Type.ApplicationDeactivate, QEvent.Type.FocusOut}:
            self.command_separator_range = None
            if event.type() == QEvent.Type.ApplicationDeactivate:
                self.completed_session_armed = False
                self.submit_resume = False
                self.consume_resume_space = False
                self.update_command_state()
            self.cancel_space()
        if event.type() == QEvent.Type.KeyRelease and event.key() == Qt.Key.Key_Space:
            if self.consume_resume_space:
                if not event.isAutoRepeat():
                    self.consume_resume_space = False
                return True
            if not event.isAutoRepeat() and self.space_down:
                held = not self.space_timer.isActive()
                self.cancel_space()
                if not held and not self.active_player().ended:
                    self.active_player().toggle()
                return True
        if (
            event.type() != QEvent.Type.KeyPress
            or QApplication.activeModalWidget()
            or QApplication.activePopupWidget()
        ):
            return super().eventFilter(watched, event)
        handler = getattr(self.page_lifecycle.get(self.current_panel), "handle_key", None)
        if handler is None:
            return super().eventFilter(watched, event)
        focus = (
            watched
            if isinstance(watched, (QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox))
            else QApplication.focusWidget()
        )
        if self.playback_keys.dispatch(handler, event, focus):
            return True
        return super().eventFilter(watched, event)

    def has_pending_range(self):
        return self.range_controller.has_pending_range()

    def range_endpoints(self):
        return self.range_controller.range_endpoints()

    def range_clip(self):
        return self.range_controller.range_clip()

    def ensure_range_complete(self):
        return self.range_controller.ensure_range_complete()

    def update_range_warning(self):
        return self.range_controller.update_range_warning()

    def reset_pending_range(self):
        return self.range_controller.reset_pending_range()

    def mark_in(self):
        return self.range_controller.mark_in()

    def mark_out(self):
        return self.range_controller.mark_out()

    @editing_action
    def mark_range_point(self, endpoint):
        return self.range_controller.mark_range_point(endpoint)

    @editing_action
    def save_range(self, start, end):
        return self.range_controller.save_range(start, end)

    def clear_range(self):
        return self.range_controller.clear_range()

    def new_project(self):
        return self.workspace.new_project()

    def rename_project(self):
        return self.workspace.rename_project()

    def delete_project(self):
        return self.workspace.delete_project()

    def update_collection_controls(self, projects=None):
        return self.editing_page.update_collection_controls(projects)

    def toggle_project_collection(self, project_id):
        return self.editing_page.toggle_project_collection(project_id)

    def auto_add_destination(self):
        return self.editing_page.auto_add_destination()

    def show_memberships(self):
        return self.editing_page.show_memberships()

    @editing_action
    def membership(self, include, project_id):
        return self.editing_page.membership(include, project_id)

    def create_session(self, mode):
        return self.session_page.create_session(mode)

    def end_session(self):
        return self.session_page.end_session()

    def return_to_session_setup(self):
        return self.session_page.return_to_session_setup()

    def selected_clip(self):
        return self.clip_actions.selected_clip()

    @editing_action
    def change_game(self):
        return self.clip_actions.change_game()

    @editing_action
    def reset_metadata(self):
        return self.clip_actions.reset_metadata()

    def update_history_controls(self):
        return self.clip_actions.update_history_controls()

    def undo(self, redo=False):
        return self.clip_actions.undo(redo)

    def background(self, function, done, label="Working…", *, quiet=False):
        if self.close_requested:
            return
        if self.worker is not None or self.activities.busy():
            self.error("Wait for the current operation to finish")
            return
        self.worker = Worker(function)
        results = []
        if quiet:
            self.worker.succeeded.connect(results.append)

            def failed_quietly(message):
                if not self.close_requested:
                    self.statusBar().showMessage(f"Automatic scan: {message}", 12000)

            self.worker.failed.connect(failed_quietly)

            def finished_quietly():
                self.worker.deleteLater()
                self.worker = None
                self.activities._schedule()
                if self.close_requested:
                    QTimer.singleShot(0, self.close)
                    return
                if results:
                    try:
                        done(results[0])
                    except Exception as error:
                        logging.exception("Automatic scan refresh failed")
                        self.statusBar().showMessage(f"Automatic scan: {error}", 12000)

            self.worker.finished.connect(finished_quietly)
            self.worker.start()
            return
        progress = QProgressDialog(label, "Cancel", 0, 0, self)
        progress.setWindowModality(Qt.WindowModality.ApplicationModal)
        progress.setMinimumDuration(0)
        progress.setAutoClose(False)
        progress.setAutoReset(False)

        def cancel():
            self.worker.cancelled.set()
            progress.setLabelText("Cancelling… Please wait.")
            progress.setCancelButton(None)
            progress.show()

        progress.canceled.connect(cancel)
        self.worker.progress.connect(
            lambda text: progress.setLabelText(text) if not self.worker.cancelled.is_set() else None
        )

        def succeeded(result):
            results.append(result)

        def failed(message):
            if not self.close_requested:
                self.error(message)

        def finished():
            progress.canceled.disconnect(cancel)
            progress.close()
            progress.deleteLater()
            self.worker.deleteLater()
            self.worker = None
            self.activities._schedule()
            if self.close_requested:
                QTimer.singleShot(0, self.close)
                return
            if results:
                try:
                    continuation = done(results[0])
                    if callable(continuation):
                        continuation()
                except Exception as error:
                    self.error(error)

        self.worker.succeeded.connect(succeeded)
        self.worker.failed.connect(failed)
        self.worker.finished.connect(finished)
        progress.show()
        progress.repaint()
        QTimer.singleShot(0, self.worker.start)

    def add_folder(self, directory=None, *, assignment_mode="automatic", selected_game=None):
        return self.folder_controller.add_folder(directory, assignment_mode=assignment_mode, selected_game=selected_game)

    def remember_media(self, found):
        return self.folder_controller.remember_media(found)

    def reinspect(self):
        return self.folder_controller.reinspect()

    def request_auto_scan(self):
        return self.folder_controller.request_auto_scan()

    def auto_scan(self):
        return self.folder_controller.auto_scan()

    def rescan(self, force=False, *, quiet=False):
        return self.folder_controller.rescan(force, quiet=quiet)

    def show_folder_context_menu(self, position):
        return self.folder_controller.show_folder_context_menu(position)

    def update_folder_actions(self):
        return self.folder_controller.update_folder_actions()

    def edit_capture_folder(self):
        return self.folder_controller.edit_capture_folder()

    def toggle_folder(self):
        return self.folder_controller.toggle_folder()

    def confirm_folder_removal(self, folder, clips):
        return self.folder_controller.confirm_folder_removal(folder, clips)

    def remove_folder(self, *, saved_folder_id=None):
        return self.folder_controller.remove_folder(saved_folder_id=saved_folder_id)

    def export_selection(self, *, refresh_library=True):
        return self.workspace.export_selection(refresh_library=refresh_library)

    def save_settings(self):
        temporary = self.settings_path.with_suffix(".tmp")
        temporary.write_text(yaml.safe_dump(self.settings, allow_unicode=True), encoding="utf-8")
        temporary.replace(self.settings_path)
        self.schedule_preload()

    def rotate_tip(self):
        return self.editing_page.rotate_tip()

    def update_tips_enabled(self):
        return self.editing_page.update_tips_enabled()

    def editing_bottom_size(self):
        return self.editing_page.editing_bottom_size()

    def update_editing_bottom_size(self):
        return self.editing_page.update_editing_bottom_size()

    def set_playback_volume(self, value):
        self.settings["playback_volume"] = value
        for player in (
            getattr(self, "browse", None) and self.browse.player,
            getattr(self, "player", None),
            getattr(self, "export_player", None),
        ):
            if player is None or player.volume.value() == value:
                continue
            player.volume.blockSignals(True)
            player.volume.setValue(value)
            player.volume.blockSignals(False)
            player.audio.setVolume(value / 100)
        self.save_settings()

    def run_export(self):
        return self.workspace.run_export()

    def add_export_job(self, job_id, label, *, paused=False):
        return self.workspace.add_export_job(job_id, label, paused=paused)

    def restore_export_jobs(self):
        return self.workspace.restore_export_jobs()

    @property
    def share_flash_timers(self):
        return self.share_controller.share_flash_timers

    @property
    def share_context(self):
        return self.share_controller.share_context

    @property
    def share_watched_job(self):
        return self.share_controller.share_watched_job

    @property
    def share_completed(self):
        return self.share_controller.share_completed

    @property
    def share_ignored_jobs(self):
        return self.share_controller.share_ignored_jobs

    @property
    def share_spinner(self):
        return self.share_controller.share_spinner

    @property
    def share_spinner_angle(self):
        return self.share_controller.share_spinner_angle

    def flash_share(self, control):
        return self.share_controller.flash_share(control)

    def update_share_controls(self):
        return self.share_controller.update_share_controls()

    def advance_share_spinner(self):
        return self.share_controller.advance_share_spinner()

    def share(self):
        return self.share_controller.share()

    def open_configs(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.root / "configs/games")))

    def reload_configs(self):
        return self.clip_actions.reload_configs()

    def reset_layout(self):
        self.showNormal()
        self.resize(1400, 918)
        self.splitter.setSizes([420, 980])

    def blocking_modal(self):
        modal = QApplication.activeModalWidget()
        if modal is None:
            return None
        if modal.windowModality() == Qt.WindowModality.ApplicationModal:
            return modal
        parent = modal
        while parent is not None:
            if parent is self:
                return modal
            parent = parent.parentWidget()
        return None

    def defer_close_until_unblocked(self):
        # This records intent only; normal exit confirmation/cancellation runs after the modal.
        self.deferred_close_requested = True
        QTimer.singleShot(0, self.resume_deferred_close)

    def resume_deferred_close(self):
        if not self.deferred_close_requested or not self.isVisible():
            return
        if self.blocking_modal() is not None:
            return
        if sys.platform == "win32" and not self.blocked_close_bell.user32.IsWindowEnabled(
            self.blocked_close_bell.handle
        ):
            return
        self.deferred_close_requested = False
        self.close()

    def closeEvent(self, event):
        self.deferred_close_requested = False

        if (
            not self.close_requested
            and self.call_page_hook(self.current_panel, "can_leave", None) is False
        ):
            event.ignore()
            return
        if self.activities.busy():
            if not self.close_requested:
                answer = QMessageBox.question(
                    self, "Exit while output jobs are active?",
                    "Output jobs are queued or running. Exit and cancel them?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                if answer != QMessageBox.StandardButton.Yes:
                    event.ignore()
                    return
            self.close_requested = True
            self.scan_timer.stop()
            self.scan_retry_timer.stop()
            self.activities.cancel_all()
            if self.activities.busy():
                self.statusBar().showMessage("Closing after output jobs stop…")
                event.ignore()
                return
        if self.worker:
            self.close_requested = True
            self.scan_timer.stop()
            self.scan_retry_timer.stop()
            self.worker.cancelled.set()
            self.statusBar().showMessage("Closing after the current operation stops…")
            event.ignore()
            return
        if self.folder_size_worker:
            self.close_requested = True
            self.scan_timer.stop()
            self.scan_retry_timer.stop()
            self.folder_size_worker.cancelled.set()
            event.ignore()
            return
        self.cancel_pending_navigation()
        self.atomic_edit = None
        if getattr(self, "settings_dialog", None) is not None:
            self.save_settings()
            self.settings_dialog.reject()
        self.thumbnails.close()
        self.preload_timer.stop()
        self.browse_time_timer.stop()
        self.library_time_timer.stop()
        self.player.media.shutdown()
        self.export_player.media.shutdown()
        self.browse.player.media.shutdown()
        self.scan_timer.stop()
        self.scan_retry_timer.stop()
        QApplication.instance().removeEventFilter(self)
        self.blocked_close_bell.remove()
        try:
            QApplication.instance().styleHints().colorSchemeChanged.disconnect(
                self.system_theme_changed
            )
        except RuntimeError:
            pass
        event.accept()


def style_application(application):
    apply_theme(application)


def main():
    from logging.handlers import RotatingFileHandler

    import PySide6

    (ROOT / "data").mkdir(exist_ok=True)
    instance_lock = QLockFile(str(ROOT / "data/dfsorter.lock"))
    instance_lock.setStaleLockTime(0)
    if not instance_lock.tryLock(0):
        return 0
    config_notices = prepare_game_configs()
    prepare_tip_configs()
    logging.basicConfig(
        level=logging.INFO,
        handlers=[
            RotatingFileHandler(
                ROOT / "data/dfsorter.log", maxBytes=1_000_000, backupCount=2, encoding="utf-8"
            )
        ],
    )
    QCoreApplication.addLibraryPath(str(Path(PySide6.__file__).parent / "plugins"))
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("DFSorter.Desktop")
    application = QApplication(sys.argv)
    application.setWindowIcon(QIcon(str(ROOT / "resources/mascot/dfsorter.ico")))
    window = Window()
    window.show()
    if config_notices:
        QTimer.singleShot(
            0,
            lambda: QMessageBox.warning(
                window,
                "Game configuration conflicts",
                "Some incoming game settings could not be merged. Local settings were kept.\n\n"
                + "\n".join(config_notices)
                + "\n\nDetails: configs/default-updates/merge-conflicts.txt",
            ),
        )
    try:
        return application.exec()
    finally:
        instance_lock.unlock()


if __name__ == "__main__":
    sys.exit(main())
