import html
import sqlite3
from collections import Counter, defaultdict
from copy import deepcopy
from dataclasses import dataclass
from dataclasses import field as dataclass_field
from functools import wraps
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QEvent, Qt, QTimer
from PySide6.QtGui import QTextDocument
from PySide6.QtMultimedia import QMediaPlayer
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from .command_input import CommandInput
from .config import has_review_metadata, source_fallback, title
from .config_store import GameFile
from .history import EditHistory
from .parsing import parse_command_details, preview_command_details
from .playback import Player
from .theme import COLORS, SIZES, help_text, role, symbol_text, title_styles, widget_colors
from .tips import TipWidget
from .ui_menus import ProjectMembershipMenu
from .widgets import PanelHeader, Rating, TextBaselineLayout, button, icon, page, tag_prefix, tool

translate = QCoreApplication.translate


def editable_clip_id(window):
    if window.current_panel == "Editing":
        return window.current_id
    if window.lite and window.current_panel == "Browse":
        return window.browse_id
    return None


def editing_action(function):
    """Record one user action, including nested edits and navigation after a verdict."""
    @wraps(function)
    def record(self, *args, **kwargs):
        clip_id = editable_clip_id(self)
        outer = clip_id is not None and self._editing_action_depth == 0
        if outer and function.__name__ != "advance_review":
            self.completed_session_armed = False
        if outer:
            atomic = self.atomic_edit
            history = self.editing_history(clip_id)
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


class EditingChecklist(QWidget):
    def __init__(self, fields, tip, atomic_notice, tips):
        super().__init__()
        self.fields = fields
        self.tip = tip
        self.tips = tips
        self.rows = QVBoxLayout(self)
        self.rows.setContentsMargins(0, 0, 0, 0)
        self.rows.setSpacing(4)
        self.inline = QHBoxLayout()
        self.inline.setSpacing(12)
        self.inline.addWidget(fields)
        self.inline.addWidget(tip, 1)
        self.inline.addWidget(atomic_notice, 1)
        self.rows.addLayout(self.inline)

    def event(self, event):
        if event.type() in (QEvent.Type.Resize, QEvent.Type.LayoutRequest):
            self.reflow_tip()
        return super().event(event)

    def reflow_tip(self):
        field_width = 0 if self.fields.isHidden() else self.fields.sizeHint().width() + self.inline.spacing()
        tip_width = max((self.tip.required_width(entry[3]) for entry in self.tips), default=0)
        stacked = not self.tip.isHidden() and self.width() < field_width + tip_width
        if stacked == self.tip.word_wrap:
            return
        self.tip.set_word_wrap(stacked)
        if stacked:
            self.inline.removeWidget(self.tip)
            self.rows.insertWidget(0, self.tip)
        else:
            self.rows.removeWidget(self.tip)
            self.inline.insertWidget(1, self.tip, 1)


class EditingPage:
    def __init__(self, window):
        self.window = window

    def editing_history(self, clip_id=None):
        window = self.window
        return window.atomic_edit.edits if window.atomic_edit else window.editing_histories[
            clip_id if clip_id is not None else window.current_id
        ]

    def editing_state(self, clip_id, atomic=None):
        window = self.window
        snapshot = atomic.draft if atomic else window.catalogue.snapshot(clip_id)
        fields = (
            "clip_id", "game", "triage", "rating", "tag", "mainline", "description",
            "metadata", "in_ms", "out_ms",
        )
        browsing = window.lite and window.current_panel == "Browse"
        return deepcopy({
            "snapshot": ({key: snapshot[0][key] for key in fields}, snapshot[1]),
            "pending": (window.pending_in, window.pending_out)
            if not browsing and clip_id == window.current_id else (None, None),
            "history": atomic.history if atomic else window.history[clip_id],
        })

    def start_atomic_edit(self, clip_id, origin=None):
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
            window.error(translate("editing", "Submit the command with Enter before saving."))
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
        dialog.setWindowTitle(translate("editing", "Discard single-clip changes?"))
        dialog.setText(translate("editing", "Discard all staged changes and leave single-clip Editing?"))
        discard = dialog.addButton(translate("editing", "Discard changes"), QMessageBox.ButtonRole.DestructiveRole)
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
            translate("editing", "MAINLINE ONLY · No configured game · Description: -- mainline -- description")
            if game is None else
            translate("editing", "MAINLINE ONLY · No game fields · Description: -- mainline -- description")
        )
        window.command.setPlaceholderText(
            translate("editing", "Enter mainline, or -- mainline -- description") if mainline_only else
            game.command_example if game and game.command_example else translate("editing", "Enter clip metadata…")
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
            translate("editing", "Clear rating") if rating is None else translate("editing", "Rating pending · press Enter")
        )
        window.rating_clear.setAccessibleName(translate("editing", "Clear rating") if rating is None else translate("editing", "Rating pending"))
        feedback = html.escape(message)
        if validation == "valid" and patch.get("tag"):
            candidate = patch["tag"]
            known = window.catalogue.tag_exists(candidate)
            label = translate("editing", "Known tag") if known else translate("editing", "New tag")
            label_color = COLORS["text_secondary" if known else "accent_default"]
            feedback = (
                f'<span style="color:{COLORS["text_primary"]}; font-weight:600">'
                f'[{html.escape(candidate)}]</span> '
                f'<span style="color:{label_color}">{label}</span>'
            )
        if validation == "empty":
            if window.command_saved_timer.isActive():
                validation, message = "saved", translate("editing", "Saved")
            if state == "resume":
                message = translate("editing", "Saved · Space to resume")
            elif state == "paused" and not message:
                message = translate("editing", "Type to enter commands")
            feedback = html.escape(message)
        if window.range_block_message:
            validation = "invalid"
            feedback = html.escape(window.range_block_message)
        if window.named_value_registration:
            candidate = window.named_value_registration["candidate"]
            feedback = (
                translate("editing", "New {field}: <u>{value}</u> · Tab to finalize · Enter to cancel")
                .format(field=html.escape(candidate.field.replace("_", " ")), value=html.escape(candidate.value))
            )
        elif validation == "valid" and window.current_panel == "Editing":
            candidate = window.named_value_candidate(result, clip)
            if candidate:
                feedback += (
                    ' · <b>' + translate("editing", "Tab to add <u>{value}</u> to {game} config").format(
                        value=html.escape(candidate.value), game=html.escape(clip["game"]),
                    ) + "</b>"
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
                    raise ValueError(translate("editing", "The field is no longer freeform. Reload configurations."))
                definition.setdefault("values", []).append(candidate.value)
                source.save(draft, window.root / "configs/games")
            except (OSError, ValueError, KeyError, TypeError) as error:
                window.named_value_error = str(error)
            else:
                window.named_value_registration = None
                window.named_value_error = ""
                window.named_value_additions[registration["game"]] += 1
                window.config_editor.rebase_named_value(source.path.name, candidate)
                window.reload_configs(saved_source=source)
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
                    raise ValueError(translate("editing", "Game configuration could not be found."))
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
            raise ValueError(translate("editing", "Save or discard this game's Config draft before adding a named value."))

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
            [
                ("Space", translate("editing", "Play/pause")),
                ("I/O", translate("editing", "Range")),
                ("Enter", translate("editing", "Metadata")),
            ]
            + (
                [("Shift+Enter", translate("editing", "Save and return"))]
                if window.atomic_edit
                else [("Shift+Enter", translate("editing", "Verdict + next"))]
            )
            + [("F", translate("editing", "Maximize")), ("?", translate("editing", "All shortcuts"))]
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
            ", ".join(translate("editing", "{key}: {action}").format(key=key, action=action) for key, action in pairs)
        )

    def refresh_session_status(self, clips=None):
        window = self.window
        if clips is None:
            clips = {clip["clip_id"]: clip for clip in window.catalogue.clips()}
        session = window.catalogue.state("session")
        session_ids = session["ids"] if session else ()
        decided = [clips[clip_id]["triage"] is not None for clip_id in session_ids]
        processed, total = sum(decided), len(session_ids)
        window.update_review_navigation(processed, total)
        window.remove_session_button.setEnabled(bool(session) and not window.atomic_edit)
        window.session_setup_heading.setText(translate("editing", "Review Queue") if session else translate("editing", "No review in progress"))
        window.session_page.set_active(bool(session))
        window.session_counts.setVisible(
            bool(session) and window.current_panel == "Editing" and not window.atomic_edit
        )
        if window.atomic_edit:
            window.next_undefined_button.set_pulsing(False)
            window.session_position.clear()
            return
        if session:
            states = []
            for clip_id in session_ids:
                clip = clips[clip_id]
                verdict = clip["triage"] or "pending"
                states.append(
                    verdict if window.source_available(clip["source_path"]) else "unavailable"
                )
            counts = Counter(states)
            window.session_position.setText(f"{session['index'] + 1} / {total}")
            rejected = sum(clips[clip_id]["triage"] == "discard" for clip_id in session_ids)
            pending = total - processed
            remind_pending = bool(decided and decided[-1] and pending)
            window.next_undefined_button.set_pulsing(remind_pending)
            window.session_counts.setText(
                translate("editing", "{processed}/{total} ({rejected} rejected)").format(
                    processed=processed, total=total, rejected=rejected,
                )
                + (
                    f' · <span style="color: {COLORS["status_danger"]}">'
                    + translate("editing", "{count} still pending").format(count=pending) + "</span>"
                    if remind_pending else ""
                )
            )
            last_processed = max((index + 1 for index, value in enumerate(decided) if value), default=0)
            window.session_progress.set_states(states, processed, last_processed)
            window.session_verdicts.setText(
                translate("editing", "{keep} Keep · {discard} Discard · {pending} Pending").format(
                    keep=counts["keep"], discard=counts["discard"], pending=counts["pending"],
                )
                + (
                    f' · <span style="color: {COLORS["status_warning"]}">'
                    + translate("editing", "{count} Unavailable").format(count=counts["unavailable"]) + "</span>"
                    if counts["unavailable"] else ""
                )
            )
        else:
            window.next_undefined_button.set_pulsing(False)
            window.session_position.clear()
            window.session_counts.clear()
            window.session_progress.set_states((), 0, 0)
            window.session_verdicts.clear()
            window.update_session_queue()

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
            details = (translate("editing", "Valid options ({count}):").format(count=len(values))
                       + "<br><table>" + "".join(cells) + "</table>")
            if definition.get("multiple"):
                details += "<br>" + translate("editing", "Multiple values can be entered in order.")
        elif definition.get("type") == "freeform":
            prefixes = [key, *definition.get("prefixes", [])]
            choices = translate("editing", " or ").join(f"{html.escape(prefix)}:text" for prefix in prefixes)
            details = translate("editing", "Free text. Use {choices}.").format(choices=choices)
            if definition.get("multiple"):
                details += translate("editing", " Repeat the prefix for multiple values.")
        elif key == "kill":
            details = translate("editing", "Enter 0K, 1K, 2K, and so on.")
        elif key == "clutch":
            details = translate("editing", "Enter 1v1, 1v2, 1v3, and so on.")
        elif key == "rating":
            details = translate("editing", "Valid options: R1, R2, R3, R4, R5.")
        elif key == "tag":
            details = translate("editing", 'Enter [TAG], tag:TAG, or tag:"text with spaces".')
        elif key == "mainline":
            details = translate("editing", "Enter text after the first -- separator.")
        else:
            details = translate("editing", "Enter a value in the metadata command.")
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
        state = translate("editing", "Saved metadata.")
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
                translate("editing", "Command preview; press Enter to save.")
                if validation == "valid"
                else translate("editing", "Partial command preview; finish or correct the command before saving.")
            )
        window.field_reminder_default_tooltip = (
            state
            + translate("editing", " ✓ populated · ◇ inferred · ! suggested · o optional · x invalid for current configuration.")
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
                window.notifications.message(translate("editing", "Added to review destination — end of review."))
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
                translate("editing", "Enter input mode if needed, then press Enter to submit existing commands first.")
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
                window.error(translate("editing", "Assign a configured game before Keep + Next, or explicitly Discard."))
                return
            if not has_review_metadata(clip, game):
                window.error(translate("editing", "Cannot Keep + Next: add at least one metadata field or mainline"))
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
                    window.notifications.message(
                        translate("editing", "No pending clips ahead — earlier clips in this review remain pending.")
                    )
                else:
                    window.show_session_complete()
            window.review_mode()
        except (ValueError, OSError) as error:
            window.error(error)

    def show_session_complete(self):
        window = self.window
        window.notifications.message(
            translate("editing", "Review complete — press Shift+Enter again to end the review.")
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
            window.notifications.message(translate("editing", "No pending clips ahead in this review."))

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

    def build_header(self):
        window = self.window
        window.session_header = PanelHeader(
            translate("editing", "Review queue"), window.library_panel, glyph="list-todo"
        )
        window.session_heading = window.session_header.label
        window.session_position = window.session_header.summary
        window.next_undefined_button = tool(
            "list-todo",
            translate("editing", "Next pending clip"),
            window.navigate_next_undefined,
            pulsing=True,
        )
        window.next_undefined_button.setProperty("sessionAction", True)
        window.session_header.add_action(window.next_undefined_button)
        window.session_header.hide()

    def build_footer(self, left_layout):
        window = self.window
        window.session_counts = QLabel()
        window.session_counts.setWordWrap(True)
        window.session_counts.setAccessibleName(translate("editing", "Review clip counts"))
        window.session_counts.setContentsMargins(8, 0, 5, 0)
        role(window.session_counts, "secondary")
        window.session_counts.hide()
        left_layout.addWidget(window.session_counts)

    def build(self):
        window = self.window
        editing = window.pages["Editing"][1]
        window.player = Player(window.settings)
        window.player.volume_changed.connect(window.set_playback_volume)
        window.player.previous.connect(lambda: window.navigate(-1))
        window.player.next.connect(lambda: window.navigate(1))
        editing.addWidget(window.player, 1)
        title_row = TextBaselineLayout()
        window.working_title = QLabel()
        window.working_title.setWordWrap(True)
        window.working_title.setTextFormat(Qt.TextFormat.RichText)
        window.working_title.setObjectName("workingTitle")
        title_row.addWidget(window.working_title, 1)
        window.atomic_save_button = button(
            translate("editing", "Save and return to clip"), lambda: window.save_atomic_edit()
        )
        window.atomic_revert_button = button(translate("editing", "Revert"), window.revert_atomic_edit)
        role(window.atomic_revert_button, "danger")
        window.atomic_save_button.hide()
        window.atomic_revert_button.hide()
        title_row.addWidget(window.atomic_save_button, 0, Qt.AlignmentFlag.AlignVCenter)
        title_row.addWidget(window.atomic_revert_button, 0, Qt.AlignmentFlag.AlignVCenter)
        title_row.align_to(
            window.working_title, controls=(window.atomic_save_button, window.atomic_revert_button)
        )
        editing.addLayout(title_row)
        window.filename = QLabel()
        role(window.filename, "secondary")
        window.filename.setWordWrap(True)
        editing.addWidget(window.filename)
        window.clip_status = QLabel()
        role(window.clip_status, "secondary")
        window.clip_status.setWordWrap(True)
        editing.addWidget(window.clip_status)
        window.membership_button = QPushButton(translate("editing", "Projects"))
        window.membership_button.setToolTip(translate("editing", "Current clip memberships · Select one or more projects"))
        window.membership_menu = ProjectMembershipMenu(window.membership_button)
        window.membership_menu.collectionRequested.connect(window.toggle_project_collection)
        window.membership_menu.aboutToShow.connect(window.show_memberships)
        window.membership_button.setMenu(window.membership_menu)
        window.auto_collect_enabled = False
        triage = QHBoxLayout()
        window.triage_buttons = {}
        for text, state in [(translate("editing", "Keep"), "keep"), (translate("editing", "Discard"), "discard"), (translate("editing", "Pending"), None)]:
            control = button(text, lambda checked=False, state=state: window.edit({"triage": state}))
            control.setCheckable(True)
            role(control, state or "undefined")
            if state == "keep":
                control.setToolTip(translate("editing", "Mark clip as Keep"))
            elif state == "discard":
                control.setToolTip(translate("editing", "Mark clip as Discard · Backspace in review mode"))
            elif state is None:
                control.setToolTip(translate("editing", "Clear verdict and mark as pending"))
            window.triage_buttons[state] = control
            triage.addWidget(control)
        triage.addWidget(button(translate("editing", "Change game"), window.change_game))
        triage.addWidget(window.membership_button)
        window.remove_session_button = button(translate("editing", "Remove from review"), window.remove_from_session)
        window.remove_session_button.setToolTip(translate("editing", "Remove the current clip from the review"))
        triage.addWidget(window.remove_session_button)
        triage.addStretch()
        editing.addLayout(triage)
        stars = QHBoxLayout()
        window.rating = Rating()
        window.rating.changed.connect(lambda value: window.edit({"rating": value}))
        stars.addWidget(window.rating)
        window.rating_clear = tool("x", translate("editing", "Clear rating"), lambda: window.edit({"rating": None}))
        stars.addWidget(window.rating_clear)
        stars.addStretch()
        stars.addWidget(tool("circle-help", translate("editing", "Review shortcuts") + " · ?", window.show_shortcuts))
        editing.addLayout(stars)
        window.structured = QLabel()
        window.structured.setObjectName("muted")
        window.structured.setWordWrap(True)
        editing.addWidget(window.structured)
        window.description = QLabel()
        window.description.setTextFormat(Qt.TextFormat.PlainText)
        window.description.setWordWrap(True)
        window.description.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        window.description.setAccessibleName(translate("editing", "Description"))
        window.description.hide()
        editing.addWidget(window.description)
        controls = window.player.controls
        for name, label, callback in (
            ("list-start", translate("editing", "Set In") + " · I", window.mark_in),
            ("list-end", translate("editing", "Set Out") + " · O", window.mark_out),
            ("brackets", translate("editing", "Clear range"), window.clear_range),
            ("share-2", translate("editing", "Share"), window.share),
        ):
            control = tool(name, label, callback)
            if name == "share-2":
                window.edit_share_button = control
            controls.addWidget(control)
        project_separator = QWidget()
        project_separator.setFixedSize(1, 20)
        role(project_separator, "divider")
        controls.addWidget(project_separator, 0, Qt.AlignmentFlag.AlignVCenter)
        window.add_project_next = tool(
            "folder-plus",
            translate("editing", "Add to project + Next · Ctrl+Enter (review mode)"),
            window.add_to_project_next,
        )
        window.add_project_next.setEnabled(False)
        controls.addWidget(window.add_project_next)

    def build_command_area(self, center_layout):
        window = self.window
        window.command_area, command_layout = page()
        window.command_area.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        padding = SIZES["panel_padding"]
        command_layout.setContentsMargins(padding, 8 + window.fontMetrics().lineSpacing(), padding, padding)
        command_layout.setSpacing(4)
        window.command_history = QLabel()
        window.command_history.setTextFormat(Qt.TextFormat.RichText)
        role(window.command_history, "muted")
        window.command_history.setWordWrap(True)
        window.command_history.hide()
        command_layout.addWidget(window.command_history)
        window.shortcut_hint = QLabel()
        window.shortcut_hint.setTextFormat(Qt.TextFormat.RichText)
        role(window.shortcut_hint, "helper")
        window.shortcut_hint.setWordWrap(True)
        command_layout.addWidget(window.shortcut_hint)
        window.command_mode = QLabel()
        role(window.command_mode, "secondary")
        window.command_mode.setWordWrap(True)
        window.command_mode.hide()
        command_layout.addWidget(window.command_mode)
        window.command = CommandInput()
        window.command.setObjectName("command")
        window.command.textChanged.connect(window.remember_draft)
        window.command.cursorPositionChanged.connect(window.command_registration_changed)
        window.command.selectionChanged.connect(window.command_registration_changed)
        window.command.setPlaceholderText(translate("editing", "Enter clip metadata…"))
        window.command_separator_range = None
        window.command_separator_space_pending = False
        window.command_submitted_error = False
        window.command_submitted_navigation = False
        window.command_saved_timer = QTimer(window)
        window.command_saved_timer.setSingleShot(True)
        window.command_saved_timer.setInterval(1200)
        window.command_saved_timer.timeout.connect(window.update_command_state)
        command_layout.addWidget(window.command)
        window.command_feedback = QLabel()
        window.command_feedback.setTextFormat(Qt.TextFormat.RichText)
        window.command_feedback.setObjectName("muted")
        window.command_feedback.setWordWrap(True)
        window.command_feedback.setMinimumHeight(window.command_feedback.fontMetrics().height())
        command_layout.addWidget(window.command_feedback)
        window.field_reminder = FieldReminder()
        window.field_reminder.setTextFormat(Qt.TextFormat.RichText)
        window.field_reminder.setWordWrap(True)
        window.field_reminder.setSizePolicy(
            QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Preferred
        )
        # Keep the command baseline stable when checklist glyphs change font metrics.
        window.field_reminder.setMinimumHeight(window.field_reminder.fontMetrics().height())
        window.field_reminder.setAccessibleName(translate("editing", "Metadata field checklist with command preview"))
        window.field_reminder.setTextInteractionFlags(Qt.TextInteractionFlag.LinksAccessibleByMouse)
        window.field_reminder.setMouseTracking(True)
        window.field_reminder.linkHovered.connect(window.field_reminder_hovered)
        window.field_reminder_hover = None
        window.field_reminder_tooltips = {}
        window.field_reminder_default_tooltip = ""
        window.field_reminder.hide()
        window.editing_tip = TipWidget(size=window.editing_bottom_size())
        window.atomic_edit_notice = TipWidget(
            size=window.editing_bottom_size(),
            icon_name="triangle-alert",
            color_role="status_warning",
        )
        window.atomic_edit_notice.set_message(
            translate("editing", "Single-clip edit: Save or Shift+Enter keeps the selected verdict. "
            "Use Keep, Discard, or Pending to change it.")
        )
        window.atomic_edit_notice.hide()
        window.tip_timer = QTimer(window)
        window.tip_timer.setInterval(30_000)
        window.tip_timer.timeout.connect(window.rotate_tip)
        window.range_warning_icon = QLabel()
        window.range_warning_icon.setPixmap(
            icon("triangle-alert", COLORS["status_danger"], size=12).pixmap(12, 12)
        )
        window.range_warning = QLabel(translate("editing", "I/O not set"))
        role(window.range_warning, "error")
        for widget in (window.range_warning_icon, window.range_warning):
            policy = widget.sizePolicy()
            policy.setRetainSizeWhenHidden(True)
            widget.setSizePolicy(policy)
            widget.hide()
        window.range_warning_slot = QHBoxLayout()
        window.range_warning_slot.setSpacing(3)
        window.range_warning_slot.addWidget(window.range_warning_icon)
        window.range_warning_slot.addWidget(window.range_warning)
        window.player.controls.insertLayout(1, window.range_warning_slot)
        command_layout.addWidget(EditingChecklist(
            window.field_reminder, window.editing_tip, window.atomic_edit_notice, window.tips.tips
        ))
        window.command_error = QLabel()
        role(window.command_error, "error")
        window.command_error.setWordWrap(True)
        window.command_error.hide()
        command_layout.addWidget(window.command_error)
        center_layout.addWidget(window.command_area)

    def update_visibility(self, visible):
        window = self.window
        window.command_area.setVisible(visible)
        window.command.setEnabled(visible)
        window.shortcut_hint.setVisible(visible)
        window.refresh_shortcut_hint()
        window.field_reminder.hide()
        window.editing_tip.setVisible(
            visible
            and bool(window.editing_tip.message)
            and window.settings.get("editing_tips_enabled", True)
            and not window.atomic_edit
        )
        window.atomic_edit_notice.setVisible(visible and bool(window.atomic_edit))
        window.session_heading.setText(translate("editing", "Single clip") if window.atomic_edit else translate("editing", "Review queue"))
        window.next_undefined_button.setVisible(not window.atomic_edit)
        window.atomic_save_button.setVisible(bool(window.atomic_edit))
        window.atomic_revert_button.setVisible(bool(window.atomic_edit))
        window.remove_session_button.setVisible(not window.atomic_edit)
        window.player.previous_button.setEnabled(not window.atomic_edit)
        window.player.next_button.setEnabled(not window.atomic_edit)
        window.add_project_next.setVisible(not window.atomic_edit)

    def enter(self, previous, *, export_entry=False):
        window = self.window
        if window.atomic_edit:
            window.load_clip(window.atomic_edit.clip_id, prepared=window.take_prepared_clip("Editing", window.atomic_edit.draft[0]))
        else:
            session = window.catalogue.state("session")
            clip_id = session["ids"][session["index"]]
            window.load_clip(clip_id, prepared=window.take_prepared_clip("Editing", window.catalogue.clip(clip_id)))
        window.review_mode()
        if previous != "Editing":
            window.rotate_tip()

    def handle_command_key(self, event, *, editing=False):
        window = self.window
        key = event.key()
        modifiers = event.modifiers()
        if (
            window.current_panel == "Editing"
            and window.command_submitted_navigation
            and not window.command.text()
            and key in {Qt.Key.Key_Up, Qt.Key.Key_Down}
            and modifiers == Qt.KeyboardModifier.NoModifier
        ):
            window.navigate(-1 if key == Qt.Key.Key_Up else 1)
            return True
        if window.submit_resume and key not in {
            Qt.Key.Key_Shift,
            Qt.Key.Key_Control,
            Qt.Key.Key_Alt,
            Qt.Key.Key_Meta,
        }:
            resume = (
                key == Qt.Key.Key_Space
                and modifiers == Qt.KeyboardModifier.NoModifier
                and window.editing_paused()
                and not window.player.ended
            )
            window.submit_resume = False
            window.update_command_state()
            if resume:
                window.consume_resume_space = True
                window.review_mode()
                window.player.media.setPlaybackRate(1)
                window.player.media.play()
                return True
        if (
            key == Qt.Key.Key_Equal
            and modifiers == Qt.KeyboardModifier.NoModifier
            and not event.isAutoRepeat()
        ):
            window.insert_command_separator()
            return True
        separator_range = window.command_separator_range
        suppress_space = window.command_separator_space_pending
        window.command_separator_range = None
        window.command_separator_space_pending = False
        if separator_range is not None:
            start, end, restore_space = separator_range
            if (
                window.command.cursorPosition() == end
                and window.command.text()[start:end] == ("-- " if start == 0 else " -- ")
                and not window.command.hasSelectedText()
            ):
                if (
                    key == Qt.Key.Key_Space
                    and modifiers == Qt.KeyboardModifier.NoModifier
                    and suppress_space
                ):
                    window.command_separator_range = separator_range
                    return True
                if key == Qt.Key.Key_Backspace:
                    window.command.setSelection(start, end - start)
                    if restore_space:
                        window.command.insert(" ")
                    else:
                        window.command.del_()
                    return True
        if event.key() in {Qt.Key.Key_Return, Qt.Key.Key_Enter}:
            if modifiers == Qt.KeyboardModifier.NoModifier:
                window.submit()
            elif modifiers == Qt.KeyboardModifier.ShiftModifier:
                if not event.isAutoRepeat():
                    window.advance_review(finish_completed=True)
            return True
        return False

    def handle_key(self, event, focus):
        window = self.window
        playback = window.playback_keys
        text_editing = playback.text_editing(focus)
        key = event.key()
        modifiers = event.modifiers()
        if focus is window.command:
            if window.named_value_registration and key in {
                Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Escape,
            } and modifiers == Qt.KeyboardModifier.NoModifier:
                if not event.isAutoRepeat():
                    window.cancel_named_value_registration()
                    window.update_command_state()
                return True
            if key == Qt.Key.Key_Tab and modifiers == Qt.KeyboardModifier.NoModifier:
                if event.isAutoRepeat():
                    return True
                if window.register_named_value():
                    return True
        if playback.clear_reject_enter(event, text_editing, editing=True):
            return True
        if playback.space_before_text(event, text_editing):
            return True
        if key == Qt.Key.Key_Escape:
            window.review_mode()
            return True
        if focus is window.command and window.editing_page.handle_command_key(event, editing=True):
            return True
        if text_editing:
            return playback.handle_text_key(event, focus)
        if (
            key == Qt.Key.Key_F
            and modifiers == Qt.KeyboardModifier.NoModifier
        ):
            if not event.isAutoRepeat() and not window.isMaximized():
                window.showMaximized()
            return True
        if key in {Qt.Key.Key_Return, Qt.Key.Key_Enter}:
            if modifiers == Qt.KeyboardModifier.ShiftModifier and not event.isAutoRepeat():
                window.advance_review(finish_completed=True)
            elif modifiers == Qt.KeyboardModifier.ControlModifier and not event.isAutoRepeat():
                window.add_to_project_next()
            elif modifiers == Qt.KeyboardModifier.NoModifier:
                window.command.setFocus()
            return True
        if playback.navigate_or_seek(event):
            return True
        if key == Qt.Key.Key_Question:
            window.show_shortcuts()
            return True
        if not modifiers:
            if playback.start_space(event):
                return True
            if key == Qt.Key.Key_Slash:
                window.command.setFocus()
                return True
            if key == Qt.Key.Key_Backspace:
                window.edit({"triage": "discard"})
                if not event.isAutoRepeat():
                    window.reject_enter_armed = True
                return True
            if playback.mark_range(event):
                return True
        if (
            window.editing_paused()
            and window.settings.get("paused_typing_enabled", True)
            and modifiers in {Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.ShiftModifier}
            and event.text()
            and event.text().isprintable()
        ):
            window.command.setFocus()
            if (
                key == Qt.Key.Key_Equal
                and modifiers == Qt.KeyboardModifier.NoModifier
                and not event.isAutoRepeat()
            ):
                window.insert_command_separator()
            else:
                window.command.insert(event.text())
            return True
        return False

    def effective_snapshot(self):
        window = self.window
        if window.atomic_edit and window.current_id == window.atomic_edit.clip_id:
            return window.atomic_edit.draft
        return window.catalogue.snapshot(window.current_id)

    def effective_clip(self):
        window = self.window
        return window.effective_snapshot()[0]

    def effective_memberships(self):
        window = self.window
        return window.effective_snapshot()[1]

    @property
    def player(self):
        return self.window.player

    def expected_clip(self):
        return self.window.expected_editing_clip()

    def expected_editing_clip(self):
        window = self.window
        if window.atomic_edit:
            return window.atomic_edit.draft[0]
        session = window.catalogue.state("session")
        if not session:
            return None
        return window.catalogue.clip(session["ids"][session["index"]])

    def load_clip(self, clip_id, *, prepared=False):
        window = self.window
        if not window.ensure_range_complete():
            return
        window.completed_session_armed = False
        window.command_submitted_error = False
        window.command_submitted_navigation = False
        window.command_saved_timer.stop()
        window.submit_resume = False
        window.cancel_space()
        window.current_id = clip_id
        window.update_share_controls()
        window.reject_enter_armed = False
        window.pending_in = None
        window.pending_out = None
        window.command.setText("" if window.atomic_edit else window.drafts.get(clip_id, ""))
        window.command_error.clear()
        window.command_error.hide()
        window.render_clip()
        if not prepared:
            window.player.load(window.effective_clip())
        window.queue_work_glass()
        window.review_mode()

    def refresh_title_presentation(self):
        window = self.window
        if window.current_panel == "Export":
            window.workspace.refresh()
            return
        window.browse.render_title()
        for index in range(window.library.count()):
            item = window.library.item(index)
            clip = (
                window.atomic_edit.draft[0]
                if window.atomic_edit and item.data(Qt.ItemDataRole.UserRole) == window.atomic_edit.clip_id
                else window.catalogue.clip(item.data(Qt.ItemDataRole.UserRole))
            )
            if clip:
                window.render_card(item, clip)
        if window.current_id:
            window.render_working_title(window.effective_clip())

    def render_working_title(self, clip, label=None):
        window = self.window
        game = window.registry.game(clip["game"])
        styles = title_styles(colors=widget_colors(window), game_color=window.game_prefix_color(clip["game"]))
        title_fields = game.display_order if game else ["mainline"]
        has_title = any(
            (clip.get("mainline") if key == "mainline" else clip["metadata"].get(key))
            not in (None, "", [])
            for key in title_fields
        )
        if has_title:
            rendered = title(
                clip,
                window.registry,
                rich=True,
                mainline_separator=" | ",
                lowercase=window.settings.get("lowercase_generated_titles", True),
                rich_styles=styles,
                underline_first_mainline_word=(clip.get("tag") or "").strip().casefold() == "3rd",
            )
        else:
            fallback = html.escape(source_fallback(clip, game, include_suffix=True))
            if game:
                fallback = (
                    f'<span style="{styles["prefix"]}">'
                    f"{html.escape(game.code + '_')}</span>{fallback}"
                )
            rendered = fallback
            rendered += (
                f' <span style="color:{COLORS["text_secondary"]}; font-size:12px; font-weight:400">'
                + translate("editing", "— Working title not set") + "</span>"
            )
        rendered = f'<span style="color:{COLORS["text_secondary"]}">{rendered}</span>'
        (label if label is not None else window.working_title).setText(tag_prefix(clip, rich=True) + rendered)

    def render_clip(self):
        window = self.window
        window.update_history_controls()
        if not window.current_id:
            return
        clip = window.effective_clip()
        game = window.registry.game(clip["game"])
        for index in range(window.library.count()):
            item = window.library.item(index)
            if item.data(Qt.ItemDataRole.UserRole) == window.current_id:
                window.render_card(item, clip)
                break
        window.command.setPlaceholderText(
            game.command_example if game and game.command_example else translate("editing", "Enter clip metadata…")
        )
        window.render_working_title(clip)
        window.render_field_reminder(clip, game)
        window.filename.setText(Path(clip["source_path"]).name)
        member_ids = window.effective_memberships()
        names = [
            project["name"]
            for project in window.catalogue.projects()
            if project["project_id"] in member_ids
        ]
        window.clip_status.setText(
            translate("editing", "{verdict} | {game} | Projects: {projects}").format(
                verdict={
                    "keep": translate("editing", "keep"),
                    "discard": translate("editing", "discard"),
                }.get(clip["triage"], translate("editing", "Pending")),
                game=clip["game"] or translate("editing", "No game"),
                projects=", ".join(names) or translate("editing", "None"),
            )
        )
        window.rating.value = clip["rating"]
        window.rating.preview = None
        window.rating.update()
        for state, control in window.triage_buttons.items():
            control.setChecked(clip["triage"] == state)
        window.structured.setText(
            " | ".join(
                f"{key}: {', '.join(map(str, value)) if isinstance(value, list) else value}"
                for key, value in clip["metadata"].items()
                if game and key in game.fields
            )
            or translate("editing", "No structured metadata")
        )
        window.description.setText(clip["description"] or "")
        window.description.setVisible(bool((clip["description"] or "").strip()))
        window.player.seek.marker_range = (clip["in_ms"], clip["out_ms"])
        window.player.seek.update()
        window.render_command_history()
        window.refresh_session_status()
        window.atomic_save_button.setEnabled(window.can_save_atomic())
        window.update_command_state()

    def render_command_history(self):
        window = self.window
        command_history = window.atomic_edit.history if window.atomic_edit else window.history[window.current_id]
        history_lines = []
        for entry in command_history[-3:]:
            if isinstance(entry, tuple):
                command_text, inferred = entry
                details = ", ".join(
                    f"{key.replace('_', ' ').title()} = "
                    + (", ".join(map(str, value)) if isinstance(value, list) else str(value))
                    for key, value in inferred
                )
                history_lines.append(
                    f"{html.escape(command_text)} "
                    f'<span style="font-size:11px; color:{COLORS["text_muted"]}">'
                    + translate("editing", "(Inferred: {details})").format(details=html.escape(details))
                    + "</span>"
                )
            else:
                history_lines.append(html.escape(entry))
        window.command_history.setText("<br>".join(history_lines))
        window.command_history.setVisible(bool(window.command_history.text()))

    def show_shortcuts(self):
        window = self.window
        if window.command.property("mainlineOnly"):
            title = translate("editing", "MAINLINE ONLY")
            message = translate(
                "editing",
                'The violet command bar accepts literal mainline text.\n'
                'Enter applies the text. A leading -- is optional.\n'
                'Descriptions require -- mainline -- description, with nothing before the first --.\n'
                'Rating and tag commands are literal text in this mode; use the rating stars or Edit tag.\n'
                'Shift+Enter saves and returns in single-clip Editing, or applies the verdict and advances '
                'within the review. The command bar must be empty.\n'
                'Keep + Next and Project Export require a configured game and metadata or mainline.',
            )
        elif window.atomic_edit:
            title = translate("editing", "Single-clip Editing shortcuts")
            message = translate(
                "editing",
                'SINGLE-CLIP EDITING\n'
                'Shift+Enter: Save and return to the originating clip (command bar must be empty)\n'
                'Save and return to clip: Save the staged changes\n'
                'Both actions retain the selected Keep, Discard, or Pending verdict. Use the verdict buttons to'
                ' change it.\n'
                '\n'
                'F in review mode maximizes the window.\n'
                'Enter in the command bar submits metadata. Escape returns to review mode.',
            )
        else:
            title = translate("editing", "Review shortcuts")
            message = translate(
                "editing",
                'REVIEW MODE\n'
                'Space: Play / Pause · Hold Space: 3×\n'
                '← / →: Seek ±5 s · Shift+←/→: ±1 s\n'
                '↑ / ↓: Previous / next clip in the review\n'
                'I / O: Set range · Backspace: Reject\n'
                'F: Maximize window · / or Enter: Metadata · ?: Help\n'
                'Shift+Enter: Verdict + Next Pending (command bar must be empty)\n'
                'Shift+Enter again after review completion: End the review and open Review Queue\n'
                'Ctrl+Enter: Add to review destination + Next (requires a destination; preserves triage)\n'
                '\n'
                'INPUT MODE\n'
                'Enter: Submit command and stay in input\n'
                '=: Insert “-- ” at start, “ -- ” elsewhere\n'
                'Shift+Enter: Verdict + Next Pending (command bar must be empty)\n'
                'Ctrl+Enter: Unavailable\n'
                'Escape: Return to review, preserving the draft\n'
                '\n'
                'Type while paused to enter input (Settings → General).\n'
                'Blue: valid command. Amber underline: incomplete. Red underline: invalid.\n'
                'Brief green underline: saved. The hint shows when Space resumes playback.\n'
                'Existing review shortcuts take priority over paused typing.\n'
                'Use [LOW_FPS], tag:LOW_FPS or tag:"audio issue"; tag:"" clears.\n'
                'Submit metadata with Enter, then Shift+Enter for verdict.\n'
                'Keep requires a configured game and at least one metadata field or mainline.\n'
                'Explicit Discard advances without metadata.\n'
                'Ratings never change verdicts. Drafts last for this run only.',
            )
        QMessageBox.information(window, title, help_text(message))

    def update_collection_controls(self, projects=None):
        window = self.window
        projects = window.catalogue.projects() if projects is None else projects
        destination = window.catalogue.state("review_destination")
        names = {project["project_id"]: project["name"] for project in projects}
        if destination not in names:
            if destination is not None:
                window.catalogue.set_state("review_destination", None)
            destination = None
            window.auto_collect_enabled = False
        active = bool(destination and window.auto_collect_enabled)
        if window.membership_button.property("autoCollection") != active:
            window.membership_button.setProperty("autoCollection", active)
            window.membership_button.style().unpolish(window.membership_button)
            window.membership_button.style().polish(window.membership_button)
            window.membership_button.update()
        window.membership_menu.collection_changes_enabled = not bool(window.atomic_edit)
        for action in window.membership_menu.actions():
            project_id = action.data()
            action.setProperty("autoCollection", active and project_id == destination)
            if project_id:
                action.setToolTip(
                    translate("editing", "{project} · {auto}\nLeft-click: current clip membership\n").format(
                        project=action.text(),
                        auto=translate("editing", "Auto on") if active and project_id == destination
                        else translate("editing", "Auto off"),
                    )
                    + (translate("editing", "Collection changes unavailable in single-clip Editing") if window.atomic_edit
                       else translate("editing", "Right-click or Menu key: toggle automatic collection of new Keep decisions"))
                )
        window.membership_menu.update()
        window.membership_button.setToolTip(
            translate("editing", "Projects · Left-click checkboxes: current clip memberships\n")
            + (translate("editing", "Collection changes unavailable in single-clip Editing\n") if window.atomic_edit
               else translate("editing", "Right-click a project: toggle automatic collection of new Keep decisions\n"))
            + (translate("editing", "Collection destination: {project} · Auto on") if active
               else translate("editing", "Collection destination: {project} · Auto off"))
            .format(project=names.get(destination, translate("editing", "None")))
        )
        window.membership_button.setAccessibleDescription(window.membership_button.toolTip())
        window.add_project_next.setEnabled(bool(destination) and not window.atomic_edit)

    def toggle_project_collection(self, project_id):
        window = self.window
        if window.current_panel != "Editing" or window.atomic_edit:
            return
        if project_id not in {project["project_id"] for project in window.catalogue.projects()}:
            return
        if window.auto_collect_enabled and window.catalogue.state("review_destination") == project_id:
            window.auto_collect_enabled = False
        else:
            window.catalogue.set_state("review_destination", project_id)
            window.auto_collect_enabled = True
        window.update_collection_controls()

    def auto_add_destination(self):
        window = self.window
        return window.catalogue.state("review_destination") if window.auto_collect_enabled else None

    def show_memberships(self):
        window = self.window
        window.membership_menu.clear()
        if not window.current_id:
            return
        members = window.effective_memberships()
        for project in window.catalogue.projects():
            action = window.membership_menu.addAction(project["name"])
            action.setData(project["project_id"])
            action.setCheckable(True)
            action.setChecked(project["project_id"] in members)
            action.toggled.connect(
                lambda checked, project_id=project["project_id"]: window.membership(checked, project_id)
            )
        if not window.membership_menu.actions():
            action = window.membership_menu.addAction(translate("editing", "No projects · Create a project in Export"))
            action.setEnabled(False)
        window.update_collection_controls()

    def membership(self, include, project_id):
        window = self.window
        if window.current_panel == "Editing" and window.current_id:
            window.edit({}, membership=(project_id, include))
