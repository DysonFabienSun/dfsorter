import html
from copy import deepcopy

from PySide6.QtCore import Qt, QTimer
from PySide6.QtMultimedia import QMediaPlayer
from PySide6.QtWidgets import (
    QApplication,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QSpinBox,
    QTextEdit,
)

from .config_store import GameFile
from .parsing import preview_command_details
from .theme import COLORS
from .widgets import icon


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

    def remember_draft(self, text):
        window = self.window
        window.completed_session_armed = False
        window.cancel_named_value_registration()
        window.named_value_error = ""
        window.restored_command = None
        window.command_submitted_error = False
        window.command_submitted_navigation = False
        window.command_saved_timer.stop()
        window.command_error.clear()
        window.command_error.hide()
        if text:
            window.submit_resume = False
        if window.current_id:
            if not window.atomic_edit:
                window.drafts[window.current_id] = text
            clip = window.effective_clip()
            window.render_field_reminder(clip, window.registry.game(clip["game"]))
        window.update_command_state()
        if window.atomic_edit:
            window.atomic_save_button.setEnabled(window.can_save_atomic())

    def editing_paused(self):
        window = self.window
        return (
            window.current_panel == "Editing"
            and window.current_id is not None
            and not window.player.awaiting_frame
            and window.player.media.duration() > 0
            and window.player.media.mediaStatus() != QMediaPlayer.MediaStatus.InvalidMedia
            and window.player.media.playbackState() == QMediaPlayer.PlaybackState.PausedState
        )

    def command_focus_changed(self, old, new):
        window = self.window
        if hasattr(window, "config_editor"):
            window.config_editor.break_history_group()
        if old is window.command and new is not window.command:
            window.cancel_named_value_registration()
            window.submit_resume = False
            window.command_submitted_navigation = False
        window.update_command_state()

    def command_playback_changed(self, state):
        window = self.window
        window.submit_resume = False
        window.update_command_state()

    def update_command_state(self):
        window = self.window
        clip = window.effective_clip() if window.current_id else None
        game = window.registry.game(clip["game"]) if clip else None
        mainline_only = bool(clip and (game is None or not game.fields))
        window.command_mode.setVisible(mainline_only and window.current_panel == "Editing")
        window.command_mode.setText(
            "MAINLINE ONLY · " + ("No configured game" if game is None else "No game fields")
            + " · Description: -- mainline -- description"
        )
        window.command.setPlaceholderText(
            "Enter mainline, or -- mainline -- description" if mainline_only else
            game.command_example if game and game.command_example else "Enter clip metadata…"
        )
        if window.command.property("mainlineOnly") != mainline_only:
            window.command.setProperty("mainlineOnly", mainline_only)
            window.command.style().unpolish(window.command)
            window.command.style().polish(window.command)
            window.command.update()
        registration = window.named_value_registration
        if registration and (
            window.current_panel != "Editing" or not clip
            or registration["clip_id"] != window.current_id
            or registration["game"] != clip["game"]
        ):
            window.cancel_named_value_registration()
        window.command.set_ghost_context(
            window.settings.get("ghost_autocomplete_enabled", True),
            window.registry.game(clip["game"]) if clip else None,
        )
        focus = QApplication.focusWidget()
        state = "review"
        if window.current_panel == "Editing":
            if focus is window.command:
                state = "resume" if window.submit_resume and window.editing_paused() else "input"
            elif (
                window.editing_paused()
                and window.settings.get("paused_typing_enabled", True)
                and not isinstance(focus, (QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox))
                and not QApplication.activeModalWidget()
                and not QApplication.activePopupWidget()
            ):
                state = "paused"
        if window.command.property("commandState") != state:
            window.command.setProperty("commandState", state)
        validation, message, patch = "empty", "", {}
        if window.current_id:
            clip = window.effective_clip()
            result, validation, message = preview_command_details(
                window.command.text(),
                clip["game"],
                window.registry,
                submitted=window.command_submitted_error,
                existing_metadata=clip["metadata"],
            )
            patch = result.patch
        rating = (
            patch.get("rating")
            if validation == "valid" and window.current_panel == "Editing"
            else None
        )
        if window.rating.command_preview != rating:
            window.rating.command_preview = rating
            window.rating.update()
        window.rating_clear.setEnabled(rating is None)
        window.rating_clear.setIcon(icon("x" if rating is None else "clock"))
        window.rating_clear.setToolTip(
            "Clear rating" if rating is None else "Rating pending · press Enter"
        )
        window.rating_clear.setAccessibleName("Clear rating" if rating is None else "Rating pending")
        feedback = html.escape(message)
        if validation == "valid" and patch.get("tag"):
            candidate = patch["tag"]
            known = window.catalogue.tag_exists(candidate)
            label = "Known tag" if known else "New tag"
            label_color = COLORS["text_secondary" if known else "accent_default"]
            feedback = (
                f'<span style="color:{COLORS["text_primary"]}; font-weight:600">'
                f'[{html.escape(candidate)}]</span> '
                f'<span style="color:{label_color}">{label}</span>'
            )
        if validation == "empty":
            if window.command_saved_timer.isActive():
                validation, message = "saved", "Saved"
            if state == "resume":
                message = "Saved · Space to resume"
            elif state == "paused" and not message:
                message = "Type to enter commands"
            feedback = html.escape(message)
        if window.range_block_message:
            validation = "invalid"
            feedback = html.escape(window.range_block_message)
        if window.named_value_registration:
            candidate = window.named_value_registration["candidate"]
            feedback = (
                f'New {html.escape(candidate.field.replace("_", " "))}: '
                f'<u>{html.escape(candidate.value)}</u> · Tab to finalize · Enter to cancel'
            )
        elif validation == "valid" and window.current_panel == "Editing":
            candidate = window.named_value_candidate(result, clip)
            if candidate:
                feedback += (
                    ' · <b>Tab to add '
                    f'<u>{html.escape(candidate.value)}</u> to '
                    f'{html.escape(clip["game"])} config</b>'
                )
        if window.named_value_error:
            feedback += f' · {html.escape(window.named_value_error)}'
        window.command_feedback.setText(feedback)
        if window.command.property("validationState") != validation:
            window.command.setProperty("validationState", validation)
            window.command.style().unpolish(window.command)
            window.command.style().polish(window.command)
            window.command.update()

    def named_value_candidate(self, result, clip):
        window = self.window
        if not clip or not window.command.hasFocus() or window.command.hasSelectedText():
            return None
        game = window.registry.game(clip["game"])
        if game is None:
            return None
        cursor = window.command.cursorPosition()
        for candidate in result.freeform_values:
            identity = (game.name, candidate.field, candidate.value.casefold())
            resolved = game.values.get(candidate.value.casefold())
            if (
                identity not in window.suppressed_named_values
                and not (candidate.start <= cursor <= candidate.end)
                and not (resolved and resolved[0] == candidate.field)
            ):
                return candidate
        return None

    def cancel_named_value_registration(self):
        window = self.window
        registration = window.named_value_registration
        if registration:
            candidate = registration["candidate"]
            window.suppressed_named_values.add(
                (registration["game"], candidate.field, candidate.value.casefold())
            )
            window.named_value_registration = None
            window.named_value_error = ""

    def command_registration_changed(self, *_):
        window = self.window
        window.cancel_named_value_registration()
        window.named_value_error = ""
        window.update_command_state()

    def register_named_value(self):
        window = self.window
        if window.named_value_registration:
            registration = window.named_value_registration
            candidate = registration["candidate"]
            try:
                source = registration["source"]
                window.check_named_value_draft(source)
                draft = source.draft()
                definition = draft["fields"][candidate.field]
                if definition.get("type") != "freeform":
                    raise ValueError("The field is no longer freeform. Reload configurations.")
                definition.setdefault("values", []).append(candidate.value)
                source.save(draft, window.root / "configs/games")
            except (OSError, ValueError, KeyError, TypeError) as error:
                window.named_value_error = str(error)
            else:
                window.named_value_registration = None
                window.named_value_error = ""
                window.named_value_additions[registration["game"]] += 1
                window.config_editor.rebase_named_value(source.path.name, candidate)
                window.reload_configs()
                text = window.command.text()
                cursor = window.command.cursorPosition()
                start = candidate.start
                if text[start] in {'"', "'"}:
                    start += 1
                prefix_end = text.index(":", start, candidate.end) + 1
                window.command.setSelection(start, prefix_end - start)
                window.command.del_()
                window.command.setCursorPosition(
                    cursor - min(max(0, cursor - start), prefix_end - start)
                )
        else:
            clip = window.effective_clip()
            if not clip:
                return False
            result, validation, _ = preview_command_details(
                window.command.text(), clip["game"], window.registry,
                existing_metadata=clip["metadata"],
            )
            candidate = window.named_value_candidate(result, clip) if validation == "valid" else None
            if candidate is None or window.range_block_message:
                return False
            try:
                source = None
                for path in (window.root / "configs/games").glob("*.yaml"):
                    game_file = GameFile(path)
                    if (
                        isinstance(game_file.document, dict)
                        and game_file.document.get("name") == clip["game"]
                    ):
                        source = game_file
                        break
                if source is None:
                    raise ValueError("Game configuration could not be found.")
                window.check_named_value_draft(source)
                window.named_value_error = ""
                window.named_value_registration = {
                    "candidate": candidate, "game": clip["game"],
                    "clip_id": window.current_id, "source": source,
                }
            except (OSError, ValueError) as error:
                window.named_value_error = str(error)
        window.update_command_state()
        return True

    def check_named_value_draft(self, source):
        window = self.window
        editor = window.config_editor
        if editor.dirty and editor.source and editor.source.path == source.path:
            raise ValueError("Save or discard this game's Config draft before adding a named value.")

    def insert_command_separator(self):
        window = self.window
        start = (
            window.command.selectionStart()
            if window.command.hasSelectedText()
            else window.command.cursorPosition()
        )
        restore_space = False
        text = window.command.text()
        if "--" not in text and start == len(text) and not window.command.hasSelectedText():
            trimmed_end = len(text.rstrip(" "))
            restore_space = trimmed_end < start
            if restore_space:
                window.command.setSelection(trimmed_end, start - trimmed_end)
                start = trimmed_end
        separator = "-- " if start == 0 else " -- "
        window.command.insert(separator)
        window.command_separator_range = (start, start + len(separator), restore_space)
        window.command_separator_space_pending = True

    def refresh_shortcut_hint(self):
        window = self.window
        pairs = (
            [("Space", "Play/pause"), ("I/O", "Range"), ("Enter", "Metadata")]
            + (
                [("Shift+Enter", "Save and return")]
                if window.atomic_edit
                else [("Shift+Enter", "Verdict + next")]
            )
            + [("F", "Maximize"), ("?", "All shortcuts")]
        )
        key_style = f'color:{COLORS["text_primary"]}; font-weight:600'
        action_style = f'color:{COLORS["text_muted"]}'
        window.shortcut_hint.setText(
            " · ".join(
                f'<span style="{key_style}">{html.escape(key)}</span> '
                f'<span style="{action_style}">{html.escape(action)}</span>'
                for key, action in pairs
            )
        )
        window.shortcut_hint.setAccessibleName(
            ", ".join(f"{key}: {action}" for key, action in pairs)
        )
