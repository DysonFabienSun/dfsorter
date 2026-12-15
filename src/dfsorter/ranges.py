import sqlite3

from PySide6.QtCore import QCoreApplication

from .theme import COLORS
from .widgets import icon

translate = QCoreApplication.translate


class RangeController:
    def __init__(self, window):
        self.window = window

    def has_pending_range(self):
        window = self.window
        return window.pending_in is not None or window.pending_out is not None

    def range_endpoints(self):
        window = self.window
        clip = window.range_clip()
        return (
            window.pending_in if window.pending_in is not None else clip["in_ms"],
            window.pending_out if window.pending_out is not None else clip["out_ms"],
        )

    def range_clip(self):
        window = self.window
        if window.current_panel == "Export":
            # The loaded preview owns pending endpoints even during a rejected row change.
            return window.export_player.loaded_clip
        return window.effective_clip() if window.current_id else None

    def ensure_range_complete(self):
        window = self.window
        if not window.has_pending_range():
            return True
        start, end = window.range_endpoints()
        if start is None:
            message = translate("ranges", "Set In to complete the range, or use Clear range.")
            tooltip = translate("ranges", "Set In to complete the range, or use Clear range, before leaving this clip.")
        elif end is None:
            message = translate("ranges", "Set Out to complete the range, or use Clear range.")
            tooltip = translate("ranges", "Set Out to complete the range, or use Clear range, before leaving this clip.")
        else:
            message = translate("ranges", "Set In earlier than Out to complete a valid range, or use Clear range.")
            tooltip = translate(
                "ranges", "Set In earlier than Out to complete a valid range, or use Clear range, before leaving this clip."
            )
        window.range_block_message = message
        window.update_range_warning()
        window.update_command_state()
        warning = (
            window.workspace.range_warning
            if window.current_panel == "Export"
            else window.range_warning
        )
        warning.setToolTip(tooltip)
        return False

    def update_range_warning(self):
        window = self.window
        clip = window.range_clip()
        start, end = window.range_endpoints() if clip else (None, None)
        has_endpoint = start is not None or end is not None
        missing = start is None or end is None
        visible = window.current_panel in {"Editing", "Export"} and bool(clip)
        visible = visible and has_endpoint and (missing or not 0 <= start < end)
        warning = window.workspace.range_warning if window.current_panel == "Export" else window.range_warning
        glyph = window.workspace.range_warning_icon if window.current_panel == "Export" else window.range_warning_icon
        glyph.setPixmap(icon("triangle-alert", COLORS["status_danger"], size=12).pixmap(12, 12))
        warning.setText(
            translate("ranges", "I/O not set") if missing else translate("ranges", "I/O invalid")
        )
        warning.setToolTip(
            translate("ranges", "Set both In and Out to complete the range.")
            if missing
            else translate("ranges", "In must be earlier than Out.")
        )
        warning.setVisible(visible)
        glyph.setVisible(visible)
        if not visible and getattr(window, "range_block_message", ""):
            window.range_block_message = ""
            window.update_command_state()

    def reset_pending_range(self):
        window = self.window
        window.pending_in = window.pending_out = None
        player = window.active_player()
        player.seek.pending_in = player.seek.pending_out = None
        player.seek.update()

    def mark_in(self):
        window = self.window
        window.mark_range_point("in")

    def mark_out(self):
        window = self.window
        window.mark_range_point("out")

    def mark_range_point(self, endpoint):
        window = self.window
        if window.current_panel == "Browse":
            window.browse.mark(endpoint)
            return
        if window.current_panel not in {"Editing", "Export"} or not window.range_clip():
            return
        player = window.active_player()
        position = player.media.position()
        if endpoint == "in":
            window.pending_in = player.seek.pending_in = position
        else:
            window.pending_out = player.seek.pending_out = position
        player.seek.update()
        start, end = window.range_endpoints()
        if start is None or end is None or not 0 <= start < end:
            window.ensure_range_complete()
            if window.atomic_edit:
                window.atomic_save_button.setEnabled(False)
            return
        window.save_range(start, end)

    def save_range(self, start, end):
        window = self.window
        if window.current_panel == "Browse":
            return
        if window.current_panel == "Export":
            clip = window.range_clip()
            if clip is None:
                return
            try:
                changed = window.catalogue.update_range(
                    clip["clip_id"], start, end, expected=(clip["in_ms"], clip["out_ms"])
                )
                if changed:
                    window.editing_histories.pop(clip["clip_id"], None)
                updated = window.catalogue.clip(clip["clip_id"])
                window.export_player.loaded_clip = updated
                window.workspace.clips = [updated if row["clip_id"] == clip["clip_id"] else row
                                        for row in window.workspace.clips]
                window.export_player.seek.marker_range = (start, end)
                window.reset_pending_range()
                window.update_range_warning()
                window.update_share_controls()
            except (ValueError, sqlite3.Error) as error:
                window.error(error)
            return
        try:
            if window.atomic_edit:
                window.atomic_edit.draft = window.catalogue.draft_snapshot(
                    window.atomic_edit.draft, {"in_ms": start, "out_ms": end}, editing=True
                )
            else:
                window.catalogue.patch(
                    window.current_id, {"in_ms": start, "out_ms": end}, editing=True
                )
            window.reset_pending_range()
            window.command_error.clear()
            window.command_error.hide()
            window.statusBar().clearMessage()
            window.render_clip()
        except (ValueError, OSError) as error:
            window.error(error)

    def clear_range(self):
        window = self.window
        if window.current_panel == "Browse":
            window.browse.clear_range()
            return
        if window.current_panel in {"Editing", "Export"} and window.range_clip():
            window.save_range(None, None)
