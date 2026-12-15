from copy import deepcopy

from PySide6.QtCore import QCoreApplication, QTimer
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QInputDialog,
    QLabel,
    QPlainTextEdit,
    QVBoxLayout,
)

from .deletion import delete_original, delete_reviewed, preview, recycle_original
from .deletion_dialog import DeletionDialog
from .editing import editable_clip_id
from .unavailable_dialog import UnavailableClipsDialog

translate = QCoreApplication.translate


class ClipActions:
    def __init__(self, window):
        self.window = window

    def delete_rejected(self):
        window = self.window
        if (window.current_panel == "Browse" and not window.lite) or window.atomic_edit:
            return
        if window.worker is not None:
            window.error(translate("clip_actions", "Wait for the current operation to finish"))
            return
        window.background(
            lambda cancelled, progress: preview(
                window.catalogue, window.media_info, cancelled, progress
            ),
            lambda candidates: QTimer.singleShot(0, lambda: window.review_deletion(candidates)),
        )

    def manage_unavailable_clips(self):
        window = self.window
        if window.atomic_edit:
            return
        if window.worker is not None:
            window.error(translate("clip_actions", "Wait for the current operation to finish"))
            return
        dialog = UnavailableClipsDialog(window)
        dialog.exec()
        dialog.deleteLater()

    def review_deletion(self, candidates):
        window = self.window
        if window.current_panel == "Browse" and not window.lite:
            return
        if window.worker is not None:
            QTimer.singleShot(25, lambda: window.review_deletion(candidates))
            return
        dialog = DeletionDialog(candidates, window, recycle=window.lite)
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        reviewed = dialog.candidates
        dialog.deleteLater()
        if not accepted:
            return
        if window.lite and window.activities.busy():
            window.error(translate("clip_actions", "Wait for the current operation to finish"))
            return
        window.player.load(None)
        window.export_player.load(None)
        if window.lite and window.current_panel == "Browse":
            window.browse.player.load(None)

        def done(results):
            window.refresh_references()
            window.refresh_library()
            if window.current_id:
                window.player.load(window.effective_clip())
                window.render_clip()
            window.export_selection()
            report = QDialog(window)
            report.setWindowTitle(
                translate("clip_actions", "Recycle Bin results")
                if window.lite
                else translate("clip_actions", "Deletion results")
            )
            report.resize(850, 500)
            layout = QVBoxLayout(report)
            count = sum(status == "Deleted" for path, status in results)
            summary = (
                translate(
                    "clip_actions",
                    "Moved {count} of {count_2} reviewed originals to the Recycle Bin.",
                ).format(count=count, count_2=len(results))
                if window.lite
                else translate(
                    "clip_actions", "Deleted {count} of {count_2} reviewed originals."
                ).format(count=count, count_2=len(results))
            )
            layout.addWidget(
                QLabel(
                    translate("clip_actions", "{summary} Catalog records remain.").format(
                        summary=summary
                    )
                )
            )
            details = QPlainTextEdit()
            details.setReadOnly(True)
            details.setPlainText(
                "\n".join(
                    f"{translate('clip_actions', 'Moved to Recycle Bin') if window.lite and status == 'Deleted' else translate('deletion', 'Deleted') if status == 'Deleted' else status}: {path}"
                    for path, status in results
                )
            )
            layout.addWidget(details)
            close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
            close.rejected.connect(report.reject)
            layout.addWidget(close)
            report.exec()
            report.deleteLater()

        window.background(
            lambda cancelled, progress: delete_reviewed(
                window.catalogue, reviewed, remove=recycle_original if window.lite else delete_original,
                cancelled=cancelled, progress=progress, lite=window.lite,
            ),
            done,
        )

    def edit_tag(self):
        window = self.window
        if window.current_panel == "Browse":
            return
        try:
            clip = window.selected_clip()
        except ValueError as error:
            window.error(error)
            return
        value, accepted = QInputDialog.getText(
            window,
            translate("clip_actions", "Tag"),
            translate("clip_actions", "Optional tag"),
            text=clip["tag"] or "",
        )
        if accepted:
            if window.atomic_edit:
                window.edit({"tag": value or None})
                return
            window.catalogue.patch(clip["clip_id"], {"tag": value or None})
            if window.current_panel == "Editing":
                window.render_clip()
            else:
                window.refresh_library()

    def selected_clip(self):
        window = self.window
        clip_id = (
            window.current_id if window.current_panel == "Editing" else window.selected_id(window.library)
        )
        if not clip_id:
            raise ValueError(translate("clip_actions", "Select a clip first"))
        return window.effective_clip() if window.atomic_edit else window.catalogue.clip(clip_id)

    def change_game(self):
        window = self.window
        if window.current_panel == "Browse":
            return
        try:
            clip = window.selected_clip()
            options = [translate("clip_actions", "Unassigned"), *window.registry.games]
            name, accepted = QInputDialog.getItem(
                window,
                translate("clip_actions", "Change game"),
                translate("clip_actions", "New game"),
                options,
                editable=False,
            )
            game = None if name == "Unassigned" else name
            if (
                accepted
                and game != clip["game"]
                and window.confirm(
                    translate(
                        "clip_actions", "Changing game clears all game-specific metadata. Continue?"
                    )
                )
            ):
                if window.atomic_edit:
                    window.atomic_edit.draft = window.catalogue.draft_snapshot(
                        window.atomic_edit.draft,
                        {"game": game, "metadata": {}},
                        replace_metadata=True,
                    )
                else:
                    window.catalogue.patch(
                        clip["clip_id"], {"game": game, "metadata": {}}, replace_metadata=True
                    )
                window.refresh_library()
                if window.current_panel == "Editing":
                    window.render_clip()
        except ValueError as error:
            window.error(error)

    def reset_metadata(self):
        window = self.window
        if window.current_panel == "Browse":
            return
        try:
            clip = window.selected_clip()
            if window.confirm(
                translate(
                    "clip_actions",
                    "Reset notes, structured metadata, triage, rating and range? Source, game and project memberships stay unchanged.",
                )
            ):
                reset_patch = {
                        "metadata": {},
                        "mainline": None,
                        "description": None,
                        "tag": None,
                        "triage": None,
                        "rating": None,
                        "in_ms": None,
                        "out_ms": None,
                    }
                if window.atomic_edit:
                    window.atomic_edit.draft = window.catalogue.draft_snapshot(
                        window.atomic_edit.draft, reset_patch, replace_metadata=True
                    )
                else:
                    window.catalogue.patch(
                        clip["clip_id"], reset_patch, replace_metadata=True
                    )
                window.reset_pending_range()
                window.refresh_library()
                if window.current_panel == "Editing":
                    window.render_clip()
        except ValueError as error:
            window.error(error)

    def set_lite_fields(self, clip_id, patch):
        window = self.window
        if not window.lite or window.current_panel != "Browse" or not clip_id or clip_id != window.browse_id:
            return False
        if patch.keys() - {"mainline", "triage"}:
            raise ValueError(translate("clip_actions", "Unsupported Lite clip field"))
        try:
            snapshot = window.catalogue.snapshot(clip_id)
            draft = window.catalogue.draft_snapshot(snapshot, patch)
            if window.catalogue.commit_snapshot(snapshot, draft):
                window.browse.retained_id = clip_id
                window.refresh_references()
                window.refresh_library()
            return True
        except (ValueError, OSError) as error:
            window.error(error)
            return False

    def update_history_controls(self):
        window = self.window
        for clip_id in window.catalogue.invalidated_clip_histories:
            window.editing_histories.pop(clip_id, None)
        window.catalogue.invalidated_clip_histories.clear()
        history = None
        if window.current_panel == "Config" and hasattr(window, "config_editor"):
            history = window.config_editor.edit_history()
        elif clip_id := editable_clip_id(window):
            history = window.editing_history(clip_id)
        elif window.current_panel == "Export" and hasattr(window, "workspace"):
            coordinator = window.workspace.history()
            history = coordinator.sync() if coordinator else None
        window.undo_button.setEnabled(bool(history and history.undo_stack))
        window.redo_button.setEnabled(bool(history and history.redo_stack))
        for action in getattr(window, "browse_write_actions", []):
            action.setEnabled(
                window.current_panel != "Browse"
                and (
                    not window.atomic_edit
                    or action.text()
                    in {translate("ui", "Reset clip metadata…"), translate("ui", "Edit tag…")}
                )
            )

    def undo(self, redo=False):
        window = self.window
        window.completed_session_armed = False
        if window.current_panel == "Export":
            window.workspace.undo(redo)
            return
        if window.current_panel == "Config":
            window.config_editor.undo(redo)
            return
        clip_id = editable_clip_id(window)
        if not clip_id:
            return
        browsing = window.current_panel == "Browse"
        history = window.editing_history(clip_id)
        operation = history.pending(redo)
        if operation is None:
            return
        expected = deepcopy(operation.before if redo else operation.after)
        target = deepcopy(operation.after if redo else operation.before)
        current = window.editing_state(clip_id, window.atomic_edit)
        for state in (expected, target, current):
            clip = state["snapshot"][0]
            game = window.registry.game(clip["game"])
            if game:
                clip["game"] = game.name
        if current != expected:
            history.undo_stack.clear()
            history.redo_stack.clear()
            window.update_history_controls()
            window.error(
                translate(
                    "clip_actions",
                    "Clip state changed outside this history; previous edits can no longer be undone.",
                )
            )
            return
        try:
            snapshot = window.catalogue.snapshot(clip_id) if browsing else window.effective_snapshot()
            restored = (dict(snapshot[0], **target["snapshot"][0]), target["snapshot"][1])
            if window.atomic_edit:
                window.atomic_edit.draft = deepcopy(restored)
                window.atomic_edit.history = deepcopy(target["history"])
            else:
                window.catalogue.commit_snapshot(snapshot, restored)
                window.history[clip_id] = deepcopy(target["history"])
            history.finish(redo)
            if browsing:
                window.browse.retained_id = clip_id
                window.refresh_references()
                window.refresh_library()
                return
            window.pending_in, window.pending_out = target["pending"]
            window.player.seek.pending_in, window.player.seek.pending_out = target["pending"]
            if operation.command:
                if not redo and not window.command.text():
                    window.command.setText(operation.command)
                    window.restored_command = (window.current_id, operation.command)
                elif redo and window.restored_command == (window.current_id, operation.command):
                    window.command.clear()
            window.range_block_message = ""
            window.command_error.clear()
            window.command_error.hide()
            window.submit_resume = False
            window.command_saved_timer.stop()
            window.refresh_references()
            window.refresh_library()
            window.render_clip()
        except (ValueError, OSError) as error:
            window.error(error)

    def refresh_after_config_reload(self):
        window = self.window
        window.refresh_references()
        window.refresh_library()
        if window.current_panel == "Editing" and window.current_id:
            window.render_clip()
