from PySide6.QtCore import QT_TRANSLATE_NOOP, QCoreApplication, QEvent, Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .color import HDR_MAPPINGS, HDR_RANGES, ColorPolicy
from .i18n import language_preference
from .interface_mode import valid_mode
from .playback import playback_start_settings, start_offset_seconds
from .release_update import DEFAULT_DOWNLOAD_SOURCE, DOWNLOAD_SOURCES, download_source
from .share_profiles import SHARE_QUALITY_CHOICES, share_quality
from .theme import font, role
from .widgets import set_icon, tool

translate = QCoreApplication.translate

NVIDIA_OVERRIDE_HELP = QT_TRANSLATE_NOOP(
    "settings_dialog",
    "Some NVIDIA HDR recordings contain Limited-range video marked as Full, which can cause "
    "raised blacks and washed-out contrast. With HDR input range set to Automatic, this override "
    "interprets HDR recordings with supported NVIDIA filenames as Limited in playback, thumbnails "
    "and Share. Turning it off makes Automatic follow file metadata.\n\n"
    "File metadata, Limited and Full selections bypass this override. SDR recordings and original "
    "files remain unchanged. Filename conventions cannot reliably identify renamed recordings "
    "or establish recording provenance.",
)


class SettingsDialog(QDialog):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.setWindowTitle(translate("settings_dialog", "Settings"))
        self.resize(850, 560)
        layout = QVBoxLayout(self)
        tabs = QTabWidget()
        layout.addWidget(tabs)
        general = QWidget()
        preferences = QVBoxLayout(general)
        preferences.setSpacing(12)
        general_choices = QGridLayout()
        general_choices.setColumnStretch(2, 1)
        interface_label = QLabel(translate("settings_dialog", "&Interface"))
        self.interface_mode = QComboBox()
        self.interface_mode.addItem("Full", "full")
        self.interface_mode.addItem("Lite", "lite")
        self.interface_mode.setToolTip(
            translate("settings_dialog", "Lite shows Home, Browse and Games only.")
        )
        interface_label.setBuddy(self.interface_mode)
        self.interface_mode.setCurrentIndex(
            self.interface_mode.findData(valid_mode(window.settings.get("interface_mode")) or "full")
        )
        self.interface_mode.currentIndexChanged.connect(self.save_interface_mode)
        general_choices.addWidget(interface_label, 0, 0)
        general_choices.addWidget(self.interface_mode, 0, 1, Qt.AlignmentFlag.AlignLeft)

        language_label = QLabel(translate("settings_dialog", "&Language"))
        self.language = QComboBox()
        self.language.addItem(translate("settings_dialog", "System"), "system")
        self.language.addItem("English", "en")
        self.language.addItem("简体中文", "zh_CN")
        self.language.setCurrentIndex(
            self.language.findData(language_preference(window.settings.get("language")))
        )
        self.language.currentIndexChanged.connect(self.save_language)
        language_label.setBuddy(self.language)
        general_choices.addWidget(language_label, 1, 0)
        general_choices.addWidget(self.language, 1, 1, Qt.AlignmentFlag.AlignLeft)
        preferences.addLayout(general_choices)
        playback_title = (
            translate("settings_dialog", "Browse")
            if window.lite
            else translate("settings_dialog", "Browse · Editing · Export")
        )
        playback_group, playback = self.preference_group(playback_title)
        self.start_near_end = QCheckBox(
            translate("settings_dialog", "Start this many seconds from the end:")
        )
        self.start_near_end.setToolTip(
            translate(
                "settings_dialog",
                "Applies to videos without a valid I/O range. Saved ranges start at the In point.",
            )
        )
        self.start_near_end.setChecked(window.settings.get("start_near_end_enabled", True))
        offset_row = QHBoxLayout()
        self.start_offset = QSpinBox()
        self.start_offset.setProperty("playbackOffset", True)
        self.start_offset.setRange(1, 999)
        self.start_offset.setSingleStep(5)
        self.start_offset.setSuffix(translate("settings_dialog", " s"))
        self.start_offset.setValue(start_offset_seconds(window.settings))
        self.start_offset.setFixedWidth(52)
        self.start_offset.lineEdit().setTextMargins(0, 0, 0, 1)
        self.start_offset.setEnabled(self.start_near_end.isChecked())
        offset_row.addWidget(self.start_near_end, alignment=Qt.AlignmentFlag.AlignBaseline)
        offset_row.addWidget(self.start_offset, alignment=Qt.AlignmentFlag.AlignBaseline)
        offset_row.addStretch()
        start_options = QVBoxLayout()
        start_options.setSpacing(4)
        start_options.addLayout(offset_row)
        self.separate_start = QCheckBox(
            translate(
                "settings_dialog", "Use separate start positions for Browse, Editing, and Export"
            )
        )
        self.separate_start.setChecked(window.settings.get("start_near_end_separate", False))
        self.separate_start.setVisible(not window.lite)
        separate_row = QHBoxLayout()
        separate_row.setContentsMargins(12, 0, 0, 0)
        separate_row.addWidget(self.separate_start)
        separate_row.addStretch()
        start_options.addLayout(separate_row)
        playback.addLayout(start_options)
        self.separate_start_group = QWidget()
        role(self.separate_start_group, "outlinedGroup")
        separate_layout = QVBoxLayout(self.separate_start_group)
        separate_layout.setSpacing(8)
        self.pane_start_controls = {}
        for pane, text in (
            (
                "Browse",
                translate("settings_dialog", "Browse: start this many seconds from the end:"),
            ),
            (
                "Editing",
                translate("settings_dialog", "Editing: start this many seconds from the end:"),
            ),
            (
                "Export",
                translate("settings_dialog", "Export: start this many seconds from the end:"),
            ),
        ):
            enabled, seconds = playback_start_settings(window.settings, pane)
            row = QHBoxLayout()
            check = QCheckBox(text)
            check.setToolTip(self.start_near_end.toolTip())
            check.setChecked(enabled)
            offset = QSpinBox()
            offset.setProperty("playbackOffset", True)
            offset.setRange(1, 999)
            offset.setSingleStep(5)
            offset.setSuffix(translate("settings_dialog", " s"))
            offset.setValue(seconds)
            offset.setFixedWidth(52)
            offset.lineEdit().setTextMargins(0, 0, 0, 1)
            offset.setEnabled(enabled)
            row.addWidget(check, alignment=Qt.AlignmentFlag.AlignBaseline)
            row.addWidget(offset, alignment=Qt.AlignmentFlag.AlignBaseline)
            row.addStretch()
            separate_layout.addLayout(row)
            self.pane_start_controls[pane] = (check, offset)
            if window.lite and pane != "Browse":
                check.hide()
                offset.hide()
            check.toggled.connect(self.save_playback_preferences)
            offset.valueChanged.connect(self.save_playback_preferences)
        playback.addWidget(self.separate_start_group)
        self.unified_start_row = offset_row
        self.update_playback_controls()
        preferences.addWidget(playback_group)
        editing_group, editing = self.preference_group(translate("settings_dialog", "Editing"))
        self.paused_typing = QCheckBox(
            translate("settings_dialog", "Type to enter commands while video is paused")
        )
        self.paused_typing.setChecked(window.settings.get("paused_typing_enabled", True))
        self.paused_typing.toggled.connect(self.save_command_preferences)
        editing.addWidget(self.paused_typing)
        self.ghost_autocomplete = QCheckBox(
            translate("settings_dialog", "Show ghost expansions for command aliases")
        )
        self.ghost_autocomplete.setChecked(window.settings.get("ghost_autocomplete_enabled", True))
        self.ghost_autocomplete.toggled.connect(self.save_command_preferences)
        editing.addWidget(self.ghost_autocomplete)
        self.editing_tips = QCheckBox(translate("settings_dialog", "Show rotating Editing tips"))
        self.editing_tips.setChecked(window.settings.get("editing_tips_enabled", True))
        self.editing_tips.toggled.connect(self.save_command_preferences)
        editing.addWidget(self.editing_tips)
        size_row = QHBoxLayout()
        size_row.addWidget(QLabel(translate("settings_dialog", "Field markers and tips size:")))
        self.editing_bottom_size = QButtonGroup(self)
        size_choices = QHBoxLayout()
        size_choices.setSpacing(0)
        for index, size in enumerate((11, 12, 13)):
            control = QPushButton(f"{size} px")
            control.setCheckable(True)
            control.setChecked(size == window.editing_bottom_size())
            control.setProperty("periodSegment", True)
            control.setProperty("editingSizeChoice", True)
            control.setProperty(
                "periodPosition", "first" if index == 0 else "last" if index == 2 else "middle"
            )
            self.editing_bottom_size.addButton(control, size)
            size_choices.addWidget(control)
        self.editing_bottom_size.idClicked.connect(self.save_command_preferences)
        size_row.addLayout(size_choices)
        size_row.addStretch()
        editing.addLayout(size_row)
        preferences.addWidget(editing_group)
        editing_group.setVisible(not window.lite)
        titles_group, titles = self.preference_group(playback_title)
        self.lowercase_titles = QCheckBox(
            translate("settings_dialog", "Lowercase working titles and generated filenames")
        )
        self.lowercase_titles.setChecked(window.settings.get("lowercase_generated_titles", True))
        self.lowercase_titles.setToolTip(
            translate(
                "settings_dialog",
                "Keeps game codes uppercase. Custom filenames and original filename fallbacks "
                "keep their casing. Uncheck to use stored capitalization.",
            )
        )
        self.lowercase_titles.toggled.connect(self.save_title_preferences)
        titles.addWidget(self.lowercase_titles)
        preferences.addWidget(titles_group)
        share_group, share_layout = self.preference_group(translate("settings_dialog", "Share"))
        share_row = QHBoxLayout()
        share_label = QLabel(translate("settings_dialog", "Output quality:"))
        self.share_quality = QComboBox()
        for label, value in SHARE_QUALITY_CHOICES:
            self.share_quality.addItem(translate("share_profiles", label), value)
        self.share_quality.setCurrentIndex(self.share_quality.findData(
            share_quality(window.settings.get("share_quality", "native"))
        ))
        share_label.setBuddy(self.share_quality)
        share_row.addWidget(share_label)
        share_row.addWidget(self.share_quality)
        share_row.addStretch()
        share_layout.addLayout(share_row)
        share_explanation = QLabel(
            translate(
                "settings_dialog",
                "Native resolution retains existing Share quality and frame timing. "
                "Web creates H.264 MP4 up to 1080p and 60 fps, without upscaling, "
                "at 8 Mbps through 30 fps or 12 Mbps above 30 fps. "
                "Applies to subsequent Shares in Browse, Editing and Export.",
            )
        )
        share_explanation.setWordWrap(True)
        role(share_explanation, "secondary")
        share_layout.addWidget(share_explanation)
        self.share_quality.currentIndexChanged.connect(self.save_share_preference)
        preferences.addWidget(share_group)
        updates_group, updates_layout = self.preference_group(
            translate("settings_dialog", "Updates")
        )
        source_row = QHBoxLayout()
        source_label = QLabel(translate("settings_dialog", "Download source:"))
        self.update_download_source = QComboBox()
        for label, value in DOWNLOAD_SOURCES:
            self.update_download_source.addItem(translate("release_update", label), value)
        self.update_download_source.setCurrentIndex(self.update_download_source.findData(
            download_source(window.settings.get("update_download_source", DEFAULT_DOWNLOAD_SOURCE))
        ))
        source_label.setBuddy(self.update_download_source)
        source_row.addWidget(source_label)
        source_row.addWidget(self.update_download_source)
        source_row.addStretch()
        updates_layout.addLayout(source_row)
        updates_description = QLabel(
            translate(
                "settings_dialog",
                "gh-proxy.org mirrors release ZIP downloads. Version checks use GitHub. "
                "Downloaded ZIPs are verified against GitHub's SHA-256 digest.",
            )
        )
        updates_description.setWordWrap(True)
        role(updates_description, "secondary")
        updates_layout.addWidget(updates_description)
        self.update_download_source.currentIndexChanged.connect(self.save_update_source)
        preferences.addWidget(updates_group)
        preferences.addStretch()
        self.start_near_end.toggled.connect(self.save_playback_preferences)
        self.start_offset.valueChanged.connect(self.save_playback_preferences)
        self.separate_start.toggled.connect(self.save_playback_preferences)
        tabs.addTab(general, translate("settings_dialog", "General"))
        appearance = QWidget()
        appearance_layout = QVBoxLayout(appearance)
        theme_row = QHBoxLayout()
        theme_label = QLabel(translate("settings_dialog", "Theme:"))
        self.theme = QComboBox()
        for label, value in [
            (translate("settings_dialog", "System"), "system"),
            (translate("settings_dialog", "Light"), "light"),
            (translate("settings_dialog", "Dark"), "dark"),
        ]:
            self.theme.addItem(label, value)
        self.theme.setCurrentIndex(
            max(0, self.theme.findData(window.settings.get("theme", "light")))
        )
        theme_label.setBuddy(self.theme)
        theme_row.addWidget(theme_label)
        theme_row.addWidget(self.theme)
        theme_row.addStretch()
        appearance_layout.addLayout(theme_row)
        theme_explanation = QLabel(
            translate(
                "settings_dialog",
                "System follows the operating-system appearance. The toolbar control selects an "
                "explicit Light or Dark theme.",
            )
        )
        theme_explanation.setWordWrap(True)
        role(theme_explanation, "secondary")
        appearance_layout.addWidget(theme_explanation)
        export_group, export = self.preference_group(translate("settings_dialog", "Export"))
        self.nier_hotkey_labels = QCheckBox(translate("settings_dialog", "Export hotkey labels"))
        self.nier_hotkey_labels.setChecked(window.settings.get("nier_automata_hotkey_labels", False))
        self.nier_hotkey_labels.setToolTip(
            translate(
                "settings_dialog",
                "Show [A]dd selected, [S]kip selected and [R]emove selected in Export only",
            )
        )
        self.nier_hotkey_labels.toggled.connect(self.save_export_label_preference)
        export.addWidget(self.nier_hotkey_labels)
        explanation = QLabel(
            translate(
                "settings_dialog",
                "Show bracketed hotkey letters on Export selection actions. "
                "A, S and R shortcuts remain available in either label style.",
            )
        )
        explanation.setWordWrap(True)
        role(explanation, "secondary")
        export.addWidget(explanation)
        appearance_layout.addWidget(export_group)
        appearance_layout.addStretch()
        self.theme.currentIndexChanged.connect(self.save_theme_preference)
        tabs.addTab(appearance, translate("settings_dialog", "Appearance"))
        video = QWidget()
        video_layout = QVBoxLayout(video)
        video_layout.setSpacing(12)
        hdr_group, hdr_layout = self.preference_group(translate("settings_dialog", "HDR video"))
        policy = ColorPolicy.from_settings(window.settings)
        video_controls = QGridLayout()
        video_controls.setColumnStretch(2, 1)
        for index, (name, label, choices, selected) in enumerate(
            (
                (
                    "hdr_input_range",
                    translate("settings_dialog", "HDR input range:"),
                    HDR_RANGES,
                    policy.input_range,
                ),
                (
                    "hdr_sdr_mapping",
                    translate("settings_dialog", "HDR-to-SDR mapping:"),
                    HDR_MAPPINGS,
                    policy.mapping,
                ),
            )
        ):
            heading = QLabel(label)
            control = QComboBox()
            for text, value in choices:
                control.addItem(translate("color", text), value)
            control.setCurrentIndex(control.findData(selected))
            heading.setBuddy(control)
            video_controls.addWidget(heading, index, 0)
            video_controls.addWidget(control, index, 1)
            setattr(self, name, control)
            control.currentIndexChanged.connect(self.save_video_preferences)
        hdr_layout.addLayout(video_controls)
        nvidia_row = QHBoxLayout()
        nvidia_row.setSpacing(8)
        self.nvidia_hdr_override = QCheckBox(translate("settings_dialog", "NVIDIA HDR override"))
        self.nvidia_hdr_override.setChecked(policy.nvidia_override)
        self.nvidia_hdr_override.toggled.connect(self.save_video_preferences)
        nvidia_row.addWidget(self.nvidia_hdr_override)
        self.nvidia_override_help = tool(
            "circle-help",
            translate("settings_dialog", NVIDIA_OVERRIDE_HELP),
            lambda: QMessageBox.information(
                self,
                translate("settings_dialog", "NVIDIA HDR override"),
                translate("settings_dialog", NVIDIA_OVERRIDE_HELP),
            ),
        )
        self.nvidia_override_help.setAccessibleName(
            translate("settings_dialog", "About NVIDIA HDR override")
        )
        set_icon(self.nvidia_override_help, "circle-help", "text_secondary")
        nvidia_row.addWidget(self.nvidia_override_help)
        nvidia_row.addStretch()
        hdr_layout.addLayout(nvidia_row)
        explanation = QLabel(
            translate(
                "settings_dialog",
                "Input range applies to all HDR recordings in playback, thumbnails and Share. "
                "With NVIDIA HDR override enabled, Automatic uses Limited for supported NVIDIA filenames "
                "and file metadata otherwise. "
                "Filenames indicate a convention, not recording provenance. File metadata, Limited "
                "and Full bypass automatic correction.\n\n"
                "BT.2390 maps HDR to SDR for thumbnails and Share, and for playback on SDR displays. "
                "Native HDR playback remains HDR. Unavailable BT.2390 processing stops Share; "
                "Legacy can be selected explicitly. Original files and Project Export remain unchanged.",
            )
        )
        explanation.setWordWrap(True)
        role(explanation, "secondary")
        hdr_layout.addWidget(explanation)
        video_layout.addWidget(hdr_group)
        video_layout.addStretch()
        tabs.addTab(video, translate("settings_dialog", "Video"))
        tabs.setCurrentIndex(0)
        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close.rejected.connect(self.reject)
        layout.addWidget(close)
        self.installEventFilter(self)
        for widget in self.findChildren(QWidget):
            if widget.focusPolicy() == Qt.FocusPolicy.NoFocus:
                widget.installEventFilter(self)

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Type.MouseButtonPress:
            focused = self.focusWidget()
            if focused is not None and self.isAncestorOf(focused):
                focused.clearFocus()
        return super().eventFilter(watched, event)

    def preference_group(self, title):
        group = QWidget()
        role(group, "group")
        layout = QVBoxLayout(group)
        layout.setSpacing(8)
        heading = QLabel(title)
        heading.setFont(font("sm", "bold"))
        role(heading, "secondary")
        heading.setProperty("settingsGroupHeading", True)
        layout.addWidget(heading)
        layout.addSpacing(4)
        return group, layout

    def save_title_preferences(self):
        self.window.settings["lowercase_generated_titles"] = self.lowercase_titles.isChecked()
        self.window.save_settings()
        self.window.refresh_title_presentation()

    def save_export_label_preference(self):
        self.window.settings["nier_automata_hotkey_labels"] = self.nier_hotkey_labels.isChecked()
        self.window.save_settings()
        self.window.workspace.update_actions()

    def save_theme_preference(self):
        self.window.set_theme(self.theme.currentData())

    def save_share_preference(self):
        self.window.settings["share_quality"] = self.share_quality.currentData()
        self.window.save_settings()
        self.window.browse.picture_tag.refresh()

    def save_video_preferences(self):
        self.window.settings["hdr_input_range"] = self.hdr_input_range.currentData()
        self.window.settings["hdr_sdr_mapping"] = self.hdr_sdr_mapping.currentData()
        self.window.settings["nvidia_hdr_override"] = self.nvidia_hdr_override.isChecked()
        self.window.save_settings()
        self.window.refresh_video_preferences()

    def save_interface_mode(self):
        self.window.set_interface_mode(self.interface_mode.currentData(), self)

    def save_language(self):
        self.window.settings["language"] = self.language.currentData()
        self.window.save_settings()
        self.window.prompt_restart(
            translate("settings_dialog", "The language will change after DFSorter restarts."), self
        )

    def save_update_source(self):
        self.window.settings["update_download_source"] = self.update_download_source.currentData()
        self.window.save_settings()

    def save_playback_preferences(self):
        if not any(
            f"start_near_end_{pane.lower()}_seconds" in self.window.settings
            for pane in self.pane_start_controls
        ):
            for check, offset in self.pane_start_controls.values():
                check.blockSignals(True)
                offset.blockSignals(True)
                check.setChecked(self.start_near_end.isChecked())
                offset.setValue(self.start_offset.value())
                check.blockSignals(False)
                offset.blockSignals(False)
        self.update_playback_controls()
        self.window.settings["start_near_end_enabled"] = self.start_near_end.isChecked()
        self.window.settings["start_near_end_seconds"] = self.start_offset.value()
        self.window.settings["start_near_end_separate"] = self.separate_start.isChecked()
        if self.separate_start.isChecked() or any(
            f"start_near_end_{pane.lower()}_seconds" in self.window.settings
            for pane in self.pane_start_controls
        ):
            for pane, (check, offset) in self.pane_start_controls.items():
                prefix = f"start_near_end_{pane.lower()}"
                self.window.settings[f"{prefix}_enabled"] = check.isChecked()
                self.window.settings[f"{prefix}_seconds"] = offset.value()
        self.window.save_settings()

    def update_playback_controls(self):
        separate = self.separate_start.isChecked()
        self.start_near_end.setVisible(not separate)
        for index in range(self.unified_start_row.count()):
            widget = self.unified_start_row.itemAt(index).widget()
            if widget is not None:
                widget.setVisible(not separate)
        self.separate_start_group.setVisible(separate)
        self.start_offset.setEnabled(self.start_near_end.isChecked())
        for check, offset in self.pane_start_controls.values():
            offset.setEnabled(check.isChecked())

    def save_command_preferences(self):
        tips_were_enabled = self.window.settings.get("editing_tips_enabled", True)
        self.window.settings["paused_typing_enabled"] = self.paused_typing.isChecked()
        self.window.settings["ghost_autocomplete_enabled"] = self.ghost_autocomplete.isChecked()
        self.window.settings["editing_tips_enabled"] = self.editing_tips.isChecked()
        self.window.settings["editing_bottom_size"] = self.editing_bottom_size.checkedId()
        self.window.save_settings()
        self.window.update_command_state()
        if tips_were_enabled != self.editing_tips.isChecked():
            self.window.update_tips_enabled()
        self.window.update_editing_bottom_size()
