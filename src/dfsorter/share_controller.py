from copy import deepcopy

from PySide6.QtCore import QCoreApplication, QSize, Qt, QTimer
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QWidget,
)

from .browse_share import HdrFlag, PictureTag
from .color import ColorPolicy
from .config import title
from .output import safe_stem
from .share_profiles import share_quality
from .theme import COLORS, role
from .widgets import button, icon, set_icon, success_check_icon

translate = QCoreApplication.translate


class ShareController:
    def __init__(self, window):
        self.window = window
        self.share_flash_timers = {}
        self.share_context = None
        self.share_watched_job = None
        self.share_completed = False
        self.share_ignored_jobs = set()

    def build_spinner(self):
        self.share_spinner = QTimer(self.window)
        self.share_spinner.setInterval(80)
        self.share_spinner.timeout.connect(self.window.advance_share_spinner)
        self.share_spinner_angle = 0

    def reset_for_panel_change(self):
        if self.share_watched_job is not None:
            self.share_ignored_jobs.add(id(self.share_watched_job))
        self.share_context = None
        self.share_watched_job = None
        self.share_completed = False

    def flash_share(self, control):
        control.setProperty("shareAccepted", True)
        control.style().unpolish(control)
        control.style().polish(control)
        timer = self.share_flash_timers.get(control)
        if timer is None:
            timer = QTimer(control)
            timer.setSingleShot(True)
            def reset():
                control.setProperty("shareAccepted", False)
                control.style().unpolish(control)
                control.style().polish(control)
            timer.timeout.connect(reset)
            self.share_flash_timers[control] = timer
        timer.start(1200)

    def update_share_controls(self):
        window = self.window
        context = (
            ("Browse", window.browse.clip["clip_id"]) if window.current_panel == "Browse" and window.browse.clip
            else ("Editing", window.current_id) if window.current_panel == "Editing" and window.current_id
            else ("Export", window.workspace.preview_clip()["clip_id"])
            if window.current_panel == "Export" and window.workspace.preview_clip()
            else None
        )
        if context != self.share_context:
            if (
                self.share_watched_job is not None
                and self.share_context is not None
                and (context is None or context[1] != self.share_context[1])
            ):
                self.share_ignored_jobs.add(id(self.share_watched_job))
            self.share_context = context
            self.share_watched_job = None
            self.share_completed = False
        active_job = window.activities.active_share(context[1]) if context else None
        if active_job and id(active_job) not in self.share_ignored_jobs:
            self.share_watched_job = active_job
            self.share_completed = False
        elif self.share_watched_job:
            self.share_completed = self.share_watched_job.state == "Completed"
            self.share_watched_job = None
        self.share_ignored_jobs.intersection_update(
            id(job) for job in window.activities.jobs
            if job.kind == "Share" and job.state in {"Queued", "Running", "Cancelling"}
        )
        sharing_browse = bool(window.browse.clip and window.activities.active_share(
            window.browse.clip["clip_id"]
        ))
        sharing_edit = bool(window.activities.active_share(window.current_id))
        if not sharing_browse:
            window.browse.share_button.setIcon(QIcon())
            set_icon(window.browse.fullscreen_share_button, "share-2")
        window.browse.update_share()
        export_clip = window.workspace.preview_clip() if window.current_panel == "Export" else None
        export_id = export_clip["clip_id"] if export_clip else None
        sharing_export = bool(export_id and window.activities.active_share(export_id))
        for pane, control, clip_id, sharing in (
            ("Editing", window.edit_share_button, window.current_id, sharing_edit),
            ("Export", window.workspace.share_button, export_id, sharing_export),
        ):
            completed = bool(clip_id and self.share_completed and context == (pane, clip_id))
            control.setEnabled(bool(clip_id) and not sharing and not completed)
            hint = (
                translate("share_controller", "Share in progress · Open Output Jobs for progress")
                if sharing
                else translate("share_controller", "Shared")
                if completed
                else translate("share_controller", "Share")
            )
            control.setToolTip(hint)
            control.setAccessibleName(hint)
            if control.property("shareCompleted") != completed:
                control.setProperty("shareCompleted", completed)
                control.style().unpolish(control)
                control.style().polish(control)
            if not sharing:
                if completed:
                    control.setIcon(success_check_icon(20))
                else:
                    set_icon(control, "share-2")
        if sharing_edit or sharing_browse or sharing_export:
            if not self.share_spinner.isActive():
                self.share_spinner.start()
            window.advance_share_spinner()
        else:
            self.share_spinner.stop()

    def advance_share_spinner(self):
        window = self.window
        self.share_spinner_angle = (self.share_spinner_angle + 30) % 360
        for control, clip_id, size in (
            (window.browse.share_button,
             window.browse.clip["clip_id"] if window.browse.clip else None, 16),
            (window.browse.fullscreen_share_button,
             window.browse.clip["clip_id"] if window.browse.clip else None, 20),
            (window.edit_share_button, window.current_id, 20),
            (window.workspace.share_button,
             window.workspace.preview_clip()["clip_id"]
             if window.current_panel == "Export" and window.workspace.preview_clip() else None, 20),
        ):
            if not window.activities.active_share(clip_id):
                continue
            source = icon("loader-circle", COLORS["text_disabled"], size=size).pixmap(size, size)
            pixmap = QPixmap(size, size)
            pixmap.fill(Qt.GlobalColor.transparent)
            painter = QPainter(pixmap)
            painter.translate(size / 2, size / 2)
            painter.rotate(self.share_spinner_angle)
            painter.drawPixmap(-size // 2, -size // 2, source)
            painter.end()
            control.setIcon(QIcon(pixmap))
            control.setIconSize(QSize(size, size))

    def share(self):
        # Keep share_clip injectable through the Window module.
        from .ui import share_clip

        window = self.window
        if window.current_panel == "Browse":
            window.browse.share()
            return
        try:
            clip = deepcopy(window.selected_clip())
        except ValueError as error:
            window.error(error)
            return
        if window.activities.active_share(clip["clip_id"]):
            return
        if self.share_completed and self.share_context == (window.current_panel, clip["clip_id"]):
            return
        dialog = QDialog(window)
        dialog.setWindowTitle(translate("share_controller", "Share clip"))
        layout = QFormLayout(dialog)
        mode = QComboBox()
        valid_range = clip["in_ms"] is not None and clip["out_ms"] is not None
        if valid_range:
            mode.addItem(
                translate(
                    "share_controller",
                    "Selected range · {value:.3f}–{value_2:.3f}s · {value_3:.3f}s",
                ).format(
                    value=clip["in_ms"] / 1000,
                    value_2=clip["out_ms"] / 1000,
                    value_3=(clip["out_ms"] - clip["in_ms"]) / 1000,
                ),
                True,
            )
        mode.addItem(translate("share_controller", "Whole clip"), False)
        layout.addRow(translate("share_controller", "Share"), mode)
        color_policy = ColorPolicy.from_settings(window.settings).for_source(clip["source_path"])
        hdr = bool(window.media_info.get(clip["source_path"], {}).get("hdr"))
        picture_tag = PictureTag(window)
        hdr_flag = HdrFlag()
        picture_row = QWidget()
        picture_layout = QHBoxLayout(picture_row)
        picture_layout.setContentsMargins(0, 0, 0, 0)
        picture_layout.addWidget(picture_tag)
        picture_layout.addWidget(hdr_flag)
        hdr_flag.set_summary(color_policy.summary if hdr else "")
        picture_layout.addStretch()
        layout.addRow(translate("share_controller", "Picture"), picture_row)
        picture_label = layout.labelForField(picture_row)
        picture_label.setBuddy(picture_tag)
        picture_label.setMinimumHeight(picture_tag.minimumHeight())
        layout.setRowVisible(picture_row, hdr)

        def show_picture_row(available):
            visible = available or hdr
            layout.setRowVisible(picture_row, visible)
            if visible and dialog.isVisible():
                layout.activate()
                dialog.resize(dialog.size().expandedTo(dialog.sizeHint()))

        picture_tag.availability_changed.connect(show_picture_row)
        layout.addRow(
            QLabel(
                translate("share_controller", "H.264 MP4 · All audio tracks mixed to stereo AAC")
            )
        )
        if hdr:
            color_summary = QLabel(color_policy.summary)
            color_summary.setWordWrap(True)
            role(color_summary, "secondary")
            layout.addRow(color_summary)
        if window.atomic_edit and window.command.text():
            window.error(
                translate("share_controller", "Submit the command with Enter before sharing.")
            )
            return
        if window.atomic_edit and not window.ensure_range_complete():
            return
        if window.current_panel in {"Editing", "Export"} and window.has_pending_range():
            layout.addRow(
                QLabel(
                    translate(
                        "share_controller",
                        "Range changes are pending; selected range uses the saved markers.",
                    )
                )
            )
        destination = QLineEdit(window.settings.get("share_folder", ""))
        layout.addRow(translate("share_controller", "Output folder"), destination)

        def browse():
            folder = QFileDialog.getExistingDirectory(
                dialog, translate("share_controller", "Share folder"), destination.text()
            )
            if folder:
                destination.setText(folder)

        layout.addRow(button(translate("share_controller", "Browse"), browse))
        custom = QLineEdit()
        custom.setObjectName("shareCustomFilename")
        custom.setPlaceholderText(
            translate("share_controller", "Leave empty to generate; .mp4 is appended")
        )
        layout.addRow(translate("share_controller", "Custom filename stem"), custom)
        all_fields = QCheckBox(translate("share_controller", "All fields"))
        all_fields.setObjectName("shareAllFields")
        layout.addRow(all_fields)
        prefix = QCheckBox(translate("share_controller", "Game code prefix"))
        prefix.setObjectName("shareGamePrefix")
        layout.addRow(prefix)
        game = window.registry.game(clip["game"])
        checks = []
        for field in game.display_order if game else ["mainline"]:
            check = QCheckBox(field)
            check.setObjectName(f"shareField_{field}")
            checks.append(check)
            layout.addRow(check)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addRow(buttons)
        confirm = buttons.button(QDialogButtonBox.StandardButton.Ok)

        def update_choices():
            all_fields.blockSignals(True)
            all_fields.setChecked(bool(checks) and all(check.isChecked() for check in checks))
            all_fields.blockSignals(False)
            usable_prefix = bool(game and game.code.strip() and prefix.isChecked())
            confirm.setEnabled(
                bool(custom.text().strip())
                or any(check.isChecked() for check in checks)
                or usable_prefix
            )

        def toggle_all(checked):
            for check in checks:
                check.setChecked(checked)
            update_choices()

        all_fields.toggled.connect(toggle_all)
        for check in checks:
            check.toggled.connect(update_choices)
        prefix.toggled.connect(update_choices)
        custom.textChanged.connect(update_choices)
        update_choices()
        picture_tag.load(clip)
        result = dialog.exec()
        picture_request = picture_tag.request()
        picture_tag.load(None)
        dialog.deleteLater()
        if result != QDialog.DialogCode.Accepted:
            return
        folder = destination.text().strip()
        if not folder:
            window.error(translate("share_controller", "Choose a share folder"))
            return
        window.settings["share_folder"] = folder
        window.save_settings()
        fields = [check.text() for check in checks if check.isChecked()]
        custom_name = custom.text().strip() or None
        folders = window.catalogue.folders()
        include_prefix = prefix.isChecked()
        selected_range = mode.currentData()
        quality = share_quality(window.settings.get("share_quality", "native"))
        color_policy = ColorPolicy.from_settings(window.settings).for_source(clip["source_path"])
        lowercase = window.settings.get("lowercase_generated_titles", True)
        stem = custom_name or title(clip, window.registry, fields, include_prefix, lowercase=lowercase)
        window.activities.submit(
            "Share",
            translate("share_controller", "Share · {game}").format(
                game=clip["game"] or translate("share_controller", "Unassigned")
            ),
            lambda cancelled, progress: share_clip(
                clip,
                window.registry,
                folder,
                folders,
                stem,
                None,
                False,
                cancelled,
                selected_range=selected_range,
                detailed_progress=progress,
                quality=quality,
                color_policy=color_policy,
                picture_request=picture_request, catalogue=window.catalogue,
            ),
            clip_id=clip["clip_id"], subtitle=f"{safe_stem(stem)}.mp4",
            destination=folder,
        )
        window.flash_share(window.workspace.share_button if window.current_panel == "Export"
                         else window.edit_share_button)
