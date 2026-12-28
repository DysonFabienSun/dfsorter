import logging
import os
import stat
import subprocess as subprocess
import sys
import threading
from collections import Counter, defaultdict
from pathlib import Path

os.environ.setdefault("QT_MEDIA_BACKEND", "ffmpeg")

import yaml
from PySide6.QtCore import (
    QCoreApplication,
    QEvent,
    QLockFile,
    QObject,
    Qt,
    QThread,
    QTimer,
    QUrl,
    Signal,
)
from PySide6.QtGui import (
    QAction,
    QFont,
    QFontMetrics,
    QIcon,
)
from PySide6.QtGui import (
    QDesktopServices as QDesktopServices,
)
from PySide6.QtMultimedia import QMediaPlayer
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QApplication,
    QComboBox,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QProgressDialog,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QTextEdit,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from . import app_paths
from .activities import Activities
from .app_paths import (
    ROOT,
    app_identity,
    prepare_agent_guide,
    prepare_game_configs,
    prepare_tip_configs,
)
from .browse import BrowsePage
from .catalogue import Catalogue
from .clip_actions import ClipActions
from .clip_library import ClipLibrary
from .config import Registry
from .config_editor import ConfigEditor
from .config_report import write_validation_report
from .config_watch import GameConfigWatcher, game_file_snapshot
from .editing import AtomicEditState as AtomicEditState
from .editing import EditingPage, editing_action
from .editing import FieldReminder as FieldReminder
from .folder_controller import FolderController
from .folder_controller import folder_storage as folder_storage
from .history import EditHistory
from .i18n import active_language, install_translators, read_settings
from .interface_mode import LITE_PAGES, is_lite, source_override, valid_mode
from .notifications import NotificationButton, Notifications
from .recorder_sources import detect_roots as detect_source_roots
from .onboarding import (
    TourOverlay,
    WelcomeOverlay,
    editing_tour_steps,
    full_tour_steps,
    lite_tour_steps,
)
from .output import share_clip as share_clip
from .overview import (
    capture_datetime,
)
from .page_transitions import PageTransitions
from .playback import playback_volume
from .playback_keys import PlaybackKeys
from .project_workspace import ProjectWorkspace
from .ranges import RangeController
from .release_update import installed_release
from .session_page import SessionPage
from .settings_dialog import SettingsDialog
from .share_controller import ShareController
from .theme import (
    SIZES,
    apply_lite_theme,
    apply_theme,
    font,
    game_palette,
    resolved_scheme,
    role,
    widget_colors,
)
from .thumbnails import ThumbnailCache
from .picture_worker import PictureWorker
from .tips import TipLibrary
from .ui_menus import CheckMenu as CheckMenu
from .ui_menus import FilterMenuButton as FilterMenuButton
from .ui_menus import ProjectMembershipMenu as ProjectMembershipMenu
from .update_ui import UpdateController
from .widgets import (
    NavigationTab,
    PanelFrame,
    PanelGround,
    PanelHeader,
    WorkAreaCover,
    WorkAreaFrame,
    icon,
    refresh_heading_icon,
    refresh_icons,
    set_icon,
    tool,
)
from .widgets import (
    button as button,
)
from .widgets import (
    page as page,
)
from .window_chrome import apply_caption_colors

translate = QCoreApplication.translate

FULL_PAGES = ("Home", "Browse", "Session", "Editing", "Export", "Config")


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


class CurrentPageStack(QStackedWidget):
    def minimumSizeHint(self):
        page = self.currentWidget()
        # Qt measures every stack page for the width. Keep the active page's height.
        minimum = super().minimumSizeHint()
        if page is not None:
            minimum.setHeight(page.minimumSizeHint().height())
        return minimum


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
    welcome_requested = Signal()
    panel_changed = Signal()

    def __init__(self, root=ROOT, *, choose_first_run=False, settings_state=None):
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
        self.restart_requested = False
        self.deferred_close_requested = False
        self.root = Path(root)
        self.external_game_configs_pending = False
        self.catalogue = Catalogue(self.root / "data/dfsorter.db")
        self.refresh_source_roots()
        for kind, root in self.source_roots.items():
            self.catalogue.convert_source_root(kind, root)
        self.notifications = Notifications(self, store=self.catalogue)
        self.load_game_registry()
        self.tips = TipLibrary(self.root / "configs/tips", language=active_language())
        self.registry.errors.extend(self.tips.errors)
        self.update_config_notification()
        self.settings_path = self.root / "data/settings.yaml"
        self.settings, settings_error = (
            read_settings(self.settings_path) if settings_state is None else settings_state
        )
        if settings_error is not None:
            self.registry.errors.append(translate("ui", "Settings: {settings_error}").format(settings_error=settings_error))
        if "playback_volume" in self.settings:
            stored_volume = self.settings["playback_volume"]
            normalized_volume = playback_volume(self.settings)
            if type(stored_volume) is not int or stored_volume != normalized_volume:
                self.settings["playback_volume"] = normalized_volume
                self.save_settings()
        application = QApplication.instance()
        opening_clips = self.catalogue.clips()
        self.opening_clip_ids = {clip["clip_id"] for clip in opening_clips}
        self.game_palette = game_palette(opening_clips)
        self._welcome_pending = (
            choose_first_run
            and not self.opening_clip_ids
            and not source_override()
            and not valid_mode(self.settings.get("interface_mode"))
        )
        tour_keys = ("tour_lite_seen", "tour_full_seen", "tour_editing_seen")
        if self._welcome_pending:
            self.settings["interface_mode"] = "lite"
            self.settings.setdefault("theme", "dark")
            for key in tour_keys:
                self.settings.setdefault(key, False)
            self.save_settings()
        elif any(key not in self.settings for key in tour_keys):
            for key in tour_keys:
                self.settings.setdefault(key, True)
            self.save_settings()
        if self.settings.get("theme") not in {"system", "light", "dark"}:
            self.settings["theme"] = "light"
        self.lite = is_lite(self.settings)
        self._full_tour_pending = (
            not self.lite and not self._welcome_pending and not source_override()
            and self.settings.get("tour_full_seen") is False
        )
        self._editing_tour_pending = False
        if not self.lite or application.property("appearanceMode") is None:
            apply_theme(application, self.settings["theme"])
        if self.lite:
            apply_lite_theme(self, application, self.settings["theme"])
        self.interface_pages = LITE_PAGES if self.lite else FULL_PAGES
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
        self.picture_worker = PictureWorker(self.catalogue, self)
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
        _, icon_path, title = app_identity(lite=self.lite)
        self.setWindowTitle(title)
        self.setWindowIcon(QIcon(str(icon_path)))
        self.resize(1400, 918)
        central, outer = page()
        self.central = central
        self.setCentralWidget(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.navigation_strip = QWidget()
        self.navigation_strip.setObjectName("navigationStrip")
        navigation = QHBoxLayout(self.navigation_strip)
        navigation.setContentsMargins(
            SIZES["lite_workspace_inset" if self.lite else "panel_padding"], 0, 4, 0
        )
        if self.lite:
            self.navigation_strip.setMinimumHeight(SIZES["lite_nav"])
        navigation.setSpacing(0)
        self.nav = {}
        nav_labels = {
            "Home": translate("ui", "Home"),
            "Browse": translate("ui", "Browse"),
            "Session": translate("ui", "Review Queue"),
            "Editing": translate("ui", "Editing"),
            "Export": translate("ui", "Export"),
            "Config": translate("ui", "Games"),
        }
        for name in self.interface_pages:
            def navigate(checked=False, name=name):
                self.navigate_panel(name)

            if not self.lite and name in {"Session", "Editing"}:
                if name == "Editing":
                    self.review_nav_separator = QLabel("›")
                    self.review_nav_separator.setObjectName("reviewNavSeparator")
                    self.review_nav_separator.setAlignment(Qt.AlignmentFlag.AlignCenter)
                    self.review_nav_separator.setFixedWidth(10)
                    navigation.addWidget(self.review_nav_separator)
                self.nav[name] = NavigationTab(
                    nav_labels[name], navigate, show_progress=name == "Session"
                )
            else:
                self.nav[name] = button(nav_labels[name], navigate)
            self.nav[name].setObjectName("navigation")
            self.nav[name].setCheckable(True)
            self.nav[name].setFocusPolicy(Qt.FocusPolicy.NoFocus)
            if self.lite:
                if name == "Config":
                    self.nav[name].setToolTip(translate(
                        "ui", "Every game DFSorter recognizes. Built-in games are edited in Full mode."
                    ))
                navigation.addWidget(self.nav[name], 0, Qt.AlignmentFlag.AlignVCenter)
                navigation.addSpacing(3)
            else:
                navigation.addWidget(self.nav[name])
        if not self.lite:
            self.update_review_navigation(0, 0)
        navigation.addStretch()
        navigation.addSpacing(4)
        mode_switch_host = self.build_interface_mode_switch()
        navigation.addWidget(
            mode_switch_host, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        # The host reserves half the dot width inside the gap after the frame.
        navigation.addSpacing(12 - self.interface_mode_pending_dot.width() // 2)
        self.undo_button = tool("undo-2", translate("ui", "Undo") + " · Ctrl+Z", lambda: self.undo(False))
        self.redo_button = tool("redo-2", translate("ui", "Redo") + " · Ctrl+Shift+Z", lambda: self.undo(True))
        set_icon(self.undo_button, "undo-2", y_offset=-2)
        set_icon(self.redo_button, "redo-2", y_offset=-2)
        self.undo_button.setProperty("navUtilityStyle", "ghost")
        self.redo_button.setProperty("navUtilityStyle", "ghost")
        self.update_history_controls()
        navigation.addWidget(self.undo_button, 0, Qt.AlignmentFlag.AlignVCenter)
        navigation.addSpacing(4)
        navigation.addWidget(self.redo_button, 0, Qt.AlignmentFlag.AlignVCenter)
        navigation.addSpacing(16)
        self.notifications_button = NotificationButton(self.notifications, self.navigation_strip)
        navigation.addWidget(self.notifications_button, 0, Qt.AlignmentFlag.AlignVCenter)
        navigation.addSpacing(8)
        self.activities_button = tool("list-todo", translate("ui", "Output Jobs"), lambda: None)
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
        self.theme_button = tool("moon", translate("ui", "Switch to dark mode"), self.toggle_theme)
        self.theme_button.setProperty("navUtility", True)
        self.theme_button.setProperty("navUtilityStyle", "ghost")
        navigation.addWidget(self.theme_button, 0, Qt.AlignmentFlag.AlignVCenter)
        navigation.addSpacing(4)
        self.settings_button = tool("settings", translate("ui", "Settings and actions"), lambda: None)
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
        self.splitter.setHandleWidth(SIZES["panel_gap"])
        self.panel_ground = PanelGround()
        workspace_layout = QVBoxLayout(self.panel_ground)
        gap = SIZES["panel_gap"]
        side = SIZES["lite_workspace_inset"] if self.lite else gap
        workspace_layout.setContentsMargins(side, gap, side, gap)
        workspace_layout.setSpacing(0)
        workspace_layout.addWidget(self.splitter)
        outer.addWidget(self.panel_ground, 1)
        self.clip_library.build()
        self.library_strip = PanelHeader(translate("ui", "Library"), glyph="library")
        self.library_panel = PanelFrame(self.left, header=self.library_strip)
        self.editing_page.build_header()
        self.splitter.addWidget(self.library_panel)
        self.center_column = QWidget()
        self.center_column.setObjectName("workspaceCenter")
        center_layout = QVBoxLayout(self.center_column)
        center_layout.setContentsMargins(0, 0, 0, 0)
        center_layout.setSpacing(0)
        self.center = CurrentPageStack()
        self.center.setObjectName("workspacePages")
        center_layout.addWidget(self.center, 1)
        self.content_panel = WorkAreaFrame(self.center_column)
        self.splitter.addWidget(self.content_panel)
        self.pages = {}
        self.build_pages()
        self.work_area_frames = (self.content_panel, self.browse.preview_panel, self.browse.clip_panel)
        if self.lite:
            self.work_area_frames += (self.browse.share_panel,)
        self.panel_ground.track_work_area(self.work_area_frames)
        self.work_glass_timer = QTimer(self)
        self.work_glass_timer.setSingleShot(True)
        self.work_glass_timer.timeout.connect(self.refresh_work_glass)
        self.panel_ground.track(self.library_panel, self.content_panel,
                                self.browse.preview_panel, self.browse.clip_panel)
        if self.lite:
            self.panel_ground.track(self.browse.share_panel)
        QApplication.instance().focusChanged.connect(self.update_panel_focus)
        self.game_config_watcher = GameConfigWatcher(self.root / "configs/games", self)
        self.game_config_watcher.checked.connect(self.check_external_game_configs)
        self.playback_keys = PlaybackKeys(self)
        self.page_lifecycle = {
            "Browse": self.browse, "Editing": self.editing_page,
            "Export": self.workspace, "Config": self.config_editor,
        }
        self.page_lifecycle = {
            name: controller for name, controller in self.page_lifecycle.items()
            if name in self.interface_pages
        }
        self.share_controller.build_spinner()
        self.activities.changed.connect(self.update_share_controls)
        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 1)
        if not self.lite:
            self.splitter.setSizes([420, 980])
        self.editing_page.build_command_area(center_layout)
        self.page_transitions = PageTransitions(self)
        self.transition_generation = 0
        self.prepared_reveal_generation = 0
        self.prepared_reveal_attempt = 0
        self.transition_pending = False
        self.transition_scope = "page"
        self.transition_cover = WorkAreaCover(central, self.panel_ground)
        self.transition_cover.setObjectName("pageLoading")
        cover_layout = QVBoxLayout(self.transition_cover)
        cover_layout.addStretch()
        self.transition_image = QLabel(self.transition_cover)
        self.transition_image.setScaledContents(True)
        self.transition_image.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.transition_image.hide()
        self.loading_label = QLabel(translate("ui", "Loading…"))
        self.loading_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        role(self.loading_label, "secondary")
        cover_layout.addWidget(self.loading_label)
        cover_layout.addStretch()
        self.transition_cover.hide()
        self.loading_indicator_timer = QTimer(self)
        self.loading_indicator_timer.setSingleShot(True)
        self.loading_indicator_timer.setInterval(1000)
        self.loading_indicator_timer.timeout.connect(self.loading_label.show)
        self.command_cover = WorkAreaCover(self.command_area, self.panel_ground)
        self.command_cover.setObjectName("commandCover")
        self.command_cover.hide()
        for player in (self.player, self.export_player, self.browse.player):
            player.loading_started.connect(lambda player=player: self.player_loading(player))
            player.preview_render_ready.connect(
                lambda player=player: self.player_render_ready(player)
            )
            player.loading_finished.connect(lambda player=player: self.player_ready(player))
        self.build_settings_menu()
        self.welcome_requested.connect(self.show_welcome)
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
        self.player.loading_finished.connect(self.schedule_editing_tour)
        self.preload_timer = QTimer(self)
        self.preload_timer.setSingleShot(True)
        self.preload_timer.setInterval(150)
        self.preload_timer.timeout.connect(self.prepare_inactive_clips)
        self.refresh_references()
        self.panel("Home")
        # Browse removes the frame inset. Reserve it in the splitter minimum on every page.
        self.center.ensurePolished()
        margins = self.content_panel.layout().contentsMargins()
        self.content_panel.setMinimumWidth(
            self.center.minimumSizeHint().width() + margins.left() + margins.right()
        )
        self.clip_library.update_minimum_width()
        self.splitter.setChildrenCollapsible(False)
        self._lite_layout_pending = self.lite
        self.reset_layout()
        if self.lite:
            refresh_icons(self)
        for glyph in self.findChildren(QLabel):
            refresh_heading_icon(glyph)
        self.schedule_preload()
        self.restore_export_jobs()
        QTimer.singleShot(0, self.rescan)
        if installed_release():
            QTimer.singleShot(0, lambda: self.check_for_updates(quiet=True))

    def show_welcome(self):
        if self.isVisible() and not self.close_requested:
            WelcomeOverlay(self, self.start_lite_tour)

    def start_lite_tour(self):
        tour = TourOverlay(self, lite_tour_steps(self), mode="lite", end_page="Home")
        tour.start()
        return tour

    def onboarding_open(self):
        return any(widget.isVisible() for overlay in (WelcomeOverlay, TourOverlay)
                   for widget in self.findChildren(overlay))

    def start_guided_tour(self):
        if self.lite:
            return self.start_lite_tour()
        if self.current_panel == "Editing":
            return self.start_editing_tour()
        return self.start_full_tour()

    def start_full_tour(self):
        return self.start_full_mode_tour(full_tour_steps, "full", "Home")

    def start_editing_tour(self):
        return self.start_full_mode_tour(editing_tour_steps, "editing", "Editing")

    def start_full_mode_tour(self, steps, mode, end_page):
        if self.lite or self.close_requested or not self.isVisible() or self.onboarding_open():
            return None
        tour = TourOverlay(self, steps(self), mode=mode, end_page=end_page)
        tour.start()
        return tour

    def schedule_editing_tour(self):
        if self._editing_tour_pending:
            QTimer.singleShot(0, self, self.maybe_start_editing_tour)

    def maybe_start_editing_tour(self):
        if not self._editing_tour_pending or self.current_panel != "Editing":
            return
        clip = self.player.loaded_clip
        if (
            clip is None or clip["clip_id"] != self.current_id or self.player.awaiting_frame
            or self.player.media.mediaStatus() != QMediaPlayer.MediaStatus.LoadedMedia
        ):
            return
        self._editing_tour_pending = False
        if self.settings.get("tour_editing_seen") is False:
            self.start_editing_tour()

    def showEvent(self, event):
        super().showEvent(event)
        apply_caption_colors(self, widget_colors(self))
        if getattr(self, "_lite_layout_pending", False):
            QTimer.singleShot(0, self.apply_lite_splitter_default)

        if self._welcome_pending:
            self._welcome_pending = False
            QTimer.singleShot(0, self, self.welcome_requested.emit)
        if self._full_tour_pending:
            self._full_tour_pending = False
            QTimer.singleShot(0, self, self.start_full_tour)

    def build_interface_mode_switch(self):
        host = QWidget()
        host.setObjectName("interfaceModeSwitchHost")
        overlay = QGridLayout(host)
        overlay.setContentsMargins(0, 0, 0, 0)
        self.interface_mode_pending_dot = QWidget()
        self.interface_mode_pending_dot.setFixedSize(6, 6)
        self.interface_mode_pending_dot.setProperty("scanStatusDot", "warning")
        self.interface_mode_pending_dot.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        dot_radius = self.interface_mode_pending_dot.width() // 2
        frame_row = QHBoxLayout()
        frame_row.setContentsMargins(0, dot_radius, dot_radius, dot_radius)
        overlay.addLayout(frame_row, 0, 0)

        self.interface_mode_switch = QFrame()
        self.interface_mode_switch.setObjectName("interfaceModeSwitch")
        self.interface_mode_switch.setFixedHeight(28)
        self.interface_mode_switch.setAccessibleName(
            translate("ui", "Interface mode · Lite shows Home, Browse and Games only.")
        )
        frame_row.addWidget(self.interface_mode_switch)
        row = QHBoxLayout(self.interface_mode_switch)
        # The stylesheet border already insets the frame's contents by 1 px.
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        divider = QWidget()
        divider.setObjectName("interfaceModeDivider")
        divider.setFixedWidth(1)
        self.interface_mode_buttons = {}
        for mode in ("full", "lite"):
            segment = button(
                mode.title(), lambda checked=False, mode=mode: self.select_interface_mode(mode)
            )
            segment.setObjectName(f"interfaceMode{mode.title()}")
            segment.setMinimumWidth(52)
            # Tab focus only, so a mouse click leaves no focus underline.
            segment.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            segment.setCheckable(True)
            row.addWidget(segment, 1)
            self.interface_mode_buttons[mode] = segment
        row.insertWidget(1, divider)
        overlay.addWidget(
            self.interface_mode_pending_dot, 0, 0,
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight,
        )
        self.interface_mode_pending_dot.raise_()
        self.interface_mode_switch.setEnabled(not source_override())
        self.refresh_interface_mode_switch()
        return host

    def select_interface_mode(self, mode):
        if mode == self.saved_interface_mode():
            self.interface_mode_buttons[mode].setChecked(True)
        else:
            self.set_interface_mode(mode, self)

    def saved_interface_mode(self):
        return valid_mode(self.settings.get("interface_mode")) or "full"

    def refresh_interface_mode_switch(self):
        running_mode = "lite" if self.lite else "full"
        overridden = not self.interface_mode_switch.isEnabled()
        mode = running_mode if overridden else self.saved_interface_mode()
        pending = mode != running_mode
        self.interface_mode_pending_dot.setVisible(pending)
        prefix = translate("ui", "{value} after restart").format(value=mode.title()) if pending else translate("ui", "Interface mode")
        tooltip = (
            translate("ui", "Set by DFSORTER_INTERFACE for this source run.")
            if overridden else translate("ui", "{prefix} · Lite shows Home, Browse and Games only.").format(prefix=prefix)
        )
        self.interface_mode_switch.setToolTip(tooltip)
        for value, segment in self.interface_mode_buttons.items():
            selected = value == mode
            segment.setChecked(selected)
            segment_font = font("md", "semibold" if selected else "medium")
            # Display in caps; the source strings stay "Full" / "Lite" for translation.
            segment_font.setCapitalization(QFont.Capitalization.AllUppercase)
            segment_font.setLetterSpacing(QFont.SpacingType.PercentageSpacing, 106)
            segment.setFont(segment_font)
            segment.setToolTip(tooltip)
        # Size both segments from the semibold label so they match and keep
        # their width when the selection moves.
        width_font = font("md", "semibold")
        width_font.setCapitalization(QFont.Capitalization.AllUppercase)
        width_font.setLetterSpacing(QFont.SpacingType.PercentageSpacing, 106)
        metrics = QFontMetrics(width_font)
        width = max(
            52,
            *(metrics.horizontalAdvance(segment.text()) + 2 * 12 + 2
              for segment in self.interface_mode_buttons.values()),
        )
        for segment in self.interface_mode_buttons.values():
            segment.setFixedWidth(width)

    def set_interface_mode(self, mode, parent):
        self.settings["interface_mode"] = mode
        self.save_settings()
        if parent is self:
            self.refresh_interface_mode_switch()
        if (mode == "lite") == self.lite:
            return
        self.prompt_restart(translate("ui", "The interface will change after DFSorter restarts."), parent)

    def prompt_restart(self, message, parent):
        prompt = QMessageBox(parent)
        prompt.setWindowTitle(translate("ui", "Restart DFSorter"))
        prompt.setText(message)
        restart = prompt.addButton(translate("ui", "Restart now"), QMessageBox.ButtonRole.AcceptRole)
        later = prompt.addButton(translate("ui", "Later"), QMessageBox.ButtonRole.RejectRole)
        prompt.setDefaultButton(later)
        prompt.exec()
        if prompt.clickedButton() is restart:
            QTimer.singleShot(0, self.request_restart)

    def request_restart(self):
        self.restart_requested = True
        if not self.close() and not self.close_requested:
            self.restart_requested = False

    def build_pages(self):
        self.page_strips = {}
        strip_titles = {
            "Home": translate("ui", "Capture folders"),
            "Session": translate("ui", "No review in progress"),
            "Editing": translate("ui", "Editing"),
            "Export": translate("ui", "Export"),
            "Config": translate("ui", "Games"),
        }
        strip_glyphs = {
            "Home": "folders",
            "Session": "list-todo",
            "Editing": "pencil",
            "Export": "package",
            "Config": "id-card" if self.lite else "gamepad-2",
        }
        for name in FULL_PAGES:
            if self.lite and name == "Session":
                continue
            widget, layout = page()
            self.pages[name] = (widget, layout)
            if name in self.interface_pages:
                self.center.addWidget(widget)
                if name != "Browse":
                    self.page_strips[name] = PanelHeader(
                        translate("ui", "Game identity") if self.lite and name == "Config" else strip_titles.get(name, name),
                        self.content_panel,
                        glyph=strip_glyphs[name],
                    )
                    self.page_strips[name].hide()
            else:
                # Shared controllers still reference these widgets, which stay off the stack.
                widget.setParent(self.center)
                widget.hide()
        self.browse = BrowsePage(self)
        browse_content, browse_layout = self.pages["Browse"]
        browse_content.setObjectName("browsePageContent")
        browse_layout.setContentsMargins(0, 0, 0, 0)
        browse_layout.addWidget(self.browse)
        self.folder_controller.build_home()
        if not self.lite:
            self.session_page.build()
        self.editing_page.build()
        self.workspace = ProjectWorkspace(self, self.pages["Export"][1])
        self.export_project = self.workspace.selector
        self.export_player = self.workspace.player
        self.export_button = self.workspace.export_button
        self.config_editor = ConfigEditor(self)
        self.pages["Config"][1].addWidget(self.config_editor)
        self.config_editor.sidebar_header.setParent(self.library_panel)
        self.config_editor.sidebar_header.hide()
        self.left.layout().insertWidget(2, self.config_editor.sidebar_search)
        self.config_editor.sidebar_search.hide()
        self.left_layout.addWidget(self.config_editor.sidebar, 1)
        self.config_editor.sidebar.hide()

    def update_panel_focus(self, _previous, current):
        for panel in self.panel_ground.panels:
            panel.set_active(panel.framed and panel.isVisible() and current is not None
                             and (panel is current or panel.isAncestorOf(current)))

    def update_library_panel_count(self):
        count = self.library.count()
        label = translate("ui", "{count} clip") if count == 1 else translate("ui", "{count} clips")
        self.library_strip.summary.setText(label.format(count=count))

    def make_library_filter_buttons(self):
        return self.clip_library.make_library_filter_buttons()

    def library_filter_buttons(self, panel):
        return self.clip_library.library_filter_buttons(panel)

    def build_settings_menu(self):
        self.settings_menu = QMenu(self)
        self.browse_write_actions = []
        start_menu_actions = []
        if app_paths.portable_release():
            start_menu_actions.append((
                translate("ui", "Create Start menu shortcut"),
                self.create_start_menu_shortcut,
                None,
            ))
        actions = [
            (translate("ui", "Settings…"), self.open_settings, None),
            (translate("ui", "Check for updates…"), self.check_for_updates, None),
            *start_menu_actions,
            (translate("ui", "Capture folders…"), lambda: self.panel("Home"), None),
            *([] if self.lite else [
                None,
                (translate("ui", "Reset clip metadata…"), self.reset_metadata, None),
                (translate("ui", "Edit tag…"), self.edit_tag, None),
            ]),
            None,
            (translate("ui", "Delete marked clips…") if self.lite else translate("ui", "Delete discarded originals…"), self.delete_rejected, None),
            (translate("ui", "Manage unavailable clips…"), self.manage_unavailable_clips, None),
            (translate("ui", "Guided tour"), self.start_guided_tour, None),
            (translate("ui", "Reset window and panes"), self.reset_layout, None),
            None,
            (translate("ui", "Exit"), self.close, "Ctrl+Q"),
        ]
        for entry in actions:
            if entry is None:
                self.settings_menu.addSeparator()
                continue
            name, callback, shortcut = entry
            action = QAction(name, self)
            action.triggered.connect(callback)
            if not self.lite and callback in {self.reset_metadata, self.edit_tag, self.delete_rejected}:
                self.browse_write_actions.append(action)
            if shortcut:
                action.setShortcut(shortcut)
            self.addAction(action)
            self.settings_menu.addAction(action)
        for name, callback, shortcut in [
            (translate("ui", "Undo"), lambda: self.undo(False), "Ctrl+Z"),
            (translate("ui", "Redo"), lambda: self.undo(True), "Ctrl+Shift+Z"),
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
        self.notifications.report(f"error:{message}", str(message))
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
            self.refresh_interface_mode_switch()
        dialog.deleteLater()

    def create_start_menu_shortcut(self):
        from . import start_menu

        title = translate("ui", "Create Start menu shortcut")
        try:
            path = start_menu.shortcut_path()
            target = Path(sys.executable).resolve()
            existing = start_menu.read_target(path)
            if existing is not None and (
                os.path.normcase(str(existing.resolve())) != os.path.normcase(str(target))
            ):
                message = translate(
                    "ui",
                    "The Start menu shortcut DFSuite › DFSorter opens another DFSorter folder:\n"
                    "{path}\n\nReplace it with a shortcut to this copy?",
                ).format(path=existing)
                if not self.confirm(message):
                    return
            start_menu.write_shortcut(
                path, target, app_paths.ROOT,
                app_paths.resource_path("resources/mascot/dfsorter.ico"), "DFSorter.Desktop",
            )
            start_menu.remove_misplaced_shortcut(target)
        except OSError as error:
            message = translate("ui", "Could not create the Start menu shortcut.\n\n{error}")
            QMessageBox.warning(self, title, message.format(error=error))
            return
        QMessageBox.information(
            self, title, translate("ui", "Start menu shortcut created: DFSuite › DFSorter."),
        )

    def check_for_updates(self, *, quiet=False):
        if not hasattr(self, "update_controller"):
            self.update_controller = UpdateController(self)
        self.update_controller.check(quiet=quiet)

    def update_theme_button(self):
        scheme = resolved_scheme(QApplication.instance(), self.settings.get("theme", "light"))
        target = "dark" if scheme == "light" else "light"
        icon_name = "moon" if target == "dark" else "sun"
        label = (
            translate("ui", "Switch to dark mode") if target == "dark" else translate("ui", "Switch to light mode")
        )
        set_icon(self.theme_button, icon_name, y_offset=-2)
        self.theme_button.setToolTip(label)
        self.theme_button.setAccessibleName(label)

    def toggle_theme(self):
        scheme = resolved_scheme(QApplication.instance(), self.settings.get("theme", "light"))
        self.set_theme("dark" if scheme == "light" else "light")

    @property
    def work_glass_clip_id(self):
        if self.current_panel == "Browse":
            return self.browse_id
        if self.current_panel == "Editing":
            clip = self.player.loaded_clip
            return clip["clip_id"] if clip else None
        if self.current_panel == "Export":
            return self.selected_id(self.library)
        return None

    def queue_work_glass(self):
        if self.panel_ground.glass_enabled and "work_glass_hue_cap" in widget_colors(self):
            self.work_glass_timer.start(0)

    def refresh_work_glass(self):
        if "work_glass_hue_cap" not in widget_colors(self):
            self.panel_ground.set_glass_source(None, None, None)
            return
        if not self.panel_ground.glass_enabled:
            return
        clip_id = self.work_glass_clip_id
        clip = self.catalogue.clip(clip_id) if clip_id else None
        if clip is None:
            key, image = None, None
        else:
            media = self.media_info.get(clip["source_path"], {})
            source = {**clip, "hdr": media.get("hdr"), "duration": media.get("duration") or clip.get("duration")}
            key, image = self.thumbnails.request(source)
        self.panel_ground.set_glass_source(clip_id, key, image)
        self.transition_cover.update()
        self.command_cover.update()

    def set_theme(self, mode, *, persist=True):
        if mode not in {"system", "light", "dark"}:
            raise ValueError(f"Unknown theme: {mode}")
        self.settings["theme"] = mode
        if persist:
            self.save_settings()
        if self.lite:
            apply_lite_theme(self, QApplication.instance(), mode)
        else:
            apply_theme(QApplication.instance(), mode)
        self.refresh_work_glass()
        refresh_icons(self)
        if self.share_spinner.isActive():
            self.advance_share_spinner()
        self.update_share_controls()
        for glyph in self.findChildren(QLabel):
            refresh_heading_icon(glyph)
        self.range_warning_icon.setPixmap(
            icon("triangle-alert", widget_colors(self)["status_danger"], size=12).pixmap(12, 12)
        )
        self.editing_tip.refresh_theme()
        self.atomic_edit_notice.refresh_theme()
        self.update_theme_button()
        self.refresh_references()
        self.clip_library.update_minimum_width()
        self.refresh_title_presentation()
        self.config_editor.refresh_theme()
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
            QMessageBox.question(self, translate("ui", "Confirm catalog operation"), message)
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

    def editing_history(self, clip_id=None):
        return self.editing_page.editing_history(clip_id)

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
        if self.lite:
            return False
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
        page = self.page_lifecycle.get(name)
        if page is None:
            return None, None
        expected = getattr(page, "expected_entry_clip", None) or getattr(page, "expected_clip", None)
        return expected() if expected else None, getattr(page, "player", None)

    def cancel_pending_navigation(self):
        if self.pending_page is None:
            return
        self.pending_page_generation += 1
        self.pending_page = None
        active_control = self.nav.get(self.current_panel)
        for control in self.nav.values():
            control.setChecked(control is active_control)

    def navigate_panel(self, name):
        if name not in self.interface_pages:
            return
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
        if name not in self.interface_pages:
            return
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
            self.error(translate("ui", "Start a review before entering Editing"))
            return
        self._navigating = True
        if stamp != self.reference_stamp:
            self.source_stats.clear()
        for player in (self.player, self.export_player, self.browse.player):
            if player.loaded_clip is not None:
                self.source_stats.pop(player.loaded_clip["source_path"], None)
        self.cancel_prepared_video_reveal()
        target_clip = self.call_page_hook(name, "expected_clip")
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
        self.panel_ground.glass_enabled = name in {"Browse", "Editing", "Export"}
        active_filters = self.library_filter_buttons(name)
        self.clip_filter, self.game_filter = active_filters[:2]
        self.project_filter = None if self.lite else active_filters[2]
        for controls in (self.shared_filter_buttons, self.browse_filter_buttons):
            for control in controls:
                control.setVisible(controls is active_filters)
        if not self.lite:
            self.captured_filter.setVisible(name == "Session")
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
        self.content_panel.set_framed(name != "Browse")
        self.content_panel.set_header(self.page_strips.get(name))
        self.library_panel.set_header(
            {"Config": self.config_editor.sidebar_header, "Editing": self.session_header}.get(
                name, self.library_strip
            )
        )
        self.center.setCurrentWidget(self.pages[name][0])
        self.update_panel_focus(None, QApplication.focusWidget())
        self.panel_ground.update()
        if changing_panel:
            # Clearing the player changes Browse's layout; do it after the page is hidden.
            self.call_page_hook(previous, "leave", name)
        for destination, control in self.nav.items():
            control.setChecked(destination == name)
        self.editing_page.update_visibility(name == "Editing")
        self.search.setVisible(name not in {"Browse", "Editing", "Export", "Config"})
        self.filters.setVisible(name not in {"Editing", "Export", "Config"})
        self.browse_filters.setVisible(name == "Browse")
        if self.lite and name != "Browse":
            self.browse_deletion_footer.hide()
        self.library_toolbar.setVisible(name not in {"Editing", "Export", "Config"})
        self.workspace.controls.setVisible(name == "Export")
        self.workspace.list_footer.setVisible(name == "Export")
        self.update_collection_controls()
        self.update_library_bottom_padding()
        self.library.setVisible(name != "Config")
        self.library_error.setVisible(name != "Config" and bool(self.library_error.text()))
        self.config_editor.sidebar_search.setVisible(name == "Config")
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
        self.queue_work_glass()
        self.page_transitions.reveal_ready_player(name, ready_player)
        self.queue_page_reveal()
        self.schedule_preload()
        self._navigating = False
        self._panel_initialized = True
        if changing_panel:
            self._editing_tour_pending = (
                name == "Editing" and self.settings.get("tour_editing_seen") is False
                and not self.onboarding_open()
            )
            self.schedule_editing_tour()
            self.panel_changed.emit()

    def refresh_references(self):
        return self.clip_library.refresh_references()

    def game_prefix_color(self, game):
        token = self.game_palette.get(game)
        return widget_colors(self)[token] if token else None

    def update_folder_size_row(self, item, data):
        return self.folder_controller.update_folder_size_row(item, data)

    def request_folder_sizes(self, folders=None, *, force=False):
        return self.folder_controller.request_folder_sizes(folders, force=force)

    def refresh_session_status(self, clips=None):
        if self.lite:
            return
        return self.editing_page.refresh_session_status(clips)

    def update_review_navigation(self, processed, total):
        queue = self.nav["Session"]
        editing = self.nav["Editing"]
        queue.set_progress(processed / total if total else 0.0)
        self.review_nav_separator.setEnabled(bool(total))
        editing.setEnabled(bool(total))
        if total:
            progress = translate("ui", "{processed} of {total} reviewed").format(
                processed=processed, total=total
            )
            queue.setToolTip(progress)
            editing.set_count(f"{processed}/{total}")
            editing.setAccessibleDescription(progress)
            editing.setToolTip("")
        else:
            queue.setToolTip("")
            editing.set_count("—")
            editing.setAccessibleDescription(
                translate("ui", "No review in progress", "Editing tab accessible description")
            )
            editing.setToolTip(translate("ui", "Create a review queue first"))

    def update_session_queue(self, clips=None):
        return self.session_page.update_session_queue(clips)

    def refresh_session_games(self, clips=None):
        if self.lite:
            return
        return self.session_page.refresh_session_games(clips)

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
        if clip_id == self.work_glass_clip_id:
            self.queue_work_glass()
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

    def update_library_bottom_padding(self):
        return self.clip_library.update_library_bottom_padding()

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
        return getattr(self.page_lifecycle.get(self.current_panel), "player", self.player)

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

    @editing_action
    def set_lite_fields(self, clip_id, **patch):
        return self.clip_actions.set_lite_fields(clip_id, patch)

    def undo(self, redo=False):
        return self.clip_actions.undo(redo)

    def background(self, function, done, label=None, *, quiet=False):
        if label is None:
            label = translate("ui", "Working…")
        if self.close_requested:
            return
        if self.worker is not None or self.activities.busy():
            self.error(translate("ui", "Wait for the current operation to finish"))
            return
        self.worker = Worker(function)
        results = []
        if quiet:
            self.worker.succeeded.connect(results.append)

            def failed_quietly(message):
                if not self.close_requested:
                    self.folder_controller.report_scan_problem(message)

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
                        self.folder_controller.report_scan_problem(str(error))

            self.worker.finished.connect(finished_quietly)
            self.worker.start()
            return
        progress = QProgressDialog(label, translate("ui", "Cancel"), 0, 0, self)
        progress.setWindowModality(Qt.WindowModality.ApplicationModal)
        progress.setMinimumDuration(0)
        progress.setAutoClose(False)
        progress.setAutoReset(False)

        def cancel():
            self.worker.cancelled.set()
            progress.setLabelText(translate("ui", "Canceling… Please wait."))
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

    def refresh_source_roots(self):
        self.source_roots = detect_source_roots()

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
        if hasattr(self, "page_transitions"):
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

    def load_game_registry(self, *, promoting_game=None):
        directory = self.root / "configs/games"
        # Changes made during loading must still differ from the loaded snapshot on the next check.
        self.game_config_snapshot = game_file_snapshot(directory)
        with self.catalogue.connection() as database:
            database.execute("BEGIN IMMEDIATE")

            def read_registry():
                return Registry(
                    directory, learned=self.catalogue.games(database=database),
                    overlays=self.catalogue.game_overlays(database=database),
                )

            registry = read_registry()
            has_file_errors = registry.has_file_errors
            folds = dict(registry.folds)
            if promoting_game:
                learned_id, name = promoting_game
                game = registry.games.get(name)
                if game is not None and game.source == "config":
                    folds[learned_id] = name
            if folds:
                for learned_id, name in folds.items():
                    self.catalogue.fold_into_config(learned_id, name, database=database)
                registry = read_registry()
            if not (has_file_errors or registry.has_file_errors):
                if self.catalogue.restore_orphan_games(registry, database=database):
                    registry = read_registry()
        self.registry = registry
        write_validation_report(self.registry, directory, directory.parent / "validation-report.txt")
        self.external_game_configs_pending = False
        self.update_config_notification()

    def update_config_notification(self):
        if self.registry.errors:
            self.notifications.report(
                "config", translate("ui", "Configuration errors — see Games"),
                "\n".join(self.registry.errors),
            )
        else:
            self.notifications.resolve("config")

    def check_external_game_configs(self, snapshot=None):
        editor = self.config_editor
        if snapshot is None:
            snapshot = game_file_snapshot(editor.directory)
        if snapshot == self.game_config_snapshot:
            if self.external_game_configs_pending:
                self.external_game_configs_pending = False
                editor.show_external_change_notice(False)
            return False
        if editor.dirty:
            self.external_game_configs_pending = True
            editor.show_external_change_notice(True)
            return False
        self.reload_configs()
        if self.current_panel == "Config":
            editor.refresh_after_external_reload()
        else:
            editor.files_loaded = False
        return True

    def reload_configs(self, *, saved_source=None, promoting_game=None):
        previous = self.game_config_snapshot
        if saved_source is not None:
            # A successful in-app write already belongs to this file's history.
            previous = previous | {saved_source.path.name: saved_source.digest}
        self.load_game_registry(promoting_game=promoting_game)
        changed = {name for name, _ in previous.items() ^ self.game_config_snapshot.items()}
        self.config_editor.reset_game_histories(changed)
        self.config_editor.disk_updates.update(changed)
        self.clip_actions.refresh_after_config_reload()
        if changed and self.current_panel == "Config":
            self.update_history_controls()

    def reset_layout(self):
        self.showNormal()
        self.resize(1400, 918)
        if self.lite:
            self._lite_layout_pending = True
            QTimer.singleShot(0, self.apply_lite_splitter_default)
        else:
            self.central.layout().activate()
            self.panel_ground.layout().activate()
            width = self.splitter.contentsRect().width() - self.splitter.handleWidth()
            library = max(420, self.clip_library.single_line_width)
            self.splitter.setSizes([library, width - library])

    def apply_lite_splitter_default(self):
        if not self._lite_layout_pending or not self.isVisible():
            return
        self.central.layout().activate()
        self.panel_ground.layout().activate()
        width = self.splitter.contentsRect().width() - self.splitter.handleWidth()
        library = round(width * 0.37)
        self.splitter.setSizes([library, width - library])
        self._lite_layout_pending = False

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
                    self, translate("ui", "Exit while output jobs are active?"),
                    translate("ui", "Output jobs are queued or running. Exit and cancel them?"),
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
                self.notifications.message(translate("ui", "Closing after output jobs stop…"))
                event.ignore()
                return
        if self.worker:
            self.close_requested = True
            self.scan_timer.stop()
            self.scan_retry_timer.stop()
            self.worker.cancelled.set()
            self.notifications.message(translate("ui", "Closing after the current operation stops…"))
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
        self.game_config_watcher.timer.stop()
        self.atomic_edit = None
        if getattr(self, "settings_dialog", None) is not None:
            self.save_settings()
            self.settings_dialog.reject()
        self.thumbnails.close()
        self.picture_worker.close()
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


def restart_command():
    """Relaunch the way this process started: the frozen exe, launch.pyw, -m or a script."""
    if getattr(sys, "frozen", False):
        return [sys.executable]
    return [sys.executable, *sys.orig_argv[1:]]


def main():
    from logging.handlers import RotatingFileHandler

    import PySide6

    (ROOT / "data").mkdir(exist_ok=True)
    instance_lock = QLockFile(str(ROOT / "data/dfsorter.lock"))
    instance_lock.setStaleLockTime(0)
    if not instance_lock.tryLock(0):
        return 0
    logging.basicConfig(
        level=logging.INFO,
        handlers=[
            RotatingFileHandler(
                ROOT / "data/dfsorter.log", maxBytes=1_000_000, backupCount=2, encoding="utf-8"
            )
        ],
    )
    config_notices = prepare_game_configs()
    prepare_tip_configs()
    prepare_agent_guide()
    QCoreApplication.addLibraryPath(str(Path(PySide6.__file__).parent / "plugins"))
    app_id, icon_path, _ = app_identity()
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
    application = QApplication(sys.argv)
    settings_state = read_settings(ROOT / "data/settings.yaml")
    install_translators(application, ROOT, settings_state[0].get("language"))
    application.setWindowIcon(QIcon(str(icon_path)))
    window = Window(choose_first_run=True, settings_state=settings_state)
    window.show()
    if config_notices:
        QTimer.singleShot(
            0,
            lambda: QMessageBox.warning(
                window,
                translate("ui", "Game configuration conflicts"),
                translate(
                    "ui", "Some incoming game settings could not be merged. Local settings were kept."
                    "\n\n{notices}\n\nDetails: {path}"
                ).format(notices="\n".join(config_notices), path="configs/default-updates/merge-conflicts.txt"),
            ),
        )
    try:
        result = application.exec()
    finally:
        instance_lock.unlock()
    if window.restart_requested:
        try:
            subprocess.Popen(restart_command())
        except OSError as error:
            logging.exception("Could not restart DFSorter")
            QMessageBox.critical(None, translate("ui", "Restart failed"), translate("ui", "Could not restart DFSorter.\n\n{error}").format(error=error))
    return result


if __name__ == "__main__":
    sys.exit(main())
