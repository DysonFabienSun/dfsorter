import html
import sqlite3
from collections import Counter, defaultdict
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

from .config import has_review_metadata
from .config_store import GameFile
from .parsing import parse_command_details, preview_command_details
from .theme import COLORS, symbol_text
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

    def refresh_session_status(self, clips=None):
        window = self.window
        if clips is None:
            clips = {clip["clip_id"]: clip for clip in window.catalogue.clips()}
        session = window.catalogue.state("session")
        window.nav["Editing"].setEnabled(bool(session))
        window.remove_session_button.setEnabled(bool(session) and not window.atomic_edit)
        window.session_setup_heading.setText("Active session" if session else "No active session")
        window.session_setup_states.setCurrentIndex(0 if session else 1)
        window.session_counts.setVisible(
            bool(session) and window.current_panel == "Editing" and not window.atomic_edit
        )
        if window.atomic_edit:
            window.next_undefined_button.set_pulsing(False)
            window.session_position.clear()
            return
        if session:
            states = []
            decided = []
            for clip_id in session["ids"]:
                clip = clips[clip_id]
                verdict = clip["triage"] or "pending"
                states.append(
                    verdict if window.source_available(clip["source_path"]) else "unavailable"
                )
                decided.append(clip["triage"] is not None)
            counts = Counter(states)
            total = len(session["ids"])
            window.session_position.setText(f"{session['index'] + 1} / {total}")
            processed = sum(decided)
            rejected = sum(clips[clip_id]["triage"] == "discard" for clip_id in session["ids"])
            pending = total - processed
            remind_pending = bool(decided and decided[-1] and pending)
            window.next_undefined_button.set_pulsing(remind_pending)
            window.session_counts.setText(
                f"{processed}/{total} ({rejected} rejected)"
                + (
                    f' · <span style="color: {COLORS["status_danger"]}">'
                    f'{pending} still pending</span>'
                    if remind_pending else ""
                )
            )
            last_processed = max((index + 1 for index, value in enumerate(decided) if value), default=0)
            window.session_progress.set_states(states, processed, last_processed)
            window.session_verdicts.setText(
                f"{counts['keep']} Keep · {counts['discard']} Discard · "
                f"{counts['pending']} Pending"
                + (
                    f' · <span style="color: {COLORS["status_warning"]}">'
                    f'{counts["unavailable"]} Unavailable</span>'
                    if counts["unavailable"] else ""
                )
            )
        else:
            window.next_undefined_button.set_pulsing(False)
            window.session_position.clear()
            window.session_counts.clear()
            window.session_progress.set_states((), 0, 0)
            window.session_verdicts.clear()
            window.update_session_game_bar()

    def switch_editing_clip(self, clip_id):
        window = self.window
        window.completed_session_armed = False
        if window.atomic_edit:
            return
        if clip_id == window.current_id:
            return
        if not window.ensure_range_complete():
            window.library.blockSignals(True)
            for index in range(window.library.count()):
                item = window.library.item(index)
                if item.data(Qt.ItemDataRole.UserRole) == window.current_id:
                    window.library.setCurrentItem(item)
                    break
            window.library.blockSignals(False)
            return
        session = window.catalogue.state("session")
        window.catalogue.navigate(session["ids"].index(clip_id))
        for index in range(window.library.count()):
            item = window.library.item(index)
            item_id = item.data(Qt.ItemDataRole.UserRole)
            if item_id in {window.current_id, clip_id}:
                window.render_card(item, window.catalogue.clip(item_id))
            if item_id == clip_id:
                window.library.blockSignals(True)
                window.library.setCurrentItem(item)
                window.library.blockSignals(False)
        window.refresh_session_status()
        window.begin_page_transition("clip")
        window.load_clip(clip_id)

    def field_reminder_hovered(self, link):
        window = self.window
        window.field_reminder_hover = link.removeprefix("field:") if link.startswith("field:") else None
        window.field_reminder.setToolTip(
            window.field_reminder_tooltips.get(
                window.field_reminder_hover, window.field_reminder_default_tooltip
            )
        )

    @staticmethod
    def field_options_tooltip(game, key, state):
        label = html.escape(key.replace("_", " ").title())
        definition = game.fields.get(key, {})
        if definition.get("type") == "enum":
            values = definition["values"]
            aliases = defaultdict(list)
            for alias, canonical in definition.get("aliases", {}).items():
                aliases[canonical].append(alias)
            options = [
                html.escape(str(value))
                + (
                    " (" + ", ".join(
                        f"<i>{html.escape(alias)}</i>" for alias in aliases[value]
                    ) + ")"
                    if aliases[value]
                    else ""
                )
                for value in values
            ]
            columns = 4 if len(options) > 36 else 3 if len(options) > 20 else 2 if len(options) > 10 else 1
            if max(map(len, options)) > 28:
                columns = min(columns, 2)
            rows = (len(options) + columns - 1) // columns
            cells = [
                "<tr>" + "".join(
                    f'<td style="padding-right:12px; white-space:nowrap">{options[row + col * rows]}</td>'
                    if row + col * rows < len(options) else "<td></td>"
                    for col in range(columns)
                ) + "</tr>"
                for row in range(rows)
            ]
            details = f"Valid options ({len(values)}):<br><table>{''.join(cells)}</table>"
            if definition.get("multiple"):
                details += "<br>Multiple values can be entered in order."
        elif definition.get("type") == "freeform":
            prefixes = [key, *definition.get("prefixes", [])]
            details = "Free text. Use " + " or ".join(
                f"{html.escape(prefix)}:text" for prefix in prefixes
            ) + "."
            if definition.get("multiple"):
                details += " Repeat the prefix for multiple values."
        elif key == "kill":
            details = "Enter 0K, 1K, 2K, and so on."
        elif key == "clutch":
            details = "Enter 1v1, 1v2, 1v3, and so on."
        elif key == "rating":
            details = "Valid options: R1, R2, R3, R4, R5."
        elif key == "tag":
            details = 'Enter [TAG], tag:TAG, or tag:"text with spaces".'
        elif key == "mainline":
            details = "Enter text after the first -- separator."
        else:
            details = "Enter a value in the metadata command."
        return f"{html.escape(state)}<br><br><b>{label}</b><br>{details}"

    def render_field_reminder(self, clip, game):
        window = self.window
        window.update_range_warning()
        window.field_reminder.setVisible(window.current_panel == "Editing" and game is not None)
        if game is None:
            window.field_reminder.clear()
            window.field_reminder_hover = None
            window.field_reminder_tooltips = {}
            window.field_reminder_default_tooltip = ""
            window.field_reminder.setToolTip("")
            return
        state = "Saved metadata."
        inferred_fields = set()
        if window.command.text().strip():
            result, validation, _ = preview_command_details(
                window.command.text(),
                clip["game"],
                window.registry,
                existing_metadata=clip["metadata"],
            )
            patch = result.patch
            inferred_fields = {key for key, _value in result.inferred}
            clip = {
                **clip,
                **patch,
                "metadata": {**clip["metadata"], **patch.get("metadata", {})},
            }
            state = (
                "Command preview; press Enter to save."
                if validation == "valid"
                else "Partial command preview; finish or correct the command before saving."
            )
        window.field_reminder_default_tooltip = (
            state
            + " ✓ populated · ◇ inferred · ! suggested · o optional · x invalid for current configuration."
        )
        fields = game.review_fields
        entries = []
        window.field_reminder_tooltips = {
            key: window.field_options_tooltip(game, key, state) for key in fields
        }
        for key in fields:
            if key == "description":
                continue
            value = clip["metadata"].get(key) if key in game.fields else clip.get(key)
            missing = value in (None, "", [])
            valid = True
            if not missing:
                if key in {"kill", "clutch", "rating"}:
                    valid = type(value) is int and value >= (0 if key == "kill" else 1)
                    if key == "rating":
                        valid = valid and value <= 5
                elif key in game.fields:
                    definition = game.fields[key]
                    multiple = definition.get("multiple", False)
                    values = value if isinstance(value, list) else [value]
                    valid = isinstance(value, list) if multiple else isinstance(value, str)
                    valid = valid and all(
                        isinstance(entry, str) and bool(entry.strip()) for entry in values
                    )
                    if definition.get("type") == "enum":
                        valid = valid and all(
                            entry in definition.get("values", []) for entry in values
                        )
                else:
                    valid = isinstance(value, str)
            if not valid:
                mark, color = "x", "status_danger"
            elif key in inferred_fields:
                mark, color = (
                    symbol_text("◇", window.editing_bottom_size()),
                    "accent_default",
                )
            elif not missing:
                mark, color = symbol_text("✓"), "status_success"
            elif key in game.suggested_fields:
                mark, color = "!", "status_warning"
            else:
                mark, color = "o", "text_muted"
            entries.append(
                f'<a href="field:{key}" style="color:{COLORS[color]}; text-decoration:none">'
                f"{mark}&nbsp;{html.escape(key)}</a>"
            )
        window.field_reminder.setText(
            f'<span style="font-size:{window.editing_bottom_size()}px">'
            + " &nbsp; ".join(entries) + "</span>"
        )
        window.field_reminder.setToolTip(
            window.field_reminder_tooltips.get(
                window.field_reminder_hover, window.field_reminder_default_tooltip
            )
        )

    def edit(self, patch, **kwargs):
        window = self.window
        if window.current_panel == "Browse":
            return
        if window.current_panel != "Editing" or not window.current_id:
            return
        try:
            if window.atomic_edit:
                window.atomic_edit.draft = window.catalogue.draft_snapshot(
                    window.atomic_edit.draft, patch, editing=True,
                    auto_add_destination=window.auto_add_destination(), **kwargs
                )
            else:
                window.catalogue.patch(window.current_id, patch, editing=True,
                                     auto_add_destination=window.auto_add_destination(), **kwargs)
            window.render_clip()
        except (ValueError, OSError) as error:
            window.error(error)

    def submit(self):
        window = self.window
        if window.current_panel == "Browse":
            return
        if window.current_panel != "Editing" or not window.current_id:
            return
        text = window.command.text()
        try:
            clip = window.effective_clip()
            result = parse_command_details(
                text, clip["game"], window.registry, existing_metadata=clip["metadata"]
            )
            patch = result.patch
            if window.atomic_edit:
                window.atomic_edit.draft = window.catalogue.draft_snapshot(
                    window.atomic_edit.draft, patch, editing=True,
                    auto_add_destination=window.auto_add_destination()
                )
            else:
                window.catalogue.patch(window.current_id, patch, editing=True,
                                     auto_add_destination=window.auto_add_destination())
            if text.strip():
                history = window.atomic_edit.history if window.atomic_edit else window.history[window.current_id]
                history.append((text, result.inferred) if result.inferred else text)
                del history[:-3]
            window.command.clear()
            window.command_submitted_navigation = bool(text.strip())
            window.command_error.clear()
            window.command_error.hide()
            window.render_clip()
            window.command.setFocus()
            window.submit_resume = window.editing_paused()
            if text.strip():
                window.command_saved_timer.start()
            window.update_command_state()
        except ValueError as error:
            window.submit_resume = False
            window.command_submitted_navigation = False
            window.command_submitted_error = True
            window.update_command_state()
            window.error(error)

    def add_to_project_next(self):
        window = self.window
        if window.atomic_edit:
            return
        if window.current_panel == "Browse":
            return
        if not window.ensure_range_complete():
            return
        project_id = window.catalogue.state("review_destination")
        session = window.catalogue.state("session")
        if window.current_panel != "Editing" or not window.current_id or not project_id or not session:
            return
        try:
            window.catalogue.patch(window.current_id, {}, membership=(project_id, True))
            if session["index"] + 1 < len(session["ids"]):
                window.switch_editing_clip(session["ids"][session["index"] + 1])
            else:
                window.render_clip()
                window.statusBar().showMessage("Added to review destination — end of session.", 12000)
            window.review_mode()
        except (ValueError, OSError) as error:
            window.error(error)

    def advance_review(self, *, finish_completed=False):
        window = self.window
        if window.atomic_edit:
            window.save_atomic_edit()
            return
        if window.current_panel == "Browse":
            return
        if window.current_panel != "Editing" or not window.current_id:
            return
        if not window.ensure_range_complete():
            return
        if window.command.text():
            window.error(
                "Enter input mode if needed, then press Enter to submit existing commands first."
            )
            return
        session = window.catalogue.state("session")
        if not session or not session["ids"]:
            return
        clips = {clip["clip_id"]: clip for clip in window.catalogue.clips()}
        if all(clips[clip_id]["triage"] is not None for clip_id in session["ids"]):
            if finish_completed and window.completed_session_armed:
                try:
                    window.end_session()
                except (ValueError, OSError, sqlite3.Error) as error:
                    window.error(error)
            else:
                window.completed_session_armed = finish_completed
                window.show_session_complete()
            return
        window.completed_session_armed = False
        clip = window.catalogue.clip(window.current_id)
        if clip["triage"] != "discard":
            game = window.registry.game(clip["game"])
            if not game:
                window.error("Assign a configured game before Keep + Next, or explicitly Discard.")
                return
            if not has_review_metadata(clip, game):
                window.error("Cannot Keep + Next: add at least one metadata field or mainline")
                return
        try:
            if clip["triage"] != "discard":
                window.catalogue.patch(
                    window.current_id, {"triage": "keep"}, editing=True,
                    auto_add_destination=window.auto_add_destination(),
                )
            window.command_error.clear()
            window.command_error.hide()
            clips = {clip["clip_id"]: clip for clip in window.catalogue.clips()}
            next_id = next(
                (
                    clip_id
                    for clip_id in session["ids"][session["index"] + 1 :]
                    if clips[clip_id]["triage"] is None
                ),
                None,
            )
            if next_id is not None:
                window.switch_editing_clip(next_id)
            else:
                window.render_clip()
                window.refresh_session_status(clips)
                item = window.library.currentItem()
                if item is not None:
                    window.render_card(item, clips[window.current_id])
                unfinished = any(clips[clip_id]["triage"] is None for clip_id in session["ids"])
                window.completed_session_armed = finish_completed and not unfinished
                if unfinished:
                    window.statusBar().showMessage(
                        "No pending clips ahead — earlier Session clips remain pending.", 12000
                    )
                else:
                    window.show_session_complete()
            window.review_mode()
        except (ValueError, OSError) as error:
            window.error(error)

    def show_session_complete(self):
        window = self.window
        window.statusBar().showMessage(
            "Session complete — press Shift+Enter again to end the Session.", 12000
        )

    def remove_from_session(self):
        window = self.window
        if window.current_panel != "Editing" or window.atomic_edit or not window.current_id:
            return
        if not window.ensure_range_complete():
            return
        try:
            session = window.catalogue.remove_from_session(window.current_id)
        except (ValueError, OSError, sqlite3.Error) as error:
            window.error(error)
            return
        window.completed_session_armed = False
        if session is None:
            window.return_to_session_setup()
            return
        window.refresh_library()
        window.refresh_session_status()
        window.begin_page_transition("clip")
        window.load_clip(session["ids"][session["index"]])

    def navigate_next_undefined(self):
        window = self.window
        window.completed_session_armed = False
        if window.atomic_edit:
            return
        session = window.catalogue.state("session")
        if window.current_panel != "Editing" or not session:
            return
        clips = {clip["clip_id"]: clip for clip in window.catalogue.clips()}
        next_id = next(
            (
                clip_id
                for clip_id in session["ids"][session["index"] + 1 :]
                if clips[clip_id]["triage"] is None
            ),
            None,
        )
        if next_id is not None:
            window.switch_editing_clip(next_id)
        else:
            window.statusBar().showMessage("No pending clips ahead in this session.", 12000)

    def review_mode(self):
        window = self.window
        window.submit_resume = False
        window.player.setFocus()
        window.update_command_state()

    def rotate_tip(self):
        window = self.window
        if (
            window.current_panel != "Editing"
            or window.atomic_edit
            or not window.settings.get("editing_tips_enabled", True)
        ):
            window.tip_timer.stop()
            window.editing_tip.hide()
            return
        clip = window.effective_clip() if window.current_id else None
        message = window.tips.next(clip["game"] if clip else None)
        window.editing_tip.set_message(message)
        window.editing_tip.setVisible(bool(message))
        if message:
            window.tip_timer.start()
        else:
            window.tip_timer.stop()

    def update_tips_enabled(self):
        window = self.window
        if window.atomic_edit:
            window.tip_timer.stop()
            window.editing_tip.hide()
        elif window.settings.get("editing_tips_enabled", True):
            window.rotate_tip()
        else:
            window.tip_timer.stop()
            window.editing_tip.hide()

    def editing_bottom_size(self):
        window = self.window
        size = window.settings.get("editing_bottom_size", 12)
        return size if type(size) is int and size in (11, 12, 13) else 12

    def update_editing_bottom_size(self):
        window = self.window
        window.editing_tip.set_tip_size(window.editing_bottom_size())
        window.atomic_edit_notice.set_tip_size(window.editing_bottom_size())
        if window.current_panel == "Editing" and window.current_id:
            clip = window.effective_clip()
            window.render_field_reminder(clip, window.registry.game(clip["game"]))
