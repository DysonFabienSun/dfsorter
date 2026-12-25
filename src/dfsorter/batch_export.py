"""Lite batch export from one capture folder: clip filtering and the setup dialog."""

import re
import shutil
import sqlite3
from collections import Counter
from datetime import date, datetime, time, timedelta
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import QCoreApplication, Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .date_input import DateInput, parse_capture_date
from .output import check_destination, prepare_batch_manifest, safe_stem
from .theme import role
from .ui_menus import CheckMenu
from .widgets import FilenamePreview, storage_gb

translate = QCoreApplication.translate

PRESET_DAYS = {"today": 1, "week": 7, "month": 30}
TIME_PATTERN = re.compile(r"([0-9]{1,2}):([0-9]{2})")


def _local(day, clock=time()):
    return datetime.combine(day, clock).astimezone()


def _boundary(text, today, *, through):
    """Read a date with an optional time; Through bounds are exclusive."""
    parts = text.split()
    if not parts:
        return None
    day = parse_capture_date(parts[0], today=today)
    if len(parts) == 1:
        return _local(day + timedelta(days=1) if through else day)
    match = TIME_PATTERN.fullmatch(parts[1])
    if len(parts) > 2 or match is None:
        raise ValueError
    moment = _local(day, time(int(match[1]), int(match[2])))
    return moment + timedelta(minutes=1) if through else moment


def capture_period(preset, start_text="", end_text="", *, today=None):
    """Return None for All, otherwise a half-open local (start, end) period."""
    today = today or date.today()
    if preset == "all":
        return None
    if preset in PRESET_DAYS:
        return (_local(today - timedelta(days=PRESET_DAYS[preset] - 1)),
                _local(today + timedelta(days=1)))
    try:
        start = _boundary(start_text, today, through=False)
        end = _boundary(end_text, today, through=True)
    except (ValueError, OverflowError, OSError):
        raise ValueError(translate(
            "batch_export", "Enter dates as YYYY-M-D or M-D, optionally followed by HH:MM."
        )) from None
    if start and end and start >= end:
        raise ValueError(translate("batch_export", "From must not be later than Through."))
    return start, end


def select_clips(clips, *, games, verdicts, period, captured, available):
    """Filter clips and count those left out for a missing capture time or source.

    games is None for every game; None inside games or verdicts means no game or Unsorted.
    """
    selected = []
    without_time = unavailable = 0
    for clip in clips:
        if games is not None and (clip["game"] or None) not in games:
            continue
        if clip["triage"] not in verdicts:
            continue
        if period is not None:
            moment = captured(clip)
            if moment is None:
                without_time += 1
                continue
            start, end = period
            if (start and moment < start) or (end and moment >= end):
                continue
        if not available(clip):
            unavailable += 1
            continue
        selected.append(clip)
    return selected, without_time, unavailable


def folder_name(path):
    return Path(path).name or str(path)


def folder_clips(catalogue, folder_id):
    """Return the folder's clips, without intentionally deleted originals."""
    ids = {
        row["clip_id"]
        for row in catalogue.rows("SELECT clip_id FROM sources WHERE folder_id=?", (folder_id,))
    } - catalogue.hidden_deleted_ids()
    return [clip for clip in catalogue.clips() if clip["clip_id"] in ids]


def source_sizes(clips):
    sizes = {}
    for clip in clips:
        source = Path(clip["source_path"])
        try:
            sizes[clip["clip_id"]] = source.stat().st_size if source.is_file() else None
        except OSError:
            sizes[clip["clip_id"]] = None
    return sizes


def free_bytes(destination):
    """Free space where the destination would be created, or None if it cannot be read."""
    path = Path(destination).resolve()
    for candidate in (path, *path.parents):
        if candidate.exists():
            try:
                return shutil.disk_usage(candidate).free
            except OSError:
                return None
    return None


class GameChecklistButton(QPushButton):
    """A menu of games that all start checked, with All games to check or clear them."""

    selectionChanged = Signal()

    def __init__(self, options):
        super().__init__()
        self.setAccessibleName(translate("batch_export", "Games filter"))
        menu = CheckMenu(self)
        self.all_action = menu.addAction(translate("batch_export", "All games"))
        self.all_action.setCheckable(True)
        self.all_action.setChecked(True)
        menu.addSeparator()
        self.game_actions = {}
        for name, label in options:
            action = menu.addAction(label)
            action.setCheckable(True)
            action.setChecked(True)
            action.toggled.connect(self._refresh)
            self.game_actions[name] = action
        self.all_action.triggered.connect(self._toggle_all)
        self.setMenu(menu)
        self._refresh()

    def selected_values(self):
        return {name for name, action in self.game_actions.items() if action.isChecked()}

    def _toggle_all(self, checked):
        for action in self.game_actions.values():
            action.blockSignals(True)
            action.setChecked(checked)
            action.blockSignals(False)
        self._refresh()

    def _refresh(self, *_):
        count = len(self.selected_values())
        self.all_action.setChecked(count == len(self.game_actions))
        self.setText(translate("batch_export", "Games ({count})").format(count=count))
        self.selectionChanged.emit()


class BatchExportDialog(QDialog):
    def __init__(self, window, folder_id):
        super().__init__(window)
        self.window = window
        self.folder_id = folder_id
        folder = next(
            folder for folder in window.catalogue.folders() if folder["folder_id"] == folder_id
        )
        self.name = folder_name(folder["path"])
        self.job_id = None
        self.setWindowModality(Qt.WindowModality.WindowModal)
        self.setWindowTitle(
            translate("batch_export", "Batch export · {folder}").format(folder=self.name)
        )
        self.resize(640, 480)
        self.read_clips()
        saved = window.settings.get("batch_export")
        saved = saved if isinstance(saved, dict) else {}

        body = QVBoxLayout(self)
        body.setContentsMargins(16, 16, 16, 16)
        body.setSpacing(16)

        def section(title):
            layout = QVBoxLayout()
            layout.setSpacing(8)
            heading = QLabel(title)
            role(heading, "formHeading")
            layout.addWidget(heading)
            body.addLayout(layout)
            return layout

        def segments(choices, checked):
            row = QHBoxLayout()
            row.setSpacing(0)
            group = QButtonGroup(self)
            controls = {}
            for index, (value, text) in enumerate(choices):
                control = QPushButton(text)
                control.setCheckable(True)
                control.setAutoDefault(False)
                control.setProperty("periodSegment", True)
                control.setProperty(
                    "periodPosition",
                    "first" if index == 0 else "last" if index == len(choices) - 1 else "middle",
                )
                control.setChecked(value == checked)
                group.addButton(control)
                row.addWidget(control)
                controls[value] = control
            return row, group, controls

        clips_section = section(translate("batch_export", "Clips"))
        row = QHBoxLayout()
        row.setSpacing(16)
        counts = Counter(clip["game"] or None for clip in self.clips)
        self.games = GameChecklistButton([
            (name, translate("batch_export", "{game} ({count})").format(
                game=translate("batch_export", "No game") if name is None else name,
                count=counts[name],
            ))
            for name in sorted(counts, key=lambda name: (name is None, -counts[name], name or ""))
        ])
        self.games.setAutoDefault(False)
        row.addWidget(self.games)
        self.verdicts = {}
        for value, text, checked in (
            (None, translate("batch_export", "Unsorted"), True),
            ("keep", translate("batch_export", "Keep"), True),
            ("discard", translate("batch_export", "Delete later"), False),
        ):
            control = QCheckBox(text)
            control.setChecked(checked)
            self.verdicts[value] = control
            row.addWidget(control)
        row.addStretch()
        clips_section.addLayout(row)
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(QLabel(translate("batch_export", "When")))
        choices, self.when_group, self.when = segments((
            ("all", translate("batch_export", "All")),
            ("today", translate("batch_export", "Today")),
            ("week", translate("batch_export", "Last 7 days")),
            ("month", translate("batch_export", "Last 30 days")),
            ("custom", translate("batch_export", "Custom")),
        ), "all")
        row.addLayout(choices)
        row.addStretch()
        clips_section.addLayout(row)
        self.custom_row = QWidget()
        row = QHBoxLayout(self.custom_row)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        self.from_input = DateInput()
        self.through_input = DateInput()
        for text, control in (
            (translate("batch_export", "From"), self.from_input),
            (translate("batch_export", "Through"), self.through_input),
        ):
            row.addWidget(QLabel(text))
            control.setPlaceholderText("YYYY-MM-DD HH:MM")
            control.setToolTip(translate(
                "batch_export", "YYYY-M-D or M-D, optionally followed by HH:MM · Local time"
            ))
            control.setAccessibleName(text)
            row.addWidget(control, 1)
        clips_section.addWidget(self.custom_row)
        self.date_error = QLabel()
        self.date_error.setWordWrap(True)
        role(self.date_error, "error")
        clips_section.addWidget(self.date_error)

        destination = section(translate("batch_export", "Destination"))
        row = QHBoxLayout()
        row.setSpacing(8)
        saved_destination = saved.get("destination")
        if not isinstance(saved_destination, str):
            saved_destination = window.settings.get("export_folder", "")
        self.destination = QLineEdit(saved_destination)
        self.destination.setAccessibleName(translate("batch_export", "Export output folder"))
        row.addWidget(self.destination, 1)
        choose = QPushButton(translate("batch_export", "Choose…"))
        choose.setAutoDefault(False)
        choose.clicked.connect(self.choose_folder)
        row.addWidget(choose)
        destination.addLayout(row)

        filenames = section(translate("batch_export", "Filenames"))
        row = QHBoxLayout()
        row.setSpacing(16)
        self.custom_titles = QCheckBox(translate("batch_export", "Use custom titles"))
        self.custom_titles.setChecked(saved.get("custom_titles") is True)
        row.addWidget(self.custom_titles)
        self.game_code = QCheckBox()
        self.game_code.setChecked(saved.get("game_code", True) is not False)
        row.addWidget(self.game_code)
        row.addStretch()
        filenames.addLayout(row)
        self.preview = FilenamePreview()
        filenames.addWidget(self.preview)
        hint = QLabel(translate("batch_export", "Clips without a title keep their original names."))
        hint.setWordWrap(True)
        role(hint, "secondary")
        filenames.addWidget(hint)

        organization = section(translate("batch_export", "Folder organization"))
        choices, self.layout_group, self.layouts = segments((
            (True, translate("batch_export", "By game")),
            (False, translate("batch_export", "Flat")),
        ), saved.get("by_game", True) is not False)
        choices.addStretch()
        organization.addLayout(choices)
        body.addStretch()

        footer = QVBoxLayout()
        footer.setSpacing(8)
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        footer.addWidget(self.summary)
        self.left_out = QLabel()
        self.left_out.setWordWrap(True)
        role(self.left_out, "secondary")
        footer.addWidget(self.left_out)
        self.space_warning = QLabel(
            translate("batch_export", "Not enough free space at the destination.")
        )
        self.space_warning.setWordWrap(True)
        role(self.space_warning, "warning")
        footer.addWidget(self.space_warning)
        explanation = QLabel(translate(
            "batch_export", "Copies complete original files. Originals stay where they are."
        ))
        explanation.setWordWrap(True)
        role(explanation, "helper")
        footer.addWidget(explanation)
        self.error = QLabel()
        self.error.setWordWrap(True)
        role(self.error, "error")
        self.error.hide()
        footer.addWidget(self.error)
        buttons = QHBoxLayout()
        buttons.addStretch()
        cancel = QPushButton(translate("batch_export", "Cancel"))
        cancel.setAutoDefault(False)
        cancel.clicked.connect(self.reject)
        buttons.addWidget(cancel)
        self.submit_button = QPushButton(translate("batch_export", "Export"))
        self.submit_button.setDefault(True)
        role(self.submit_button, "primary")
        self.submit_button.clicked.connect(self.submit)
        buttons.addWidget(self.submit_button)
        footer.addLayout(buttons)
        body.addLayout(footer)

        self.games.selectionChanged.connect(self.refresh)
        for control in (*self.verdicts.values(), self.custom_titles, self.game_code):
            control.toggled.connect(self.refresh)
        self.when_group.buttonToggled.connect(self.refresh)
        for control in (self.from_input, self.through_input, self.destination):
            control.textChanged.connect(self.refresh)
        self.refresh()

    def read_clips(self):
        self.clips = folder_clips(self.window.catalogue, self.folder_id)
        self.sizes = source_sizes(self.clips)

    def selection(self):
        preset = next(value for value, control in self.when.items() if control.isChecked())
        period = capture_period(preset, self.from_input.text(), self.through_input.text())
        return select_clips(
            self.clips,
            games=self.games.selected_values(),
            verdicts={value for value, control in self.verdicts.items() if control.isChecked()},
            period=period,
            captured=self.window.capture_datetime,
            available=lambda clip: self.sizes[clip["clip_id"]] is not None,
        )

    def manifest(self, clips, destination):
        return prepare_batch_manifest(
            clips, self.window.registry, destination, self.window.catalogue.folders(),
            custom_titles=self.custom_titles.isChecked(),
            game_code=self.game_code.isChecked(),
            by_game=self.layouts[True].isChecked(),
        )

    def refresh(self, *_):
        self.error.clear()
        self.error.hide()
        self.custom_row.setVisible(self.when["custom"].isChecked())
        try:
            selected, without_time, unavailable = self.selection()
            date_error = ""
        except ValueError as error:
            selected, without_time, unavailable = [], 0, 0
            date_error = str(error)
        self.date_error.setText(date_error)
        self.date_error.setVisible(bool(date_error))
        size = sum(self.sizes[clip["clip_id"]] for clip in selected)
        self.summary.setText(
            (translate("batch_export", "{count} clip · {size}") if len(selected) == 1
             else translate("batch_export", "{count} clips · {size}"))
            .format(count=len(selected), size=storage_gb(size))
        )
        notes = []
        if without_time:
            notes.append(
                (translate("batch_export", "{count} clip without a capture time left out")
                 if without_time == 1
                 else translate("batch_export", "{count} clips without a capture time left out"))
                .format(count=without_time)
            )
        if unavailable:
            notes.append(
                (translate("batch_export", "{count} unavailable clip left out")
                 if unavailable == 1
                 else translate("batch_export", "{count} unavailable clips left out"))
                .format(count=unavailable)
            )
        self.left_out.setText("\n".join(notes))
        self.left_out.setVisible(bool(notes))
        destination = self.destination.text().strip()
        free = free_bytes(destination) if destination else None
        short = free is not None and free < size
        self.space_warning.setVisible(short)
        self.refresh_preview(selected)
        self.submit_button.setEnabled(bool(selected) and bool(destination) and not short)

    def refresh_preview(self, selected):
        titled = next((clip for clip in selected if (clip.get("mainline") or "").strip()), None)
        game = self.window.registry.game(titled["game"]) if titled else None
        self.game_code.setText(
            translate("batch_export", "Game code [{code}]").format(code=game.code)
            if game else translate("batch_export", "Game code")
        )
        self.game_code.setEnabled(self.custom_titles.isChecked())
        if titled is None:
            self.preview.set_filename(
                translate("batch_export", "No titled clip available for a filename preview.")
            )
            return
        source = Path(titled["source_path"])
        stem = source.stem
        spans = []
        if self.custom_titles.isChecked():
            custom = titled["mainline"].strip()
            stem = f"{game.code}_{custom}" if self.game_code.isChecked() and game else custom
            spans = [("mainline", len(stem) - len(custom), len(custom))]
            stem = safe_stem(stem, text_spans=spans)
        self.preview.set_filename(
            stem + source.suffix, [(start, length) for _, start, length in spans],
        )

    def choose_folder(self):
        folder = QFileDialog.getExistingDirectory(
            self, translate("batch_export", "Export folder"), self.destination.text()
        )
        if folder:
            self.destination.setText(folder)

    def show_error(self, message):
        self.error.setText(message)
        self.error.show()

    def submit(self):
        window = self.window
        if not self.submit_button.isEnabled():
            return
        if window.worker is not None or window.close_requested:
            self.show_error(translate("batch_export", "Wait for the current operation to finish"))
            return
        try:
            # Freeze from the current catalogue and files, not the values read when opened.
            self.read_clips()
            selected, _, _ = self.selection()
            destination = self.destination.text().strip()
            root = check_destination(destination, window.catalogue.folders())
            if root.exists() and not root.is_dir():
                raise ValueError(translate("batch_export", "Output destination must be a folder"))
            if any(parent.exists() and not parent.is_dir() for parent in root.parents):
                raise ValueError(translate(
                    "batch_export", "Output destination has a file in its folder path"
                ))
            manifest = self.manifest(selected, destination)
            if not manifest["items"]:
                raise ValueError(translate("batch_export", "No clips to export."))
            manifest["project_name"] = self.name
            job_id = str(uuid4())
            window.catalogue.save_export_job(job_id, manifest, "Queued")
        except (ValueError, OSError, sqlite3.Error) as error:
            self.refresh()
            self.show_error(str(error))
            return
        self.job_id = job_id
        window.settings["batch_export"] = {
            "destination": destination,
            "custom_titles": self.custom_titles.isChecked(),
            "game_code": self.game_code.isChecked(),
            "by_game": self.layouts[True].isChecked(),
        }
        try:
            window.save_settings()
        except OSError as error:
            window.notifications.report(
                "settings",
                translate("batch_export", "Job queued; application preferences could not be saved"),
                str(error),
            )
        self.accept()
        window.add_export_job(
            job_id, translate("batch_export", "Export · {project}").format(project=self.name)
        )
