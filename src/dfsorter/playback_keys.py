from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLineEdit, QPlainTextEdit, QSpinBox, QTextEdit


class PlaybackKeys:
    def __init__(self, window):
        self.window = window

    def dispatch(self, handler, event, focus):
        window = self.window
        key = event.key()
        modifiers = event.modifiers()
        if not (
            key == Qt.Key.Key_Shift
            or (
                key in {Qt.Key.Key_Return, Qt.Key.Key_Enter}
                and modifiers == Qt.KeyboardModifier.ShiftModifier
            )
        ):
            window.completed_session_armed = False
        return handler(event, focus)

    def clear_reject_enter(self, event, text_editing, *, editing=False):
        window = self.window
        key = event.key()
        modifiers = event.modifiers()
        if window.reject_enter_armed and key not in {
            Qt.Key.Key_Shift,
            Qt.Key.Key_Control,
            Qt.Key.Key_Alt,
            Qt.Key.Key_Meta,
        }:
            window.reject_enter_armed = False
            if (
                editing
                and not text_editing
                and key in {Qt.Key.Key_Return, Qt.Key.Key_Enter}
                and modifiers == Qt.KeyboardModifier.NoModifier
                and not event.isAutoRepeat()
            ):
                window.advance_review()
                return True
        return False

    def space_before_text(self, event, text_editing):
        window = self.window
        key = event.key()
        modifiers = event.modifiers()
        if key == Qt.Key.Key_Space and window.consume_resume_space:
            return True
        if (
            key == Qt.Key.Key_Space
            and modifiers == Qt.KeyboardModifier.NoModifier
            and not text_editing
            and window.active_player().ended
        ):
            if not event.isAutoRepeat():
                window.consume_resume_space = True
                window.cancel_space()
                window.active_player().space_at_end()
            return True
        return False

    def handle_text_key(self, event, focus):
        key = event.key()
        modifiers = event.modifiers()
        if key == Qt.Key.Key_Z and modifiers == (
            Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier
        ):
            editor = focus.lineEdit() if isinstance(focus, QSpinBox) else focus
            editor.redo()
            return True
        return False

    def navigate_or_seek(self, event):
        window = self.window
        key = event.key()
        modifiers = event.modifiers()
        if (
            key in {Qt.Key.Key_Up, Qt.Key.Key_Down}
            and modifiers == Qt.KeyboardModifier.NoModifier
        ):
            window.navigate(-1 if key == Qt.Key.Key_Up else 1)
            return True
        if key in {Qt.Key.Key_Left, Qt.Key.Key_Right} and modifiers in {
            Qt.KeyboardModifier.NoModifier,
            Qt.KeyboardModifier.ShiftModifier,
        }:
            delta = 1000 if modifiers else 5000
            player = window.active_player()
            player.seek_to(
                max(
                    0,
                    min(
                        player.media.duration(),
                        player.media.position() + (delta if key == Qt.Key.Key_Right else -delta),
                    ),
                )
            )
            if player is window.browse.player and window.browse.fullscreen_state is not None:
                player.show_fullscreen_feedback(
                    "fast-forward" if key == Qt.Key.Key_Right else "rewind"
                )
            return True
        return False

    def start_space(self, event):
        window = self.window
        if event.key() == Qt.Key.Key_Space:
            if not event.isAutoRepeat() and not window.space_down:
                window.space_down = True
                window.space_timer.start()
            return True
        return False

    def mark_range(self, event):
        window = self.window
        if event.key() in {Qt.Key.Key_I, Qt.Key.Key_O}:
            (window.mark_in if event.key() == Qt.Key.Key_I else window.mark_out)()
            return True
        return False

    @staticmethod
    def text_editing(focus):
        return isinstance(focus, (QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox))
