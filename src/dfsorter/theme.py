import html
import re
from collections import Counter

from PySide6.QtCore import QLocale, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette, QPen
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QMainWindow,
    QMenu,
    QProxyStyle,
    QStyle,
)

from .app_paths import resource_path
from .i18n import active_language
from .window_chrome import apply_caption_colors

THEMES = {
    "light": {
        "surface_ground": "#DCE1E6",
        "surface_canvas": "#DCE1E6",
        "game_palette_1": "#C2457F",
        "game_palette_2": "#B87814",
        "game_palette_3": "#3565C4",
        "game_palette_4": "#6E8A1F",
        "game_palette_5": "#B05E2B",
        "game_palette_6": "#8C7650",
        "game_palette_7": "#6F55C9",
        "game_other": "#A3ABB3",
        "game_uncategorized": "#C9D0D6",
        "game_uncategorized_hatch": "#DDE2E6",
        "session_scope_outline": "#00DFFF",
        "session_scope_text": "#087F8C",
        "surface_workspace": "#FFFFFF",
        "surface_sidebar": "#FFFFFF",
        "bg_library_toolbar": "#FFFFFF",
        "bg_library_search": "#F6F8FA",
        "surface_panel": "#FFFFFF",
        "surface_panel_header": "#F3F5F7",
        "border_panel": "#C3CCD5",
        "panel_edge": "#101820",
        "panel_edge_opacity": 0.09,
        "panel_highlight_opacity": 0.0,
        "panel_drop_extent": 2,
        "work_surface": "#F8F6FF",
        "work_track": "#EBE9F7",
        "work_active": "#DCD8F0",
        "work_raised": "#FFFFFF",
        "work_hover": "#0F4C3C8C",
        "work_pressed": "#1A4C3C8C",
        "work_prominent": "#FFFFFF",
        "work_control": "#FFFFFF",
        "work_border": "#2E4C3C8C",
        "work_border_subtle": "#1A4C3C8C",
        "work_border_strong": "#4C4C3C8C",
        "work_volume_fill": "#B34F5B66",
        "work_volume_track": "#2E4C3C8C",
        "work_edge_light": "#2E4C3C8C",
        "work_edge_dark": "#424C3C8C",
        "panel_drop": "#101820",
        "panel_drop_opacity": 0.07,
        "surface_raised": "#F8F9FA",
        "surface_subtle": "#FFFFFF",
        "button_edge_light": "#C8D1D9",
        "button_edge_dark": "#AEB8C1",
        "surface_prominent_neutral": "#FFFFFF",
        "surface_control": "#F6F8FA",
        "onboarding_inset": "#F6F8FA",
        "surface_hover": "#EDF1F3",
        "surface_pressed": "#E4E9ED",
        "surface_video": "#000000",
        "text_primary": "#1F252B",
        "text_secondary": "#4F5B66",
        "text_muted": "#65717C",
        "text_disabled": "#A3ABB3",
        "text_inverse": "#FFFFFF",
        "heading_icon_foreground": "#000000",
        "player_chrome_text": "#F1F4F6",
        "player_chrome_secondary": "#E0E5E9",
        "player_chrome_muted": "#CDD5DC",
        "player_chrome_tag": "#E8C45A",
        "border_default": "#C8D1D9",
        "border_subtle": "#DEE5EA",
        "border_strong": "#AEB8C1",
        "accent_default": "#087F8C",
        "nav_review_progress": "#518B91",
        "accent_hover": "#066E79",
        "accent_pressed": "#055E68",
        "accent_soft": "#E2F2F4",
        "accent_soft_hover": "#D4EAED",
        "accent_selection": "#C9E9ED",
        "focus": "#087F8C",
        "agent_start": "#087F8C",
        "agent_end": "#6B57C8",
        "status_success": "#247A4B",
        "status_success_soft": "#E6F4EC",
        "status_warning": "#9A6700",
        "status_warning_soft": "#FFF4D6",
        "status_danger": "#C83C43",
        "status_danger_hover": "#AD3037",
        "status_danger_soft": "#FBEAEC",
        "status_info": "#316DCA",
        "rating_filled": "#A66A00",
        "rating_hover": "#C17C00",
        "rating_empty": "#7C8791",
        "rating_pending_low": "#B9A269",
        "rating_label_1": "#A83245",
        "rating_label_2": "#A65318",
        "rating_label_3": "#806000",
        "rating_label_4": "#526C20",
        "rating_label_5": "#1F7044",
        "component_command_valid": "#EAF2FB",
        "component_command_mainline": "#F0EAF8",
        "component_timeline_track": "#C7E0E3",
        "component_timeline_progress": "#087F8C",
        "component_volume_track": "#D5E7E9",
        "component_volume_progress": "#3D929B",
        "component_clip_scrollbar_track": "#FFFFFF",
        "component_clip_scrollbar_thumb": "#CDD5DC",
        "component_clip_scrollbar_thumb_hover": "#AEB8C1",
        "component_scrollbar": "#CDD5DC",
        "component_scrollbar_hover": "#AEB8C1",
        "component_tooltip": "#252B33",
        "component_tooltip_text": "#F1F4F6",
        "tag": "#A66A00",
        "tag_preview": "#887344",
        "hdr_label": "#A66A00",
    },
    "dark": {
        "surface_ground": "#0E131A",
        "surface_canvas": "#0E131A",
        "game_palette_1": "#E37BA8",
        "game_palette_2": "#E2A64E",
        "game_palette_3": "#5E8FE8",
        "game_palette_4": "#A9C35B",
        "game_palette_5": "#D58C5C",
        "game_palette_6": "#C7B08A",
        "game_palette_7": "#9C82E6",
        "game_other": "#56616E",
        "game_uncategorized": "#3A434E",
        "game_uncategorized_hatch": "#2C343D",
        "session_scope_outline": "#00DFFF",
        "session_scope_text": "#00DFFF",
        "surface_workspace": "#131A21",
        "surface_sidebar": "#131A21",
        "bg_library_toolbar": "#131A21",
        "bg_library_search": "#0E1318",
        "surface_panel": "#131A21",
        "surface_panel_header": "#172029",
        "border_panel": "#27323D",
        "panel_edge": "#FFFFFF",
        "panel_edge_opacity": 0.065,
        "panel_highlight_opacity": 0.045,
        "panel_drop_extent": 8,
        "work_surface": "#1D1B28",
        "work_track": "#161520",
        "work_active": "#2E2C3B",
        "work_raised": "#0AFFFFFF",
        "work_hover": "#12FFFFFF",
        "work_pressed": "#1CFFFFFF",
        "work_prominent": "#1AFFFFFF",
        "work_control": "#38000000",
        "work_border": "#1AFFFFFF",
        "work_border_subtle": "#0FFFFFFF",
        "work_border_strong": "#2EFFFFFF",
        "work_volume_fill": "#B3A1B1C0",
        "work_volume_track": "#24FFFFFF",
        "work_edge_light": "#24FFFFFF",
        "work_edge_dark": "#4C000000",
        "work_glass_hue_cap": 45,
        "work_glass_saturation_gain": 0.16,
        "work_glass_full_chroma": 0.12,
        "work_glass_lightness_gain": 0.12,
        "work_glass_lightness_pivot": 0.3,
        "work_glass_lightness_min": 0.10,
        "work_glass_lightness_max": 0.19,
        "work_glass_tone_spread": 0.04,
        "work_glass_palette_min_share": 0.15,
        "work_glass_palette_separation": 50,
        "work_glass_streak_alpha": 13,
        "work_glass_edge_alpha": 20,
        "work_glass_grain": 0.035,
        "panel_drop": "#000000",
        "panel_drop_opacity": 0.35,
        "surface_raised": "#1A232D",
        "surface_subtle": "#1A232D",
        "button_edge_light": "#43525F",
        "button_edge_dark": "#27323D",
        "surface_prominent_neutral": "#2A3744",
        "surface_control": "#0E1318",
        "onboarding_inset": "#0E1318",
        "surface_hover": "#222D39",
        "surface_pressed": "#283542",
        "surface_video": "#000000",
        "text_primary": "#DCE5ED",
        "text_secondary": "#A1B1C0",
        "text_muted": "#A1B1C0",
        "caption_text": "#C5D1DC",
        "text_disabled": "#626C76",
        "text_inverse": "#111317",
        "heading_icon_foreground": "#FFFFFF",
        "player_chrome_text": "#F1F4F6",
        "player_chrome_secondary": "#E0E5E9",
        "player_chrome_muted": "#CDD5DC",
        "player_chrome_tag": "#E8C45A",
        "border_default": "#33414E",
        "border_subtle": "#1C252E",
        "border_strong": "#43525F",
        "accent_default": "#43B6C3",
        "nav_review_progress": "#2F9BA6",
        "accent_hover": "#58C2CD",
        "accent_pressed": "#32A4B1",
        "accent_soft": "#173D43",
        "accent_soft_hover": "#1B4850",
        "accent_selection": "#1C343E",
        "focus": "#4CC1CE",
        "agent_start": "#43B6C3",
        "agent_end": "#A897F0",
        "status_success": "#62C98D",
        "status_success_soft": "#1C3A2A",
        "status_warning": "#D9A441",
        "status_warning_soft": "#3A2D16",
        "status_danger": "#EF6A70",
        "status_danger_hover": "#FF8086",
        "status_danger_soft": "#48252A",
        "status_info": "#6AA9E9",
        "rating_filled": "#E8C45A",
        "rating_hover": "#F0D16F",
        "rating_empty": "#69717D",
        "rating_pending_low": "#6D5B33",
        "rating_label_1": "#FFA0A8",
        "rating_label_2": "#FFB07A",
        "rating_label_3": "#E8C45A",
        "rating_label_4": "#C1DA82",
        "rating_label_5": "#79D7A0",
        "component_command_valid": "#172B40",
        "component_command_mainline": "#30263F",
        "component_timeline_track": "#23434A",
        "component_timeline_progress": "#43B6C3",
        "component_volume_track": "#29434A",
        "component_volume_progress": "#3698A3",
        "component_clip_scrollbar_track": "#131A21",
        "component_clip_scrollbar_thumb": "#43525F",
        "component_clip_scrollbar_thumb_hover": "#5A6B7B",
        "component_scrollbar": "#43525F",
        "component_scrollbar_hover": "#5A6B7B",
        "component_tooltip": "#0E1318",
        "component_tooltip_text": "#F1F4F6",
        "tag": "#E8C45A",
        "tag_preview": "#B5A16A",
        "hdr_label": "#E8C45A",
    },
}

# Lite's structural overrides for the shared dark palette.
LITE_SLATE = {
    **THEMES["dark"],
    "work_control": "#12FFFFFF",
    "bg_library_search": "#10161C",
    "surface_control": "#1E2832",
    "surface_hover": "#283542",
    "surface_pressed": "#2C3A48",
    "lite_commit_fill": "#32747B",
    "lite_commit_hover": "#3D8189",
    "lite_commit_pressed": "#2B656D",
    "lite_commit_text": "#F1FBFB",
    "border_default": "#27323D",
    "accent_soft": "#1C343E",
    "focus": "#43B6C3",
}

GEIST_FONT = "resources/fonts/Geist-Variable.ttf"

WORK_AREA_ROLES = {
    "surface_raised": "work_raised",
    "surface_subtle": "work_raised",
    "surface_hover": "work_hover",
    "surface_pressed": "work_pressed",
    "surface_prominent_neutral": "work_prominent",
    "surface_control": "work_control",
    "border_default": "work_border",
    "border_subtle": "work_border_subtle",
    "border_strong": "work_border_strong",
    "button_edge_light": "work_edge_light",
    "button_edge_dark": "work_edge_dark",
}


def working_area_colors(colors):
    return {
        **colors,
        **{role: colors[token] for role, token in WORK_AREA_ROLES.items()},
        "border_panel": colors["work_border_subtle"],
    }


def widget_colors(widget):
    window = widget.window() if widget is not None else None
    ancestor = widget
    while ancestor is not None:
        if ancestor.property("workArea"):
            palette = getattr(window, "work_area_colors", None)
            return palette if palette is not None else working_area_colors(COLORS)
        if ancestor is window:
            break
        ancestor = ancestor.parentWidget()
    return getattr(window, "theme_colors", COLORS)


def current_colors(widget):
    """Palette of the nearest ancestor window that has its own, including across popups.

    A Lite theme switch updates the main window's palette but not the global COLORS, and
    menus and dialogs are top-level widgets, so widget_colors() would miss it.
    """
    while widget is not None:
        colors = getattr(widget, "theme_colors", None)
        if colors is not None:
            return colors
        widget = widget.parentWidget()
    return COLORS


def register_heading_family(application):
    family = application.property("liteHeadingFamily")
    if family is None:
        font_id = QFontDatabase.addApplicationFont(str(resource_path(GEIST_FONT)))
        families = QFontDatabase.applicationFontFamilies(font_id) if font_id >= 0 else []
        family = families[0] if families else ""
        application.setProperty("liteHeadingFamily", family)
    return family


def lite_heading_font(application):
    result = font("lite_heading", "semibold", base=application.font())
    family = register_heading_family(application)
    if family:
        result.setFamilies([family, *result.families()])
    return result


# Custom painters import this object. Mutating it keeps those references current.
COLORS = dict(THEMES["light"])
ACTIVE_SCHEME = "light"
SYMBOL_FONT_FAMILY = "sans-serif"

FONT_SIZES = {
    "xs": 11, "sm": 12, "md": 13, "base": 14, "card_title": 14,
    "library_title": 15, "lg": 16, "xl": 20, "section_heading": 22,
    "pane_heading": 16, "xxl": 26, "fullscreen_title_small": 17,
    "fullscreen_title": 21, "fullscreen_title_tag": 20, "panel_label": 11, "inline_title": 15,
    "lite_heading": 14,
    "welcome_title": 17,
}
WEIGHTS = {"regular": 400, "medium": 500, "semibold": 600, "bold": 700}
SPACING = (4, 8, 12, 16, 24, 32)
RADII = {"none": 0, "structural": 2, "sm": 3, "md": 5, "lg": 7, "control": 4}
SIZES = {
    "compact": 24,
    "normal": 32,
    "large": 36,
    "toolbar": 28,
    "nav": 34,
    "lite_nav": 42,
    "lite_workspace_inset": 10,
    "lite_panel_header": 36,
    "lite_share_header": 44,
    "lite_verdict_height": 40,
    "lite_heading_inset": 15,
    "lite_heading_gap": 8,
    "card": 56,
    "compact_card": 53,
    "browse_card": 64,
    "thumbnail_width": 84,
    "thumbnail_height": 48,
    "card_gap": 1,
    "card_padding": 7,
    "card_dot_space": 18,
    "card_line_gap": 2,
    "compact_card_line_gap": 3,
    "folder_card_pad_x": 10,
    "folder_card_pad_top": 8,
    "folder_card_pad_bottom": 9,
    "folder_card_line_gap": 2,
    "folder_card_gap": 6,
    "folder_bar": 6,
    "folder_bar_gap": 6,
    "folder_row_gap": 3,
    "folder_swatch": 8,
    "folder_column_gap": 12,
    "folder_button_pad_x": 11,
    "folder_button_gap": 10,
    "panel_padding": 12,
    "panel_gap": 8,
    "panel_header": 28,
    "panel_header_inset": 10,
    "panel_action": 22,
    "agent_button": 26,
    "agent_glow": 5,
    "timeline": 7,
    "icon_xs": 12,
    "icon_sm": 14,
    "icon_md": 16,
    "icon_lg": 20,
    "icon_xl": 24,
    "menu_check": 16,
    "menu_icon_y_offset": 2,
    "menu_cycle_y_offset": 1,
    "menu_check_column": 24,
    "menu_gap": 8,
    "rating": 18,
    "rating_gap": 4,
}


def game_palette(clips):
    counts = Counter(clip["game"] for clip in clips if clip["game"])
    ranked = sorted(counts, key=lambda game: (-counts[game], game.casefold(), game))
    return {game: f"game_palette_{rank}" for rank, game in enumerate(ranked[:7], 1)}


def game_color(game, palette):
    token = palette.get(game, "game_other") if game else "game_uncategorized"
    return QColor(COLORS[token])


def paint_game_color(painter, rect, game, palette):
    painter.fillRect(rect, game_color(game, palette))
    if game:
        return
    painter.save()
    painter.setClipRect(rect, Qt.ClipOperation.IntersectClip)
    painter.setPen(QPen(QColor(COLORS["game_uncategorized_hatch"]), 3))
    for offset in range(rect.left() - rect.height(), rect.right() + 1, 8):
        painter.drawLine(offset, rect.bottom(), offset + rect.height(), rect.top())
    painter.restore()


def cjk_ui():
    return active_language() == "zh_CN"


# YaHei UI fills more of its line than Segoe UI, so stacked lines need extra leading in Chinese.
CJK_LINE_GAP_EXTRA = 2


def line_gap(key):
    return SIZES[key] + (CJK_LINE_GAP_EXTRA if cjk_ui() else 0)


def help_text(text):
    if not cjk_ui():
        return text
    return '<p style="line-height:150%">' + html.escape(text).replace("\n", "<br>") + "</p>"


def font(size="md", weight="regular", base=None):
    result = QFont(base) if base is not None else QFont()
    result.setPixelSize(FONT_SIZES[size])
    result.setWeight(QFont.Weight(WEIGHTS[weight]))
    return result


def mono_font():
    result = font("sm")
    available = QFontDatabase.families()
    families = ["JetBrains Mono", "Consolas"] if "JetBrains Mono" in available else ["Consolas"]
    if "Microsoft YaHei UI" in available:
        families.append("Microsoft YaHei UI")
    result.setFamilies(families)
    result.setStyleHint(QFont.StyleHint.Monospace)
    return result


def role(widget, value):
    widget.setProperty("role", value)
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()


def resolved_scheme(application, mode):
    mode = str(mode or "light").casefold()
    if mode not in {"system", "light", "dark"}:
        mode = "light"
    if mode == "system":
        return "dark" if application.styleHints().colorScheme() == Qt.ColorScheme.Dark else "light"
    return mode


def stylesheet(colors=None, *, lite=False):
    values = {
        **(COLORS if colors is None else colors),
        **SIZES,
        **{f"radius_{key}": value for key, value in RADII.items()},
        "radius_control": RADII["md" if lite else "control"],
        "radius_standard_control": RADII["control"],
        **{f"font_{key}": value for key, value in FONT_SIZES.items()},
        "check_menu_label_inset": SIZES["menu_check_column"] + SIZES["menu_gap"],
        "project_menu_trailing_inset": SIZES["icon_md"] + 2 * SIZES["menu_gap"],
        "combo_chevron": (
            resource_path("resources/icons/chevron-down.svg")
        ).as_posix(),
        "spin_up_chevron": (
            resource_path("resources/icons/chevron-up.svg")
        ).as_posix(),
        "check_icon": resource_path("resources/icons/check.svg").as_posix(),
    }
    values["work_fill"] = "transparent" if "work_glass_hue_cap" in values else values["work_surface"]
    base = (
        """
        QWidget { background: %(surface_workspace)s; color: %(text_primary)s; }
        QMainWindow { background: %(surface_ground)s; }
        QWidget#panelFrame, QWidget#workspaceSplitter, QWidget#workspaceCenter, QWidget#workspacePages,
        QWidget#browsePageContent, QWidget#browsePanels { background: transparent; }
        QWidget[litePanelHeader="true"] { background: transparent; border: none; }
        QLabel[litePanelHeading="true"] { background: transparent; color: %(text_primary)s; }
        QLabel[headingIcon], QLabel[panelHeaderSummary="true"] { background: transparent; }
        QLabel[panelHeaderLabel="true"], QLabel[panelHeaderSummary="true"] { color: %(text_muted)s; }
        QLabel[panelHeaderSummary="true"] { font-size: %(font_sm)spx; }
        QWidget[panelHeader="true"] QToolButton { background: transparent; border: none; padding: 0; }
        QWidget[panelHeader="true"] QToolButton:hover { background: %(surface_raised)s; }
        QWidget[panelHeader="true"] QToolButton:pressed { background: %(surface_pressed)s; }
        QWidget#videoSurface { background: %(surface_video)s; }
        QWidget#videoContainer { background: %(surface_canvas)s; }
        QWidget#fullscreenChromeContent { background: transparent; }
        QWidget#fullscreenChromeContent[chromePosition="top"] {
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 rgba(0, 0, 0, 160), stop:1 rgba(0, 0, 0, 0));
        }
        QWidget#playerControlBar { background: transparent; }
        QWidget#fullscreenChromeContent QLabel { color: %(player_chrome_text)s; }
        QWidget#fullscreenChromeContent QToolButton { color: %(player_chrome_text)s; }
        QWidget#fullscreenChromeContent QToolButton:hover { background: rgba(255, 255, 255, 35); }
        QWidget#fullscreenChromeContent QToolButton:pressed { background: rgba(255, 255, 255, 55); }
        QWidget#fullscreenChromeContent QToolButton:disabled { background: transparent; border-color: transparent; color: rgba(241, 244, 246, 110); }
        QLabel { background: transparent; }
        QCheckBox { background: transparent; }
        QCheckBox::indicator { background: %(surface_control)s; border: 1px solid %(border_default)s; border-radius: 3px; width: 14px; height: 14px; }
        QCheckBox::indicator:checked { background: %(accent_default)s; border-color: %(accent_default)s; image: url("%(check_icon)s"); }
        QCheckBox:focus { border: none; }
        QCheckBox::indicator:focus { border: 2px solid %(focus)s; }
        QLabel#fastIndicator { color: %(accent_default)s; background: transparent; }
        QWidget[role="panel"] { background: %(surface_panel)s; }
        QWidget[role="onboardingHeader"] { background: transparent; }
        QWidget[role="onboardingFolder"] {
            background: %(onboarding_inset)s; border: 1px solid rgba(255, 255, 255, 30);
            border-radius: %(radius_structural)spx;
        }
        QLabel[onboardingText="true"] { background: transparent; }
        QLabel[role="onboardingBody"] { color: %(text_secondary)s; font-size: %(font_md)spx; }
        QLabel[role="onboardingAccent"] { color: %(accent_default)s; font-size: %(font_xs)spx; font-weight: 600; }
        QWidget[role="sidebar"] { background: %(surface_sidebar)s; }
        QWidget#libraryToolbar, QWidget#projectWorkspaceToolbar, QWidget#configSidebarSearch { background: %(bg_library_toolbar)s; }
        QWidget#libraryToolbar, QWidget#configSidebarSearch { border-bottom: 1px solid %(border_panel)s; }
        QLineEdit[librarySearch="true"] { background: %(bg_library_search)s; border-color: %(border_default)s; }
        QLineEdit[librarySearch="true"]:hover { border-color: %(border_strong)s; }
        QLineEdit[librarySearch="true"]:focus { border: 2px solid %(focus)s; padding: 2px 7px; }
        QWidget#clipLibraryPane { border-radius: %(radius_structural)spx; }
        QWidget[role="transparent"] { background: transparent; }
        QWidget[role="group"] { background: %(surface_subtle)s; border: 1px solid %(border_subtle)s; border-radius: %(radius_structural)spx; }
        QWidget[role="outlinedGroup"] { background: %(surface_workspace)s; border: 1px solid %(border_default)s; border-radius: %(radius_structural)spx; }
        QWidget#folderPreviewTip { background: %(accent_soft)s; border-left: 2px solid %(accent_default)s; }
        QWidget#folderPreviewPath { background: %(surface_subtle)s; border: 1px solid %(border_subtle)s; border-radius: 4px; }
        QWidget#folderPreviewResultRow { background: transparent; border-bottom: 1px solid %(border_subtle)s; }
        QWidget[role="divider"] { background: %(border_subtle)s; }
        QLabel#muted, QLabel[role="secondary"] { color: %(text_secondary)s; font-size: %(font_sm)spx; }
        QLabel[role="muted"] { color: %(text_muted)s; font-size: %(font_sm)spx; }
        QLabel[role="helper"] { color: %(text_muted)s; font-size: %(font_xs)spx; }
        QLabel[role="heading"] { font-size: %(font_section_heading)spx; font-weight: 600; }
        QLabel[role="sectionHeading"] { font-size: %(font_section_heading)spx; font-weight: 600; color: %(text_primary)s; }
        QLabel[role="paneHeading"] { font-size: %(font_pane_heading)spx; font-weight: 600; color: %(text_primary)s; }
        QLabel[role="formHeading"] { font-size: %(font_md)spx; font-weight: 600; color: %(text_primary)s; }
        QWidget[role="sessionChip"] { background: %(surface_control)s; border-radius: 3px; }
        QWidget[role="sessionChip"] QLabel { background: transparent; }
        QLabel[role="sessionScopeCount"] { color: %(session_scope_text)s; font-weight: 600; }
        QWidget[role="filenamePreview"] { background: %(surface_control)s; border: 1px solid %(border_subtle)s; border-radius: 4px; }
        QFrame[role="warningNotice"] { background: %(status_warning_soft)s; border-left: 3px solid %(status_warning)s; border-radius: 4px; }
        QComboBox[role="projectIdentity"], QComboBox[role="projectIdentity"] QAbstractItemView { font-size: %(font_md)spx; font-weight: 600; }
        QPushButton[role="compactDisclosure"] { padding: 3px 7px 5px 7px; min-height: 18px; }
        QPushButton[role="compactDisclosure"]:focus { border: 1px solid %(focus)s; }
        QPushButton[role="statusCounter"] { background: transparent; border: 1px solid transparent; padding: 0px 4px 2px 4px; min-height: 18px; color: %(text_secondary)s; }
        QPushButton[role="statusCounter"][statusEmphasis="ready"] { color: %(text_primary)s; font-weight: 600; }
        QPushButton[role="statusCounter"][statusEmphasis="warning"] { color: %(status_warning)s; background: %(status_warning_soft)s; border-color: %(status_warning)s; font-weight: 600; }
        QPushButton[role="statusCounter"][statusEmphasis="error"] { color: %(status_danger)s; background: %(status_danger_soft)s; border-color: %(status_danger)s; font-weight: 600; }
        QPushButton[role="statusCounter"][statusEmphasis="muted"] { color: %(text_muted)s; }
        QPushButton[role="statusCounter"]:hover { background: %(surface_hover)s; }
        QPushButton[role="statusCounter"]:checked { background: %(accent_soft)s; border-color: %(accent_default)s; }
        QPushButton[role="statusCounter"]:focus { border-color: %(focus)s; }
        QPushButton[role="statusCounter"][statusEmphasis="warning"]:hover,
        QPushButton[role="statusCounter"][statusEmphasis="error"]:hover { background: %(surface_hover)s; }
        QPushButton[role="statusCounter"][statusEmphasis="warning"]:checked,
        QPushButton[role="statusCounter"][statusEmphasis="error"]:checked { border: 2px solid %(focus)s; padding: 0px 3px; }
        QPushButton[role="statusCounter"][statusEmphasis="warning"]:focus,
        QPushButton[role="statusCounter"][statusEmphasis="error"]:focus { border-color: %(focus)s; }
        QWidget#overviewSummary { border-bottom: 1px solid %(border_subtle)s; }
        QPushButton[periodSegment="true"] { border-radius: 0px; margin: 0px; border-left: none; }
        QPushButton[periodSegment="true"][periodPosition="first"] { border-left: 1px solid %(border_subtle)s; border-top-left-radius: 4px; border-bottom-left-radius: 4px; }
        QPushButton[periodSegment="true"][periodPosition="last"] { border-top-right-radius: 4px; border-bottom-right-radius: 4px; }
        QPushButton[periodSegment="true"]:checked { border: 1px solid %(accent_default)s; }
        QLabel#workingTitle, QLineEdit#workingTitle { font-size: %(font_lg)spx; font-weight: 600; }
        QLabel#workingTitleCode { color: %(text_muted)s; font-size: %(font_md)spx; font-weight: 400; }
        QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QSpinBox {
            background: %(surface_control)s; border: 1px solid %(border_default)s;
            border-radius: 4px; padding: 4px 8px; selection-background-color: %(accent_selection)s;
            selection-color: %(text_primary)s;
        }
        QLineEdit, QComboBox, QSpinBox { min-height: 18px; padding: 3px 8px; }
        QSpinBox[playbackOffset="true"] { min-height: 15px; padding: 0px 2px; margin-top: 1px; margin-bottom: 3px; }
        QSpinBox[playbackOffset="true"]:focus { padding: 1px 1px; }
        QComboBox { padding-right: 28px; }
        QComboBox::drop-down {
            subcontrol-origin: padding; subcontrol-position: top right;
            width: 24px; border: none; background: transparent;
        }
        QComboBox::down-arrow { image: url("%(combo_chevron)s"); width: 14px; height: 14px; }
        QSpinBox::up-button, QSpinBox::down-button {
            subcontrol-origin: border; width: 20px; border: none; background: transparent;
        }
        QSpinBox[playbackOffset="true"]::up-button,
        QSpinBox[playbackOffset="true"]::down-button { width: 12px; }
        QSpinBox::up-button { subcontrol-position: top right; }
        QSpinBox::down-button { subcontrol-position: bottom right; }
        QSpinBox::up-button:hover, QSpinBox::down-button:hover { background: %(surface_hover)s; }
        QSpinBox::up-button:pressed, QSpinBox::down-button:pressed { background: %(surface_pressed)s; }
        QSpinBox::up-arrow { image: url("%(spin_up_chevron)s"); width: 12px; height: 12px; }
        QSpinBox::down-arrow { image: url("%(combo_chevron)s"); width: 12px; height: 12px; }
        QLineEdit:hover, QPlainTextEdit:hover, QTextEdit:hover, QComboBox:hover, QSpinBox:hover { border-color: %(border_strong)s; }
        QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QComboBox:focus, QSpinBox:focus { border: 2px solid %(focus)s; padding: 3px 7px; }
        QLineEdit:focus, QSpinBox:focus { padding: 2px 7px; }
        QLineEdit[configRowSearch="true"] { padding-top: 2px; padding-bottom: 4px; }
        QLineEdit[configRowSearch="true"]:focus { padding-top: 1px; padding-bottom: 3px; }
        QComboBox:focus { padding: 2px 27px 2px 7px; }
        QLineEdit#command, #browseClipDetails QLineEdit { padding: 4px 8px; }
        QLineEdit#command:focus, #browseClipDetails QLineEdit:focus { padding: 3px 7px; }
        QLineEdit[inlineTitle="true"] {
            background: transparent; border: 1px solid transparent; padding: 3px 8px;
            font-size: %(font_inline_title)spx; font-weight: 600;
        }
        QLineEdit[inlineTitle="true"]:hover:enabled {
            background: %(surface_control)s; border-color: %(border_default)s;
        }
        QLineEdit[inlineTitle="true"]:focus {
            background: %(surface_control)s; border: 2px solid %(focus)s; padding: 2px 7px;
        }
        QComboBox#browseShareMode { padding: 4px 18px 4px 8px; }
        QComboBox#browseShareMode:focus { padding: 3px 17px 3px 7px; }
        QLineEdit#command[validationState="valid"] { background: %(component_command_valid)s; }
        QLineEdit#command[mainlineOnly="true"] { background: %(component_command_mainline)s; }
        QLineEdit#command[validationState="incomplete"] { border-bottom: 2px solid %(status_warning)s; }
        QLineEdit#command[validationState="invalid"] { border-bottom: 2px solid %(status_danger)s; }
        QLineEdit#command[validationState="saved"] { border-bottom: 2px solid %(status_success)s; }
        QPushButton, QToolButton, QToolButton#configYamlButton {
            background: %(surface_subtle)s; border: 1px solid %(border_subtle)s;
            border-top-color: %(button_edge_light)s; border-bottom-color: %(button_edge_dark)s;
            border-radius: %(radius_control)spx; padding: 3px 8px 5px 8px; min-height: 20px;
        }
        QPushButton[role="primary"], QPushButton[role="prominentNeutral"], QPushButton[role="completed"] { min-height: 22px; }
        #browseClipDetails QPushButton { padding: 5px 9px; }
        #browseClipDetails QPushButton[role="primary"], #browseClipDetails QPushButton[role="completed"] { min-height: 24px; }
        QPushButton:hover, QToolButton:hover, QToolButton#configYamlButton:hover { background: %(surface_hover)s; }
        QPushButton:pressed, QToolButton:pressed, QToolButton#configYamlButton:pressed { background: %(surface_pressed)s; }
        QPushButton:checked, QToolButton:checked { background: %(accent_soft)s; border-color: %(accent_default)s; }
        QPushButton#sharePictureTag {
            min-height: 0; padding: 0 7px; border-radius: 10px;
            background: %(surface_control)s; border: 1px solid %(border_default)s;
        }
        QPushButton#sharePictureTag:hover:enabled { background: %(surface_hover)s; }
        QPushButton#sharePictureTag[pictureAdjusted="true"]:enabled {
            background: %(accent_soft)s; border-color: %(accent_default)s;
        }
        QPushButton#sharePictureTag[pictureAdjusted="true"]:hover:enabled {
            background: %(accent_soft_hover)s;
        }
        QPushButton#sharePictureTag:focus { border-color: %(focus)s; }
        QPushButton[autoCollection="true"] { border-color: %(accent_default)s; }
        QPushButton[role="primary"] { background: %(accent_default)s; color: %(text_inverse)s; border-color: %(accent_default)s; font-weight: 600; }
        QPushButton[role="primary"]:hover { background: %(accent_hover)s; border-color: %(accent_hover)s; }
        QPushButton[role="primary"]:pressed { background: %(accent_pressed)s; border-color: %(accent_pressed)s; }
        QPushButton[onboardingText="true"] {
            background: transparent; border: 1px solid transparent; padding: 2px 0;
            color: %(text_secondary)s; font-size: %(font_md)spx;
        }
        QPushButton[onboardingText="true"][role="link"] { color: %(accent_default)s; }
        QPushButton[onboardingText="true"]:hover { background: %(surface_hover)s; }
        QPushButton[onboardingText="true"]:pressed { background: %(surface_pressed)s; }
        QPushButton[onboardingText="true"]:focus { border-color: %(focus)s; }
        QPushButton[shareAccepted="true"], QToolButton[shareAccepted="true"] { background: %(status_success_soft)s; color: %(status_success)s; border: 1px solid %(status_success)s; }
        QPushButton[role="prominentNeutral"] { border-color: %(border_default)s; font-weight: 600; }
        QPushButton[role="danger"], QToolButton[role="danger"] { color: %(status_danger)s; border-color: %(border_default)s; background: %(status_danger_soft)s; }
        QPushButton[role="danger"]:hover, QToolButton[role="danger"]:hover { color: %(status_danger_hover)s; border-color: %(status_danger)s; }
        QPushButton[role="keep"]:checked { background: %(status_success_soft)s; color: %(status_success)s; border-color: %(status_success)s; }
        QPushButton[role="discard"]:checked { background: %(status_danger_soft)s; color: %(status_danger)s; border-color: %(status_danger)s; }
        QPushButton[role="undefined"]:checked { background: %(surface_pressed)s; color: %(text_secondary)s; border-color: %(border_strong)s; }
        QPushButton:focus, QToolButton:focus, QToolButton#configYamlButton:focus { border: 2px solid %(focus)s; }
        QPushButton[periodSegment="true"]:focus { border: 1px solid %(focus)s; }
        QPushButton[editingSizeChoice="true"]:focus,
        QPushButton[editingSizeChoice="true"]:pressed {
            background: %(surface_subtle)s; border: 1px solid %(border_subtle)s;
        }
        QPushButton[editingSizeChoice="true"]:checked,
        QPushButton[editingSizeChoice="true"]:checked:focus,
        QPushButton[editingSizeChoice="true"]:checked:pressed {
            background: %(accent_soft)s; border: 1px solid %(accent_default)s;
        }
        QToolButton#settingsMenuButton::menu-indicator, QToolButton#captureFolderMenuButton::menu-indicator,
        QToolButton#activitiesButton::menu-indicator, QToolButton[panelMenu="true"]::menu-indicator { image: none; width: 0px; }
        QToolButton { background: transparent; border: 1px solid transparent; padding: 2px; }
        QToolButton[iconName] { max-height: 20px; }
        #playerControlBar QToolButton[iconName], #fullscreenChromeContent QToolButton[iconName],
        #browseClipDetails QToolButton[iconName], QWidget[panelHeader="true"] QToolButton[iconName] { max-height: 22px; }
        QToolButton#configYamlButton { max-height: 20px; padding-right: 26px; }
        QToolButton#configYamlButton::menu-button { subcontrol-origin: border; subcontrol-position: right center; width: 21px; border-left: 1px solid %(border_subtle)s; }
        QToolButton#configYamlButton::menu-arrow { image: url("%(combo_chevron)s"); width: 14px; height: 14px; }
        QLineEdit QToolButton { min-height: 0px; padding: 0px; border: none; }
        QLineEdit[inlineTitle="true"] QToolButton { background: transparent; }
        QToolButton[unavailableSources="true"]:focus { border: 1px solid transparent; }
        QToolButton[unavailableSources="true"]:checked { border: 1px solid %(accent_default)s; }
        QPushButton[captureFolderAction="true"], QToolButton[captureFolderAction="true"] { min-height: 24px; padding: 4px 8px; }
        QPushButton[role="prominentNeutral"][captureFolderAction="true"] { background: %(surface_prominent_neutral)s; color: %(text_primary)s; border: 1px solid %(border_default)s; }
        QPushButton[role="prominentNeutral"][captureFolderAction="true"]:hover { background: %(accent_soft)s; border-color: %(accent_default)s; }
        QPushButton[role="prominentNeutral"][captureFolderAction="true"]:focus { border: 1px solid %(focus)s; }
        QPushButton[role="prominentNeutral"][captureFolderAction="true"]:pressed { background: %(accent_soft_hover)s; }
        QToolButton#captureFolderMenuButton { background: transparent; color: %(text_secondary)s; border: 1px solid transparent; border-radius: 4px; padding: 3px 8px 5px 8px; max-height: 24px; }
        QToolButton#captureFolderMenuButton:hover { background: %(surface_hover)s; border-color: %(border_subtle)s; }
        QToolButton#captureFolderMenuButton:focus { border-color: %(focus)s; }
        QToolButton#captureFolderMenuButton:pressed { background: %(surface_pressed)s; }
        QWidget#navigationStrip { background: %(surface_ground)s; }
        QWidget#interfaceModeSwitchHost { background: transparent; }
        QFrame#interfaceModeSwitch {
            background: transparent; border: 1px solid %(border_default)s; border-radius: %(radius_standard_control)spx;
        }
        QFrame#interfaceModeSwitch:disabled { border-color: %(border_subtle)s; }
        QWidget#interfaceModeDivider { background: %(border_default)s; }
        QWidget#interfaceModeDivider:disabled { background: %(border_subtle)s; }
        #interfaceModeSwitch QPushButton {
            background: transparent; color: %(text_secondary)s;
            border: none; border-bottom: 1px solid transparent; border-radius: 0;
            min-height: 25px; max-height: 25px; padding: 0 12px;
        }
        #interfaceModeSwitch QPushButton#interfaceModeFull {
            border-top-left-radius: %(radius_sm)spx; border-bottom-left-radius: %(radius_sm)spx;
        }
        #interfaceModeSwitch QPushButton#interfaceModeLite {
            border-top-right-radius: %(radius_sm)spx; border-bottom-right-radius: %(radius_sm)spx;
        }
        #interfaceModeSwitch QPushButton:checked { background: %(accent_soft)s; border-bottom-color: %(accent_soft)s; color: %(text_primary)s; }
        #interfaceModeSwitch QPushButton:hover:enabled:!checked:!pressed { background: %(surface_hover)s; border-bottom-color: %(surface_hover)s; }
        #interfaceModeSwitch QPushButton:pressed:enabled { background: %(surface_pressed)s; border-bottom-color: %(surface_pressed)s; }
        #interfaceModeSwitch QPushButton:disabled { color: %(text_disabled)s; }
        #interfaceModeSwitch QPushButton:checked:disabled { background: %(surface_subtle)s; border-bottom-color: %(surface_subtle)s; }
        #interfaceModeSwitch QPushButton:focus:enabled { border-bottom-color: %(focus)s; }
        QPushButton[navUtility="true"] { min-height: 24px; max-height: 24px; padding: 1px 6px; }
        QToolButton[navUtility="true"] { min-height: 22px; max-height: 22px; padding: 3px 2px 1px 2px; }
        QPushButton[navUtilityStyle="framed"], QToolButton[navUtilityStyle="framed"] { background: %(surface_subtle)s; border: 1px solid %(border_subtle)s; }
        QPushButton[navUtilityStyle="framed"]:hover, QToolButton[navUtilityStyle="framed"]:hover { background: %(surface_hover)s; border-color: %(border_default)s; }
        QPushButton[navUtilityStyle="framed"]:pressed, QToolButton[navUtilityStyle="framed"]:pressed { background: %(surface_pressed)s; border-color: %(border_default)s; }
        QPushButton[navUtilityStyle="ghost"], QToolButton[navUtilityStyle="ghost"] { background: transparent; border-color: transparent; }
        QPushButton[navUtilityStyle="ghost"]:hover, QToolButton[navUtilityStyle="ghost"]:hover { background: %(surface_hover)s; border-color: transparent; }
        QPushButton[navUtilityStyle="ghost"]:pressed, QToolButton[navUtilityStyle="ghost"]:pressed { background: %(surface_pressed)s; border-color: transparent; }
        QPushButton[navUtilityStyle="ghost"]:disabled, QToolButton[navUtilityStyle="ghost"]:disabled { background: transparent; border-color: transparent; }
        QPushButton#sessionGamesToggle { text-align: left; padding-left: 0; border-left-width: 0; }
        QToolButton#activitiesButton, QToolButton#notificationsButton {
            background: transparent; border: 1px solid %(border_default)s; min-height: 20px; max-height: 20px;
        }
        QToolButton#activitiesButton:hover, QToolButton#notificationsButton:hover {
            background: %(surface_hover)s; border-color: %(border_strong)s;
        }
        QToolButton#activitiesButton:pressed, QToolButton#notificationsButton:pressed {
            background: %(surface_pressed)s; border-color: %(border_strong)s;
        }
        QToolButton#activitiesButton[activityBusy="true"] { background: %(accent_soft)s; color: %(accent_default)s; border: 1px solid %(accent_default)s; }
        QToolButton#activitiesButton[activityBusy="true"]:hover { background: %(accent_soft_hover)s; }
        QToolButton#activitiesButton[activityAttention="true"] { background: %(status_warning_soft)s; color: %(status_warning)s; border: 1px solid %(status_warning)s; }
        QToolButton#activitiesButton[activityCompleted="true"], QToolButton#activitiesButton[activityCompleted="true"]:hover, QToolButton#activitiesButton[activityCompleted="true"]:pressed { border: 1px solid %(status_success)s; }
        QProgressBar { background: %(surface_subtle)s; color: %(text_primary)s; border: 1px solid %(border_subtle)s; border-radius: 4px; text-align: center; min-height: 13px; }
        QProgressBar::chunk { background: %(accent_default)s; border-radius: 3px; }
        QWidget#outputJobCard { background: %(surface_subtle)s; border: 1px solid %(border_subtle)s; border-radius: %(radius_md)spx; }
        QLabel#outputJobTitle { color: %(text_primary)s; font-weight: 600; }
        QLabel#outputJobSubtitle, QLabel#outputJobPhase { color: %(text_secondary)s; font-size: %(font_sm)spx; }
        QLabel#outputJobPhase[failed="true"] { color: %(status_danger)s; }
        QLabel#outputJobStatusDot, QLabel#outputJobStatus { font-size: %(font_sm)spx; }
        QLabel#outputJobStatusDot[statusColor="accent_default"], QLabel#outputJobStatus[statusColor="accent_default"] { color: %(accent_default)s; }
        QLabel#outputJobStatusDot[statusColor="status_success"], QLabel#outputJobStatus[statusColor="status_success"] { color: %(status_success)s; }
        QLabel#outputJobStatusDot[statusColor="status_danger"], QLabel#outputJobStatus[statusColor="status_danger"] { color: %(status_danger)s; }
        QLabel#outputJobStatusDot[statusColor="text_muted"], QLabel#outputJobStatus[statusColor="text_muted"] { color: %(text_muted)s; }
        QProgressBar#outputJobProgress { min-height: 6px; max-height: 6px; border-radius: 3px; }
        QProgressBar#outputJobProgress::chunk { border-radius: 2px; }
        QProgressBar#outputJobProgress[statusColor="status_success"]::chunk { background: %(status_success)s; }
        QProgressBar#outputJobProgress[statusColor="status_danger"]::chunk { background: %(status_danger)s; }
        QProgressBar#outputJobProgress[statusColor="text_muted"]::chunk { background: %(text_muted)s; }
        QPushButton#navigation { background: transparent; border: none; border-bottom: 2px solid transparent; border-radius: 0; color: %(text_secondary)s; font-size: %(font_base)spx; font-weight: 500; padding: 0px 16px; min-height: 32px; }
        QPushButton#navigation:hover { color: %(text_primary)s; background: %(surface_hover)s; }
        QPushButton#navigation:checked { background: transparent; color: %(text_primary)s; font-weight: 600; border-bottom-color: %(accent_default)s; }
        QPushButton#navigation:disabled { background: transparent; color: %(text_disabled)s; border-bottom-color: transparent; }
        QLabel#reviewNavSeparator { color: %(text_muted)s; font-size: %(font_sm)spx; }
        QLabel#reviewNavSeparator:disabled { color: %(text_disabled)s; }
        QListWidget { background: %(surface_workspace)s; border: none; padding: 4px; outline: none; }
        QListWidget#clipLibrary { padding: 0px; }
        QListWidget#configGames { padding: 0px; }
        QWidget#clipScrollTopFade, QWidget#clipScrollBottomFade { background: transparent; border: none; }
        QWidget[role="sidebar"] QListWidget { background: %(surface_sidebar)s; }
        QFrame[contentSurface="secondary"], QListWidget[contentSurface="secondary"] {
            background: %(surface_subtle)s;
        }
        QListWidget::item { padding: 2px 4px; }
        QListWidget#configGames::item { padding: 0px; }
        QListWidget::item:selected { background: %(accent_selection)s; color: %(text_primary)s; }
        QListWidget::item:hover { background: %(surface_hover)s; }
        QTableWidget { background: %(surface_control)s; color: %(text_primary)s; border: 1px solid %(border_default)s; gridline-color: %(border_subtle)s; selection-background-color: %(accent_selection)s; selection-color: %(text_primary)s; outline: none; }
        QTableWidget::item:hover { background: %(surface_hover)s; }
        QHeaderView::section { background: %(surface_subtle)s; color: %(text_secondary)s; border: none; border-bottom: 1px solid %(border_subtle)s; padding: 4px 8px; }
        QComboBox QAbstractItemView { selection-background-color: %(accent_selection)s; }
        QComboBox QAbstractItemView::item { padding: 4px 8px; }
        QMenuBar, QMenu { background: %(surface_panel)s; }
        QMenuBar::item { background: transparent; border: none; padding: 2px 4px; }
        QMenu { border: 1px solid %(border_default)s; }
        QMenu::item { padding: 6px 24px; }
        QMenu[checkMenu="true"]::item {
            padding-left: %(check_menu_label_inset)spx;
            padding-right: %(menu_gap)spx;
        }
        QMenu[checkMenu="true"]::indicator { width: 0px; height: 0px; }
        QMenu#projectMembershipMenu::item {
            padding-right: %(project_menu_trailing_inset)spx;
        }
        QMenu::item:selected, QMenuBar::item:selected { background: %(accent_selection)s; }
        QMenu::separator { height: 1px; background: %(border_subtle)s; margin: 4px 8px; }
        QTabWidget::pane { border: 1px solid %(border_subtle)s; background: %(surface_panel)s; }
        QTabBar::tab { background: transparent; color: %(text_secondary)s; padding: 6px 12px; border-bottom: 2px solid transparent; }
        QTabBar::tab:hover { background: %(surface_hover)s; color: %(text_primary)s; }
        QTabBar::tab:selected { color: %(text_primary)s; font-weight: 600; border-bottom-color: %(accent_default)s; }
        QSplitter#workspaceSplitter::handle { background: %(surface_ground)s; }
        QSplitter#workspaceSplitter::handle:hover {
            background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                stop:0.499 %(surface_ground)s, stop:0.5 %(border_subtle)s,
                stop:0.624 %(border_subtle)s, stop:0.625 %(surface_ground)s);
        }
        QSlider#timeline, QSlider#volume { background: transparent; border: none; }
        QSlider::groove:horizontal { height: 4px; background: %(component_volume_track)s; border-radius: 2px; }
        QSlider::sub-page:horizontal { background: %(component_volume_progress)s; border-radius: 2px; }
        QSlider::handle:horizontal { width: 12px; margin: -4px 0; background: %(accent_default)s; border-radius: 3px; }
        QSlider::handle:horizontal:hover { background: %(accent_hover)s; }
        QSlider#timeline::groove:horizontal { height: %(timeline)spx; background: %(component_timeline_track)s; border-radius: 3px; }
        QSlider#timeline::sub-page:horizontal { background: %(component_timeline_progress)s; border-radius: 3px; }
        QSlider#volume::groove:horizontal { height: 3px; background: %(component_volume_track)s; border-radius: 1px; }
        QSlider#volume::sub-page:horizontal { background: %(component_volume_progress)s; border-radius: 1px; }
        QSlider#volume::handle:horizontal { width: 10px; margin: -4px 0; border-radius: 3px; }
        QScrollBar:vertical { background: transparent; width: 8px; margin: 0; }
        QScrollBar:horizontal { background: transparent; height: 8px; margin: 0; }
        QScrollBar::handle { background: %(component_scrollbar)s; border-radius: 3px; min-height: 24px; min-width: 24px; }
        QScrollBar::handle:hover { background: %(component_scrollbar_hover)s; }
        QWidget#clipLibraryPane QScrollBar:vertical { background: %(component_clip_scrollbar_track)s; }
        QWidget#clipLibraryPane QScrollBar::handle { background: %(component_clip_scrollbar_thumb)s; }
        QWidget#clipLibraryPane QScrollBar::handle:hover { background: %(component_clip_scrollbar_thumb_hover)s; }
        QWidget#clipLibraryPane QScrollBar::add-page, QWidget#clipLibraryPane QScrollBar::sub-page { background: %(component_clip_scrollbar_track)s; }
        QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
        QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
        QToolTip { background: %(component_tooltip)s; border: 1px solid %(border_default)s; color: %(component_tooltip_text)s; font-size: %(font_sm)spx; padding: 0px 3px 2px 3px; border-radius: 4px; }
        QWidget[role="error"] { color: %(status_danger)s; }
        QWidget[role="warning"] { color: %(status_warning)s; }
        QWidget[role="success"] { color: %(status_success)s; }
        QPushButton:disabled, QToolButton:disabled, QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled { background: %(surface_subtle)s; border-color: %(border_subtle)s; color: %(text_disabled)s; }
        QToolButton:disabled { background: transparent; border-color: transparent; }
        QPushButton[role="statusCounter"]:disabled,
        QPushButton[role="statusCounter"][statusEmphasis]:disabled { background: transparent; border: 1px solid transparent; padding: 0px 4px 2px 4px; color: %(text_disabled)s; }
        QPushButton[role="completed"], QPushButton[shareCompleted="true"], QToolButton[shareCompleted="true"] { background: %(status_success_soft)s; color: %(status_success)s; border: 1px solid %(status_success)s; }
        QPushButton[role="completed"] { font-weight: 600; }
        QLabel:disabled, QMenu::item:disabled, QMenuBar::item:disabled { color: %(text_disabled)s; }
        """
    )
    for key, role in (
        ("lite_commit_fill", "accent_default"),
        ("lite_commit_hover", "accent_hover"),
        ("lite_commit_pressed", "accent_pressed"),
        ("lite_commit_text", "text_inverse"),
    ):
        values.setdefault(key, values[role])
    lite_rules = """
        QPushButton:enabled { background: %(surface_control)s; border-color: %(border_default)s; }
        QPushButton[onboardingText="true"]:enabled {
            background: transparent; border-color: transparent;
        }
        QPushButton[onboardingText="true"]:hover:enabled { background: %(surface_hover)s; }
        QPushButton[onboardingText="true"]:pressed:enabled { background: %(surface_pressed)s; }
        QPushButton[onboardingText="true"]:focus:enabled { border-color: %(focus)s; }
        QPushButton:hover:enabled { background: %(surface_hover)s; border-color: %(border_strong)s; }
        QPushButton:pressed:enabled { background: %(surface_pressed)s; }
        QPushButton[role="primary"]:enabled {
            background: %(lite_commit_fill)s; border-color: %(lite_commit_fill)s; color: %(lite_commit_text)s;
        }
        QPushButton[role="primary"]:hover:enabled { background: %(lite_commit_hover)s; }
        QPushButton[role="primary"]:pressed:enabled { background: %(lite_commit_pressed)s; }
        QPushButton[role="danger"]:enabled { background: %(status_danger_soft)s; }
        QPushButton[shareAccepted="true"], QPushButton[shareCompleted="true"] {
            background: %(status_success_soft)s; border-color: %(status_success)s; color: %(status_success)s;
        }
        QPushButton:focus:enabled, QToolButton:focus:enabled { border-color: %(focus)s; }
        QWidget#libraryToolbar, QWidget#configSidebarSearch { border: none; }
        QWidget#liteVerdictSwitch {
            background: %(bg_library_search)s; border-radius: %(radius_control)spx;
        }
        #liteVerdictSwitch QPushButton { background: transparent; border: 1px solid transparent; padding: 4px 12px; }
        #liteVerdictSwitch QPushButton:hover { background: %(surface_hover)s; }
        #liteVerdictSwitch QPushButton:pressed { background: %(surface_pressed)s; }
        #liteVerdictSwitch QPushButton[role="undefined"]:checked { background: %(surface_pressed)s; }
        #liteVerdictSwitch QPushButton[role="keep"]:checked { background: %(status_success_soft)s; }
        #liteVerdictSwitch QPushButton[role="discard"]:checked { background: %(status_danger_soft)s; }
        #liteVerdictSwitch QPushButton:checked:hover { border-color: %(border_strong)s; }
        #liteVerdictSwitch QPushButton:checked:pressed { border-color: %(text_muted)s; }
        #liteVerdictSwitch QPushButton:focus { border-color: %(focus)s; }
        #liteVerdictSwitch QPushButton:disabled { color: %(text_disabled)s; }
        QLabel[role="liteGameHeading"] {
            font-size: %(font_section_heading)spx; font-weight: 600; color: %(text_primary)s;
        }
        QLabel[litePanelHeading="true"] { color: %(text_primary)s; }
        QPushButton#navigation:enabled {
            background: transparent; border: 1px solid transparent; border-radius: %(radius_control)spx;
            padding: 0 14px; min-height: 28px;
        }
        QPushButton#navigation:hover:enabled { background: %(surface_hover)s; }
        QPushButton#navigation:checked:enabled { background: %(accent_selection)s; color: %(text_primary)s; }
        QWidget[litePanelHeader="true"] QToolButton:focus,
        QToolButton[navUtilityStyle="ghost"]:focus { border: 1px solid %(focus)s; }
    """
    source = base + (lite_rules if lite else "")
    return source % values + _working_area_rules(source, values)


def _working_area_rules(source, values):
    # The shared template contains plain rule blocks with comma-separated selectors.
    source = re.sub(r"/\*.*?\*/", "", source, flags=re.S)
    overlays = {**values, **{role: values[token] for role, token in WORK_AREA_ROLES.items()}}
    # Subclass containers such as the Games stack also inherit QWidget's base fill.
    overlays["surface_workspace"] = values["work_fill"]
    rules = []
    for selectors, declarations in re.findall(r"([^{}]+)\{([^{}]+)\}", source):
        # Repeat competing color declarations with the same scope so their original
        # cascade still resolves transparent, focus, selection and semantic states.
        declarations = "".join(
            f"{declaration};" for declaration in declarations.split(";")
            if re.match(r"\s*(?:background|border|selection-)[\w-]*\s*:|\s*gridline-color\s*:", declaration)
        )
        if not declarations:
            continue
        scoped = [
            f"WorkAreaFrame {selector.strip()}"
            for selector in selectors.split(",")
            if not any(part in selector for part in (
                "QMenu", "QToolTip", "QComboBox QAbstractItemView", "WorkAreaFrame",
            ))
        ]
        if scoped:
            rules.append(f"{', '.join(scoped)} {{{declarations % overlays}}}")
    rules.append("""
        WorkAreaFrame QListWidget,
        WorkAreaFrame QWidget[role="panel"], WorkAreaFrame QWidget[role="outlinedGroup"],
        WorkAreaFrame QWidget#libraryToolbar, WorkAreaFrame QWidget#projectWorkspaceToolbar,
        WorkAreaFrame QWidget#configSidebarSearch,
        WorkAreaFrame QTabWidget::pane { background: %(work_fill)s; }
        WorkAreaFrame QListWidget[contentSurface="secondary"] { background: %(work_raised)s; }
        WorkAreaFrame QLineEdit[librarySearch="true"],
        WorkAreaFrame QWidget#liteVerdictSwitch { background: %(work_track)s; }
        WorkAreaFrame QSlider#volume::groove:horizontal { background: %(work_volume_track)s; }
        WorkAreaFrame QSlider#volume::sub-page:horizontal { background: %(work_volume_fill)s; }
        WorkAreaFrame QSlider#volume::handle:horizontal { background: %(text_secondary)s; }
        WorkAreaFrame QSlider#volume::handle:horizontal:hover { background: %(text_primary)s; }
        QMenu[slatePopup="true"], #slateComboPopup { background: %(surface_panel)s; }
        WorkAreaFrame QPushButton[role="undefined"]:checked,
        WorkAreaFrame #liteVerdictSwitch QPushButton[role="undefined"]:checked {
            background: %(work_active)s;
        }
    """ % values)
    return "\n".join(rules)


class ApplicationStyle(QProxyStyle):
    def polish(self, target):
        if isinstance(target, QMenu) and not target.property("slatePopup"):
            target.setProperty("slatePopup", True)
        elif isinstance(target, QAbstractItemView):
            # A combo owns its view through a private popup container.
            popup = target.parentWidget()
            if (popup is not None and isinstance(popup.parentWidget(), QComboBox)
                    and target.objectName() != "slateComboPopup"):
                target.setObjectName("slateComboPopup")
        return super().polish(target)

    def drawPrimitive(self, element, option, painter, widget=None):
        if element == QStyle.PrimitiveElement.PE_FrameFocusRect:
            if isinstance(widget, QCheckBox):
                return
            ancestor = widget if isinstance(widget, QAbstractItemView) else None
            while ancestor is not None:
                if isinstance(ancestor, QComboBox):
                    return
                ancestor = ancestor.parentWidget()
        super().drawPrimitive(element, option, painter, widget)

    def styleHint(self, hint, option=None, widget=None, returnData=None):
        if hint == QStyle.StyleHint.SH_ToolTip_WakeUpDelay:
            return 200
        if hint == QStyle.StyleHint.SH_ComboBox_Popup and isinstance(widget, QComboBox):
            return 0
        return super().styleHint(hint, option, widget, returnData)


def apply_lite_theme(window, application, mode):
    scheme = resolved_scheme(application, mode)
    window.theme_colors = LITE_SLATE if scheme == "dark" else THEMES["light"]
    window.work_area_colors = working_area_colors(window.theme_colors)
    window.setPalette(theme_palette(window.theme_colors))
    window.setStyleSheet(stylesheet(window.theme_colors, lite=True))
    if window.isVisible():
        apply_caption_colors(window, window.theme_colors)


def apply_theme(application, mode="light"):
    global ACTIVE_SCHEME, SYMBOL_FONT_FAMILY
    ACTIVE_SCHEME = resolved_scheme(application, mode)
    COLORS.clear()
    COLORS.update(THEMES[ACTIVE_SCHEME])
    for window in application.topLevelWidgets():
        if isinstance(window, QMainWindow) and not hasattr(window, "theme_colors"):
            window.work_area_colors = working_area_colors(COLORS)
    application.setProperty("appearanceMode", str(mode or "light").casefold())
    if not isinstance(application.style(), ApplicationStyle):
        application.setStyle(ApplicationStyle("Fusion"))
    available = set(QFontDatabase.families())
    family = next(
        (name for name in ("Segoe UI", "Inter", "Arial") if name in available), "sans-serif"
    )
    # Explicit coverage avoids Qt's expensive first-use font fallback for checklist glyphs.
    SYMBOL_FONT_FAMILY = next(
        (name for name in ("Segoe UI Symbol", "DejaVu Sans", "Apple Symbols") if name in available),
        family,
    )
    chinese_families = ("Microsoft YaHei UI", "Microsoft JhengHei UI")
    if not cjk_ui() and QLocale.system().territory() in {
        QLocale.Country.Taiwan,
        QLocale.Country.HongKong,
        QLocale.Country.Macau,
    }:
        chinese_families = tuple(reversed(chinese_families))
    chinese_families = [name for name in chinese_families if name in available]
    # Latin text keeps the English face in every language; Chinese glyphs fall back to YaHei UI.
    families = [family, *chinese_families]
    application_font = QFont()
    application_font.setFamilies(families)
    application.setPalette(theme_palette(COLORS))
    application.setStyleSheet(stylesheet())
    # The first application stylesheet can install a native font for item views.
    application.setFont(font(base=application_font))
    for window in application.topLevelWidgets():
        if isinstance(window, QMainWindow) and window.isVisible():
            apply_caption_colors(window, widget_colors(window))
    return ACTIVE_SCHEME


def theme_palette(colors):
    palette = QPalette()
    for name, token in {
        "Window": "surface_canvas",
        "WindowText": "text_primary",
        "Base": "surface_control",
        "AlternateBase": "surface_subtle",
        "Text": "text_primary",
        "Button": "surface_control",
        "ButtonText": "text_primary",
        "Highlight": "accent_selection",
        "HighlightedText": "text_primary",
        "PlaceholderText": "text_muted",
        "ToolTipBase": "component_tooltip",
        "ToolTipText": "component_tooltip_text",
        "Link": "accent_default",
    }.items():
        palette.setColor(getattr(QPalette.ColorRole, name), QColor(colors[token]))
    for name in ("Text", "WindowText", "ButtonText", "PlaceholderText"):
        palette.setColor(
            QPalette.ColorGroup.Disabled,
            getattr(QPalette.ColorRole, name),
            QColor(colors["text_disabled"]),
        )
    return palette


def symbol_text(text, size=None):
    style = f"font-family:'{SYMBOL_FONT_FAMILY}'"
    if size is not None:
        style += f"; font-size:{size}px"
    return f'<span style="{style}">{html.escape(text)}</span>'


def title_styles(
    card=False, on_video=False, library=False, compact_card=False, *, colors=None, game_color=None
):
    colors = COLORS if colors is None else colors
    small = FONT_SIZES["fullscreen_title_small"] if on_video else FONT_SIZES[
        "base" if library and not compact_card else "md"
    ]
    if on_video:
        large_role = "fullscreen_title"
    elif compact_card:
        large_role = "card_title"
    elif library:
        large_role = "library_title"
    else:
        large_role = "card_title" if card else "lg"
    large = FONT_SIZES[large_role]
    mainline_weight = 600 if compact_card else 700
    muted = colors["player_chrome_muted" if on_video else "text_muted"]
    secondary = colors["player_chrome_secondary" if on_video else "text_secondary"]
    primary = colors["player_chrome_text" if on_video else "text_primary"]
    prefix_color = game_color if not on_video else None
    prefix_weight = 600 if prefix_color else 400
    return {
        "prefix": f"color:{prefix_color or muted}; font-size:{small}px; font-weight:{prefix_weight}",
        "metadata": f"color:{secondary}; font-size:{small}px; font-weight:400",
        "separator": f"color:{muted}; font-size:{small}px; font-weight:400",
        "mainline": f"color:{primary}; font-size:{large}px; font-weight:{mainline_weight}",
    }
