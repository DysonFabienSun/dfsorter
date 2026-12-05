import html
from collections import Counter

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLayout,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .overview import PERIOD_DAYS, library_overview
from .theme import SIZES, font, game_color, role
from .widgets import SessionGameBar, SessionProgressBar, VerdictBar, heading, storage_gb


class SessionPage:
    def __init__(self, window):
        self.window = window

    def update_session_game_bar(self, clips=None):
        window = self.window
        if window.catalogue.state("session"):
            return
        if clips is None:
            clips = window.filtered_clips(window.catalogue.clips(), "Session")
        pending = [clip for clip in clips if clip["triage"] is None]
        window.session_game_clip_ids = [clip["clip_id"] for clip in pending]
        games = [clip["game"] or "" for clip in pending]
        window.session_game_bar.set_games(games)
        window.update_session_scope_outline()
        counts = Counter(games)
        legend = " · ".join(
            f'<span style="color:{game_color(game).name()}">■</span> '
            f'{html.escape(game or "Uncategorized")} ({count})'
            for game, count in counts.items()
        )
        window.session_game_legend.setText(legend or "No pending clips in the library results.")
        window.session_game_bar.setToolTip(
            " · ".join(f"{game or 'Uncategorized'} ({count})" for game, count in counts.items())
            or "No pending clips in the library results."
        )

    def set_overview_period(self, period):
        window = self.window
        window.overview_period = period
        for label, control in window.overview_period_buttons.items():
            control.setChecked(label == period)
        window.refresh_library_overview()

    def refresh_library_overview(self, clips=None):
        window = self.window
        clips = clips if clips is not None else window.catalogue.clips()
        total, rows, undated, unavailable, sizes = library_overview(
            clips, window.media_info, window.overview_period, stat_for=window.source_stat
        )
        while window.overview_rows.count():
            item = window.overview_rows.takeAt(0)
            widget = item.widget()
            if widget:
                widget.setParent(None)
                widget.deleteLater()
        window.add_overview_row("All games", total, sum(sizes.values()), emphasized=True)
        aggregate_total = sum(total.values())
        for game, counts in rows:
            window.add_overview_row(game, counts, sizes[game], reference_total=aggregate_total)
        window.overview_empty.setVisible(not sum(total.values()))
        finite = PERIOD_DAYS[window.overview_period] is not None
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
        window.overview_undated.setVisible(bool(exclusions))
        window.overview_undated.setText("; ".join(exclusions) + ".")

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
        if not hasattr(window, "session_game_bar"):
            return
        selected = {item.data(Qt.ItemDataRole.UserRole) for item in window.library.selectedItems()}
        indices = (
            [index for index, clip_id in enumerate(getattr(window, "session_game_clip_ids", ()))
             if clip_id in selected]
            if window.session_mode == "selected" and window.current_panel == "Session" else ()
        )
        count = (
            window.session_count.value() if window.session_mode == "first"
            else len(window.session_game_bar.games) if window.session_mode == "all"
            else max(indices, default=-1) + 1
        )
        label = {"all": "All", "first": "First N", "selected": "Selected"}[window.session_mode]
        window.session_game_bar.set_scope(count, label, indices)

    def update_session_scope_label(self, clips=None):
        window = self.window
        text = "All"
        if window.session_mode == "all":
            if clips is None:
                clips = window.filtered_clips(window.catalogue.clips(), "Session")
            count = sum(clip["triage"] is None for clip in clips)
            text = f"All ({count})"
        window.session_choices["all"].setText(text)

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
        from .ui import button

        window = self.window
        session = window.pages["Session"][1]
        session.setContentsMargins(SIZES["panel_padding"], 4, SIZES["panel_padding"], 4)
        session_scroll = QScrollArea()
        session_scroll.setObjectName("sessionOverviewScroll")
        session_scroll.setWidgetResizable(True)
        session_scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        overview_group = QWidget()
        overview_group.setObjectName("sessionOverview")
        role(overview_group, "transparent")
        overview_layout = QVBoxLayout(overview_group)
        overview_layout.setContentsMargins(0, 0, 0, 0)
        overview_layout.setSpacing(8)
        overview_layout.setSizeConstraint(QLayout.SizeConstraint.SetMinAndMaxSize)
        overview_title_row, _overview_heading = heading(
            "Library overview", "chart-no-axes-column", row_height=window.search.sizeHint().height()
        )
        _overview_heading.setObjectName("overviewHeading")
        overview_layout.addLayout(overview_title_row)
        overview_description = QLabel(
            "Current verdicts for clips captured in the selected period."
        )
        role(overview_description, "secondary")
        overview_layout.addWidget(overview_description)
        periods = QHBoxLayout()
        periods.setSpacing(0)
        window.overview_period = "All time"
        window.overview_period_buttons = {}
        period_labels = list(PERIOD_DAYS)
        for index, label in enumerate(period_labels):
            control = QPushButton(label)
            control.setCheckable(True)
            control.setChecked(label == window.overview_period)
            control.setProperty("periodSegment", True)
            control.setProperty(
                "periodPosition",
                "first" if index == 0 else "last" if index == len(period_labels) - 1 else "middle",
            )
            control.clicked.connect(
                lambda checked=False, label=label: window.set_overview_period(label)
            )
            periods.addWidget(control)
            window.overview_period_buttons[label] = control
        periods.addStretch()
        overview_layout.addLayout(periods)
        window.overview_rows = QVBoxLayout()
        window.overview_rows.setSpacing(12)
        overview_layout.addLayout(window.overview_rows)
        window.overview_empty = QLabel("No available clips captured in this period.")
        role(window.overview_empty, "muted")
        window.overview_empty.hide()
        overview_layout.addWidget(window.overview_empty)
        window.overview_undated = QLabel()
        role(window.overview_undated, "muted")
        window.overview_undated.setWordWrap(True)
        window.overview_undated.hide()
        overview_layout.addWidget(window.overview_undated)
        overview_layout.addStretch()
        session_scroll.setWidget(overview_group)
        session.addWidget(session_scroll, 1)
        session_group = QWidget()
        session_group.setObjectName("sessionSetup")
        session_group.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        role(session_group, "transparent")
        session_setup = QVBoxLayout(session_group)
        session_setup.setContentsMargins(0, 0, 0, 0)
        session_setup.setSpacing(4)
        session_divider = QWidget()
        role(session_divider, "divider")
        session_divider.setFixedHeight(1)
        session_setup.addWidget(session_divider)
        session_setup.addSpacing(10)
        session_title_row, window.session_setup_heading = heading("", "circle-play")
        session_setup.addLayout(session_title_row)
        window.session_setup_states = QStackedWidget()
        active_session_page = QWidget()
        active_session = QVBoxLayout(active_session_page)
        active_session.setContentsMargins(0, 0, 0, 0)
        active_session.setSpacing(6)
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
        window.session_setup_states.addWidget(active_session_page)
        create_session_page = QWidget()
        create_session = QVBoxLayout(create_session_page)
        create_session.setContentsMargins(0, 0, 0, 0)
        create_session.setSpacing(8)
        create_session.setAlignment(Qt.AlignmentFlag.AlignTop)
        window.session_game_bar = SessionGameBar()
        create_session.addWidget(window.session_game_bar)
        window.session_game_legend = QLabel()
        role(window.session_game_legend, "muted")
        window.session_game_legend.setTextFormat(Qt.TextFormat.RichText)
        window.session_game_legend.setWordWrap(True)
        create_session.addWidget(window.session_game_legend)
        inactive_status = QLabel("Choose pending clips from the library to create a session.")
        role(inactive_status, "secondary")
        create_session.addWidget(inactive_status)
        scope_label = QLabel("Scope")
        role(scope_label, "muted")
        create_session.addWidget(scope_label)
        window.session_count = QSpinBox()
        window.session_count.setRange(1, 1000000)
        window.session_count.setValue(50)
        session_choices = QHBoxLayout()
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
        create_session.addLayout(session_choices)
        create_session.addWidget(
            button("Create Session", lambda: window.create_session(window.session_mode)),
            0,
            Qt.AlignmentFlag.AlignLeft,
        )
        window.session_setup_states.addWidget(create_session_page)
        session_setup.addWidget(window.session_setup_states)
        session.addWidget(session_group)
