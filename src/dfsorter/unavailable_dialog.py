from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from PySide6.QtCore import QCoreApplication
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from .theme import font, role

translate = QCoreApplication.translate


def unavailable_groups(catalogue):
    groups = defaultdict(list)
    for clip in catalogue.clips():
        if not Path(clip["source_path"]).is_file():
            groups[str(Path(clip["source_path"]).parent)].append(clip)
    return dict(sorted(groups.items(), key=lambda item: item[0].casefold()))


def match_unavailable(clips, destination, media_info):
    destination = Path(destination)
    matches = {}
    missing = []
    mismatched = []
    for clip in clips:
        target = destination / Path(clip["source_path"]).name
        try:
            stamp = target.stat()
            if not target.is_file():
                raise OSError(translate("unavailable_dialog", "Not a file"))
        except OSError:
            missing.append(clip["source_path"])
            continue
        cached = media_info.get(clip["source_path"])
        if cached and cached["size"] is not None and stamp.st_size != cached["size"]:
            mismatched.append(clip["source_path"])
            continue
        matches[clip["clip_id"]] = (
            clip["source_path"],
            str(target),
            cached["size"] if cached else None,
        )
    return matches, missing, mismatched


class UnavailableClipsDialog(QDialog):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.dismissed = set()
        self.setWindowTitle(translate("unavailable_dialog", "Manage unavailable clips"))
        self.resize(980, 620)
        layout = QVBoxLayout(self)
        intro = QLabel(
            translate("unavailable_dialog", "Catalog clips whose original video files are missing or unreachable. "
            "Actions affect only unavailable entries in the selected folder.")
        )
        intro.setWordWrap(True)
        role(intro, "secondary")
        layout.addWidget(intro)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self.content = QWidget()
        self.rows = QVBoxLayout(self.content)
        self.rows.setSpacing(12)
        scroll.setWidget(self.content)
        layout.addWidget(scroll, 1)
        close = QPushButton(translate("unavailable_dialog", "Close"))
        close.clicked.connect(self.accept)
        footer = QHBoxLayout()
        footer.addStretch()
        footer.addWidget(close)
        layout.addLayout(footer)
        self.refresh()

    def refresh(self):
        while self.rows.count():
            item = self.rows.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
        groups = unavailable_groups(self.window.catalogue)
        visible = [(path, clips) for path, clips in groups.items() if path not in self.dismissed]
        if not visible:
            empty = QLabel(translate("unavailable_dialog", "No unavailable clips need review."))
            role(empty, "secondary")
            self.rows.addWidget(empty)
        for path, clips in visible:
            group = QWidget()
            body = QVBoxLayout(group)
            body.setContentsMargins(0, 4, 0, 8)
            body.setSpacing(5)
            header = QHBoxLayout()
            folder = QLabel(path)
            folder.setFont(font("md", "semibold"))
            folder.setWordWrap(True)
            folder.setToolTip(path)
            header.addWidget(folder, 1)
            for label, action in (
                (translate("unavailable_dialog", "Do nothing"), self.dismiss),
                (translate("unavailable_dialog", "Delete…"), self.delete),
                (translate("unavailable_dialog", "Reassociate…"), self.reassociate),
            ):
                button = QPushButton(label)
                button.clicked.connect(lambda checked=False, path=path, action=action: action(path))
                header.addWidget(button)
            body.addLayout(header)
            body.addWidget(self.summary(clips))
            self.rows.addWidget(group)
        self.rows.addStretch()

    def summary(self, clips):
        verdicts = Counter(clip["triage"] or "pending" for clip in clips)
        games = Counter(clip["game"] or translate("unavailable_dialog", "Uncategorized") for clip in clips)
        cached = [self.window.media_info.get(clip["source_path"], {}) for clip in clips]
        dates = []
        for info in cached:
            if info.get("created"):
                try:
                    value = datetime.fromisoformat(info["created"].replace("Z", "+00:00"))
                    dates.append(value.replace(tzinfo=value.tzinfo or timezone.utc))
                except ValueError:
                    pass
        known_sizes = [info["size"] for info in cached if info.get("size") is not None]
        date_text = (
            translate("unavailable_dialog", "{first:%Y-%m-%d}–{last:%Y-%m-%d} ({count} dated)").format(first=min(dates), last=max(dates), count=len(dates))
            if dates
            else translate("unavailable_dialog", "Date unavailable")
        )
        size_text = (
            translate("unavailable_dialog", "{total:.2f} GB cached ({count} of {count_2})").format(total=sum(known_sizes) / 1024 ** 3, count=len(known_sizes), count_2=len(clips))
            if known_sizes
            else translate("unavailable_dialog", "Size unavailable")
        )
        games_text = ", ".join(f"{name} {count}" for name, count in sorted(games.items()))
        video_count = (translate("unavailable_dialog", "{count} video") if len(clips) == 1
                       else translate("unavailable_dialog", "{count} videos")).format(count=len(clips))
        if self.window.lite:
            template = translate(
                "unavailable_dialog",
                "{video_count} · {keep} Keep · {discard} Delete later · {pending} Unsorted\n"
                "{games_text} · {date_text} · {size_text}",
            )
        else:
            template = translate(
                "unavailable_dialog",
                "{video_count} · {keep} Keep · {discard} Discard · {pending} Pending\n"
                "{games_text} · {date_text} · {size_text}",
            )
        details = QLabel(template.format(
            video_count=video_count,
            keep=verdicts["keep"],
            discard=verdicts["discard"],
            pending=verdicts["pending"],
            games_text=games_text,
            date_text=date_text,
            size_text=size_text,
        ))
        details.setWordWrap(True)
        role(details, "muted")
        return details

    def dismiss(self, path):
        self.dismissed.add(path)
        self.refresh()

    def delete(self, path):
        clips = unavailable_groups(self.window.catalogue).get(path, [])
        if not clips:
            self.refresh()
            return
        ids = {clip["clip_id"] for clip in clips}
        session = self.window.catalogue.state("session")
        in_session = len(ids.intersection(session["ids"])) if session else 0
        in_projects = len(
            ids.intersection(
                row["clip_id"]
                for row in self.window.catalogue.rows("SELECT DISTINCT clip_id FROM members")
            )
        )
        box = QMessageBox(self)
        box.setWindowTitle(translate("unavailable_dialog", "Delete unavailable catalog entries"))
        box.setText(path)
        box.setInformativeText(
            translate("unavailable_dialog", "Remove {count} unavailable catalog entries, including metadata? {in_session} are in the current review and {in_projects} are in projects. A database backup will be saved first. No video files will be deleted.").format(count=len(clips), in_session=in_session, in_projects=in_projects)
        )
        box.setDetailedText("\n".join(clip["source_path"] for clip in clips))
        remove = box.addButton(translate("unavailable_dialog", "Remove from catalog"), QMessageBox.ButtonRole.DestructiveRole)
        role(remove, "danger")
        cancel = box.addButton(QMessageBox.StandardButton.Cancel)
        box.setDefaultButton(cancel)
        box.exec()
        if box.clickedButton() is not remove:
            return
        try:
            backup = self.window.catalogue.backup()
            self.window.catalogue.remove_unavailable(ids)
            self.window.media_info = self.window.catalogue.media_cache()
            for clip_id in ids:
                self.window.drafts.pop(clip_id, None)
                self.window.history.pop(clip_id, None)
            if self.window.current_id in ids:
                self.window.current_id = None
                self.window.player.load(None)
            self.window.refresh_references()
            self.window.refresh_library()
            self.window.statusBar().showMessage(
                translate("unavailable_dialog", "Catalog entries removed. Backup: {backup}").format(backup=backup), 20000
            )
            self.refresh()
        except (ValueError, OSError) as error:
            QMessageBox.warning(self, translate("unavailable_dialog", "Unavailable clips"), str(error))

    def reassociate(self, path):
        clips = unavailable_groups(self.window.catalogue).get(path, [])
        if not clips:
            self.refresh()
            return
        destination = QFileDialog.getExistingDirectory(
            self, translate("unavailable_dialog", "Replacement folder for unavailable clips")
        )
        if not destination:
            return
        matches, missing, mismatched = match_unavailable(clips, destination, self.window.media_info)
        preview = QMessageBox(self)
        preview.setWindowTitle(translate("unavailable_dialog", "Review reassociation"))
        preview.setText(translate("unavailable_dialog", "{count} of {count_2} clips match in {destination}").format(count=len(matches), count_2=len(clips), destination=destination))
        preview.setInformativeText(
            translate("unavailable_dialog", "{count} filenames absent · {count_2} cached size mismatches. Matched clips keep their metadata and project and review references. Unmatched clips remain at their original paths.").format(count=len(missing), count_2=len(mismatched))
        )
        preview.setDetailedText(
            translate("unavailable_dialog", "Matched:\n")
            + "\n".join(path for _old, path, _size in matches.values())
            + translate("unavailable_dialog", "\n\nMissing:\n")
            + "\n".join(missing)
            + translate("unavailable_dialog", "\n\nSize mismatches:\n")
            + "\n".join(mismatched)
        )
        apply = preview.addButton(translate("unavailable_dialog", "Reassociate matched clips"), QMessageBox.ButtonRole.AcceptRole)
        apply.setEnabled(bool(matches))
        cancel = preview.addButton(QMessageBox.StandardButton.Cancel)
        preview.setDefaultButton(cancel)
        preview.exec()
        if preview.clickedButton() is not apply:
            return
        try:
            self.window.catalogue.reassociate_unavailable(matches, destination)
            self.window.media_info = self.window.catalogue.media_cache()
            self.window.refresh_references()
            self.window.refresh_library()
            self.refresh()
        except (ValueError, OSError) as error:
            QMessageBox.warning(self, translate("unavailable_dialog", "Unavailable clips"), str(error))
