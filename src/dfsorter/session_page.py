from collections import Counter
from datetime import datetime, timezone

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from .overview import PERIOD_DAYS, capture_period_bounds, library_overview
from .session_games import SessionGamesTable
from .session_queue import GameSwatch, QueueCompositionBar, SessionQueueStack, date_span, game_name
from .theme import font, game_palette, role
from .widgets import FlowLayout, SessionProgressBar, VerdictBar, button, storage_gb


class SessionPage:
    def __init__(self, window):
        self.window = window
        self.pending_clips = []
        self.pending_captures = []
        self.scoped_indices = ()

    def update_session_queue(self, clips=None):
        window = self.window
        if window.catalogue.state("session"):
            return
        if clips is None:
            clips = window.filtered_clips(window.catalogue.clips(), "Session")
        self.pending_clips = [clip for clip in clips if clip["triage"] is None]
        self.pending_captures = [window.capture_datetime(clip) for clip in self.pending_clips]
        window.session_queue_stack.set_queue([
            (clip["game"], captured)
            for clip, captured in zip(self.pending_clips, self.pending_captures)
        ])
        order = "newest first" if window.library_newest else "oldest first"
        window.page_strips["Session"].summary.setText(f"{len(self.pending_clips)} pending · {order}")
        window.update_session_scope_outline()

    def change_capture_period(self):
        window = self.window
        window.refresh_library_overview()
        window.refresh_library_from_controls()

    def refresh_library_overview(self, clips=None):
        window = self.window
        clips = clips if clips is not None else window.catalogue.clips()
        palette = game_palette(clips)
        window.session_queue_stack.palette_tokens = palette
        period = window.captured_filter.selected
        now = datetime.now(timezone.utc)
        total, rows, undated, unavailable, sizes = library_overview(
            clips, window.media_info, period, now, stat_for=window.source_stat,
        )
        table = window.session_games
        table.set_catalogue(total, rows, sizes, palette)
        active = window.catalogue.state("session")
        if active:
            active_ids = set(active["ids"])
            bounds = capture_period_bounds(period, now)
            scope = [
                clip for clip in clips
                if clip["clip_id"] in active_ids
                and (
                    bounds is None
                    or ((captured := window.capture_datetime(clip)) is not None
                        and bounds[0] <= captured <= bounds[1])
                )
            ]
        else:
            scope = [self.pending_clips[index] for index in self.scoped_indices]
        self.update_games_scope(scope)
        finite = PERIOD_DAYS[period] is not None
        exclusions = []
        if unavailable:
            noun = "file is" if unavailable == 1 else "files are"
            exclusions.append(f"{unavailable} clip {noun} missing or unreachable (excluded)")
        if undated:
            noun = "file lacks" if undated == 1 else "files lack"
            treatment = "excluded from this period" if finite else "included in All time"
            exclusions.append(
                f"{undated} available clip {noun} a usable capture date ({treatment})"
            )
        table.disclosure.setVisible(bool(exclusions))
        table.disclosure.setText("; ".join(exclusions) + "." if exclusions else "")

    def update_games_scope(self, scope):
        window = self.window
        counts = Counter(
            game_name(clip["game"]) for clip in scope if window.source_available(clip["source_path"])
        )
        window.session_games.set_scope(counts)

    def add_overview_row(self, name, counts, size, *, emphasized=False, reference_total=None):
        window = self.window
        keep = counts["keep"]
        discard = counts["discard"]
        pending = counts["pending"]
        total = keep + discard + pending
        processed = keep + discard
        percentage = processed / total if total else 0
        row = QWidget()
        row.setObjectName("overviewSummary" if emphasized else "overviewGame")
        layout = QVBoxLayout(row)
        layout.setContentsMargins(0, 4 if emphasized else 0, 0, 4 if emphasized else 0)
        layout.setSpacing(4)
        heading = QHBoxLayout()
        label = QLabel(name)
        label.setFont(
            font("base" if emphasized else "md", "semibold" if emphasized else "medium")
        )
        heading.addWidget(label)
        heading.addStretch()
        progress = QLabel(f"{total} clips · {processed} processed ({percentage:.0%})")
        role(progress, "secondary")
        heading.addWidget(progress)
        layout.addLayout(heading)
        bar = VerdictBar()
        if not emphasized:
            bar.setFixedHeight(12)
            bar.set_reference_total(reference_total)
        bar.set_counts(keep, discard, pending)
        layout.addWidget(bar)
        details = QHBoxLayout()
        verdicts = QLabel(f"{keep} Keep · {discard} Discard · {pending} Pending")
        role(verdicts, "muted")
        details.addWidget(verdicts)
        details.addStretch()
        storage = QLabel(storage_gb(size))
        role(storage, "muted")
        details.addWidget(storage)
        layout.addLayout(details)
        window.overview_rows.addWidget(row)

    def choose_session_mode(self, mode):
        window = self.window
        window.session_mode = mode
        window.session_count.setEnabled(mode == "first")
        for name, control in window.session_choices.items():
            control.setChecked(name == mode)
        window.update_session_scope_label()
        window.update_session_scope_outline()

    def update_session_scope_outline(self, *_args):
        window = self.window
        if not hasattr(window, "session_queue_stack") or self.active:
            return
        mode = window.session_mode
        pending_count = len(self.pending_clips)
        if mode == "selected":
            selected = {item.data(Qt.ItemDataRole.UserRole) for item in window.library.selectedItems()}
            self.scoped_indices = [
                index for index, clip in enumerate(self.pending_clips)
                if window.current_panel == "Session" and clip["clip_id"] in selected
            ]
        else:
            count = min(window.session_count.value(), pending_count) if mode == "first" else pending_count
            self.scoped_indices = range(count)
        window.session_queue_stack.set_scope(
            mode, len(self.scoped_indices), self.scoped_indices if mode == "selected" else (),
        )
        self.update_scope_summary()
        self.update_games_scope(self.pending_clips[index] for index in self.scoped_indices)

    def set_active(self, active):
        self.active = active
        self.active_page.setVisible(active)
        self.setup_page.setVisible(not active)
        self.active_spacer.setVisible(active)
        if active:
            self.window.page_strips["Session"].summary.clear()

    def update_scope_summary(self):
        window = self.window
        count = len(self.scoped_indices)
        counts = Counter(self.pending_clips[index]["game"] or "" for index in self.scoped_indices)
        dates = [
            self.pending_captures[index] for index in self.scoped_indices
            if self.pending_captures[index] is not None
        ]
        window.session_scope_heading.setText(f"This session · {count} clips")
        window.session_scope_dates.setText(
            date_span(min(dates), max(dates), lambda date: f"{date.day} {date:%b %Y}", " → ")
            if dates else ""
        )
        window.session_create_button.setText(f"Create session ({count})")
        window.session_scope_empty.setVisible(not count)
        window.session_scope_composition.setVisible(bool(count))
        window.session_scope_chips.setVisible(bool(count))
        palette = window.session_queue_stack.palette_tokens
        ranked = counts.most_common()
        window.session_scope_composition.set_counts(ranked, palette)
        tooltip = "\n".join(f"{game_name(game)}: {total}" for game, total in ranked)
        window.session_scope_composition.setToolTip(tooltip)
        layout = window.session_scope_chips.layout()
        while layout.count():
            chip = layout.takeAt(0).widget()
            chip.hide()
            chip.deleteLater()
        for game, total in ranked[:4]:
            self.add_scope_chip(f"{game_name(game)} {total}", game=game)
        others = ranked[4:]
        if others:
            total = sum(total for _, total in others)
            self.add_scope_chip(f"+{len(others)} more {total}", tooltip=tooltip)

    def add_scope_chip(self, text, *, game=None, tooltip=""):
        window = self.window
        chip = QWidget()
        chip.setProperty("role", "sessionChip")
        chip.setToolTip(tooltip or text)
        layout = QHBoxLayout(chip)
        layout.setContentsMargins(6, 2, 6, 2)
        layout.setSpacing(4)
        if game is not None:
            layout.addWidget(GameSwatch(game, window.session_queue_stack.palette_tokens))
        label = QLabel()
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setText(label.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, 220))
        layout.addWidget(label)
        window.session_scope_chips.layout().addWidget(chip)

    def set_first_count(self, count):
        window = self.window
        window.session_count.setValue(count)
        if window.session_mode != "first":
            self.choose_session_mode("first")

    def update_session_scope_label(self, clips=None):
        window = self.window
        if clips is None:
            clips = window.filtered_clips(window.catalogue.clips(), "Session")
        count = sum(clip["triage"] is None for clip in clips)
        window.session_choices["all"].setText(f"All ({count})")

    def create_session(self, mode):
        window = self.window
        if window.current_panel == "Browse" or window.atomic_edit:
            return
        if not window.ensure_range_complete():
            return
        selected = {item.data(Qt.ItemDataRole.UserRole) for item in window.library.selectedItems()}
        visible_ids = [
            window.library.item(index).data(Qt.ItemDataRole.UserRole)
            for index in range(window.library.count())
        ]
        clips = {clip["clip_id"]: clip for clip in window.catalogue.clips()}
        ids = [clip_id for clip_id in visible_ids if clips[clip_id]["triage"] is None]
        if mode == "selected":
            ids = [clip_id for clip_id in ids if clip_id in selected]
        elif mode == "first":
            ids = ids[: window.session_count.value()]
        replace = bool(window.catalogue.state("session"))
        if replace and not window.confirm(
            "End the existing session and replace its queue? Clip metadata stays unchanged."
        ):
            return
        try:
            window.catalogue.create_session(ids, replace)
            window.positioned_clip_pages.discard("Editing")
            window.library_page_states.pop("Editing", None)
            window.panel("Editing")
        except ValueError as error:
            window.error(error)

    def end_session(self):
        window = self.window
        if window.current_panel == "Browse" or window.atomic_edit:
            return
        if not window.ensure_range_complete():
            return
        session = window.catalogue.state("session")
        if not session:
            return
        clips = {clip["clip_id"]: clip for clip in window.catalogue.clips()}
        complete = all(clips[clip_id]["triage"] is not None for clip_id in session["ids"])
        if complete or window.confirm("End this session? Clip metadata stays unchanged."):
            window.catalogue.set_state("session", None)
            window.return_to_session_setup()

    def return_to_session_setup(self):
        window = self.window
        window.completed_session_armed = False
        window.current_id = None
        window.player.load(None)
        window.clip_filter.set_selected_values({None})
        window.panel("Session")

    def build(self):
        window = self.window
        session = window.pages["Session"][1]
        window.session_setup_heading = window.page_strips["Session"].label
        self.active_page = QWidget()
        active_session = QVBoxLayout(self.active_page)
        active_session.setContentsMargins(0, 0, 0, 0)
        active_session.setSpacing(8)
        active_session.setAlignment(Qt.AlignmentFlag.AlignTop)
        window.session_progress = SessionProgressBar()
        active_session.addWidget(window.session_progress)
        window.session_verdicts = QLabel()
        role(window.session_verdicts, "muted")
        window.session_verdicts.setTextFormat(Qt.TextFormat.RichText)
        active_session.addWidget(window.session_verdicts)
        existing_actions = QHBoxLayout()
        existing_actions.setSpacing(8)
        existing_actions.addWidget(button("End session", window.end_session))
        existing_actions.addStretch()
        active_session.addLayout(existing_actions)
        session.addWidget(self.active_page)
        self.setup_page = QWidget()
        create_session = QVBoxLayout(self.setup_page)
        create_session.setContentsMargins(0, 0, 0, 0)
        create_session.setSpacing(8)
        window.session_queue_stack = SessionQueueStack()
        window.session_queue_stack.firstCountRequested.connect(self.set_first_count)
        create_session.addWidget(window.session_queue_stack, 1)
        scope_heading = QHBoxLayout()
        window.session_scope_heading = QLabel("This session · 0 clips")
        window.session_scope_heading.setFont(font("base", "semibold"))
        scope_heading.addWidget(window.session_scope_heading)
        scope_heading.addStretch()
        window.session_scope_dates = QLabel()
        role(window.session_scope_dates, "muted")
        scope_heading.addWidget(window.session_scope_dates)
        create_session.addLayout(scope_heading)
        window.session_scope_composition = QueueCompositionBar()
        create_session.addWidget(window.session_scope_composition)
        window.session_scope_chips = QWidget()
        FlowLayout(window.session_scope_chips).setSpacing(4)
        create_session.addWidget(window.session_scope_chips)
        window.session_scope_empty = QLabel("No pending clips in this scope.")
        role(window.session_scope_empty, "muted")
        create_session.addWidget(window.session_scope_empty)
        scope_label = QLabel("Scope")
        role(scope_label, "muted")
        window.session_count = QSpinBox()
        window.session_count.setRange(1, 1000000)
        window.session_count.setValue(50)
        session_choices = QHBoxLayout()
        session_choices.addWidget(scope_label)
        window.session_mode = "first"
        window.session_count.valueChanged.connect(window.update_session_scope_outline)
        window.session_choices = {}
        for text, mode in [
            ("Session from selected", "selected"),
            ("Session from first N", "first"),
            ("Session from all results", "all"),
        ]:
            control = button(
                {"selected": "Selected", "first": "First N", "all": "All"}[mode],
                lambda checked=False, mode=mode: window.choose_session_mode(mode),
            )
            control.setCheckable(True)
            control.setChecked(mode == "first")
            window.session_choices[mode] = control
            session_choices.addWidget(control)
        session_choices.addWidget(window.session_count)
        session_choices.addStretch()
        window.session_create_button = button(
            "Create session (0)", lambda: window.create_session(window.session_mode),
        )
        session_choices.addWidget(window.session_create_button)
        create_session.addLayout(session_choices)
        session.addWidget(self.setup_page, 1)
        divider = QWidget()
        role(divider, "divider")
        divider.setFixedHeight(1)
        session.addWidget(divider)
        window.session_games = SessionGamesTable()
        session.addWidget(window.session_games)
        self.active_spacer = QWidget()
        session.addWidget(self.active_spacer, 1)
        self.set_active(False)
