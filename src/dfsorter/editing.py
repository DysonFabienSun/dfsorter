from copy import deepcopy

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QMessageBox


class EditingPage:
    def __init__(self, window):
        self.window = window

    def editing_history(self):
        window = self.window
        return window.atomic_edit.edits if window.atomic_edit else window.editing_histories[window.current_id]

    def editing_state(self, clip_id, atomic=None):
        window = self.window
        snapshot = atomic.draft if atomic else window.catalogue.snapshot(clip_id)
        fields = (
            "clip_id", "game", "triage", "rating", "tag", "mainline", "description",
            "metadata", "in_ms", "out_ms",
        )
        return deepcopy({
            "snapshot": ({key: snapshot[0][key] for key in fields}, snapshot[1]),
            "pending": (window.pending_in, window.pending_out)
            if clip_id == window.current_id else (None, None),
            "history": atomic.history if atomic else window.history[clip_id],
        })

    def start_atomic_edit(self, clip_id, origin=None):
        from .ui import AtomicEditState

        window = self.window
        if window.atomic_edit:
            return
        if not window.ensure_range_complete():
            return
        if window.current_panel == "Export":
            window.workspace.remember()
        baseline = window.catalogue.snapshot(clip_id)
        baseline[1].sort()
        window.atomic_edit = AtomicEditState(
            clip_id,
            origin or window.current_panel,
            baseline,
            deepcopy(baseline),
            (
                window.library.horizontalScrollBar().value(),
                window.library.verticalScrollBar().value(),
            ),
        )
        window.atomic_edit.history = deepcopy(window.history[clip_id])
        window.current_id = clip_id
        window.panel("Editing")

    def atomic_changed(self):
        window = self.window
        return bool(
            window.atomic_edit
            and (window.atomic_edit.draft != window.atomic_edit.baseline or window.has_pending_range())
        )

    def can_save_atomic(self):
        window = self.window
        return (
            window.atomic_changed()
            and not window.command.text()
            and not window.has_pending_range()
        )

    def save_atomic_edit(self):
        window = self.window
        if not window.atomic_edit:
            return False
        if window.command.text():
            window.error("Submit the command with Enter before saving.")
            return False
        if not window.ensure_range_complete():
            return False
        if not window.atomic_changed():
            return False
        try:
            state = window.atomic_edit
            window.catalogue.commit_snapshot(state.baseline, state.draft)
            history = window.editing_histories[state.clip_id]
            if state.edits.undo_stack:
                previous = history.pending()
                if previous and previous.after != state.edits.undo_stack[0].before:
                    history.undo_stack.clear()
                history.undo_stack.extend(state.edits.undo_stack)
                history.redo_stack = state.edits.redo_stack
            window.history[state.clip_id] = deepcopy(state.history)
            window.atomic_edit = None
            window.current_id = None
            window.return_from_atomic_edit(state.origin, state.clip_id, state.scroll_position)
            return True
        except ValueError as error:
            window.error(error)
            return False

    def discard_atomic_edit(self):
        window = self.window
        if not window.atomic_edit:
            return None
        origin = window.atomic_edit.origin
        window.command.clear()
        window.atomic_edit = None
        window.current_id = None
        window.reset_pending_range()
        return origin

    def confirm_revert_atomic(self):
        window = self.window
        if not window.atomic_edit:
            return True
        dialog = QMessageBox(window)
        dialog.setWindowTitle("Discard single-clip changes?")
        dialog.setText("Discard all staged changes and leave single-clip Editing?")
        discard = dialog.addButton("Discard changes", QMessageBox.ButtonRole.DestructiveRole)
        cancel = dialog.addButton(QMessageBox.StandardButton.Cancel)
        dialog.setDefaultButton(cancel)
        dialog.exec()
        return dialog.clickedButton() is discard

    def revert_atomic_edit(self):
        window = self.window
        if not window.atomic_edit:
            return
        if (window.atomic_changed() or window.command.text()) and not window.confirm_revert_atomic():
            return
        clip_id = window.atomic_edit.clip_id
        scroll_position = window.atomic_edit.scroll_position
        origin = window.discard_atomic_edit()
        window.return_from_atomic_edit(origin, clip_id, scroll_position)

    def return_from_atomic_edit(self, origin, clip_id, scroll_position):
        window = self.window
        if origin == "Browse":
            window.browse_id = clip_id
            window.browse_selected_id = clip_id
        window.panel(origin)
        if window.current_panel != origin or origin not in {"Home", "Browse"}:
            return
        for index in range(window.library.count()):
            item = window.library.item(index)
            if item.data(Qt.ItemDataRole.UserRole) != clip_id:
                continue
            window.library.blockSignals(True)
            window.library.clearSelection()
            window.library.setCurrentItem(item)
            item.setSelected(True)
            window.library.blockSignals(False)
            break
        QTimer.singleShot(0, lambda: window.restore_library_scroll(scroll_position))
