from collections import defaultdict
from pathlib import Path

from PySide6.QtCore import QCoreApplication
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHeaderView,
    QLabel,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
)

from .theme import role

translate = QCoreApplication.translate


def size_text(size):
    return translate("deletion_dialog", "{gigabytes:.2f} GB ({bytes:,} bytes)").format(
        gigabytes=size / (1024**3), bytes=size
    )


class DeletionDialog(QDialog):
    def __init__(self, candidates, parent=None, *, recycle=False):
        super().__init__(parent)
        self.setWindowTitle(
            translate("deletion_dialog", "Move marked clips to Recycle Bin")
            if recycle
            else translate("deletion_dialog", "Permanently delete discarded originals")
        )
        self.resize(1050, 620)
        self.candidates = tuple(item for item in candidates if not item.problem)
        layout = QVBoxLayout(self)
        warning = QLabel(
            translate(
                "deletion_dialog",
                "Includes all clips marked for deletion, even from disabled or removed capture folders. "
                "Current filters do not apply. Catalog records and sidecars remain.",
            )
            if recycle
            else translate(
                "deletion_dialog",
                "All discarded clips known to the library, including disabled or removed capture "
                "folders. Current filters do not apply. Only original video files are deleted; "
                "catalog records, project and review references and sidecars remain.\n"
                "Permanent deletion bypasses the Recycle Bin and cannot be undone.",
            )
        )
        warning.setWordWrap(True)
        layout.addWidget(warning)
        count = len(self.candidates)
        total = sum(item.size for item in self.candidates)
        if recycle:
            summary_text = translate(
                "deletion_dialog",
                "{count} videos to move · Estimated total: {size}\n{excluded} unavailable / unsafe "
                "files excluded. Sizes are logical file sizes; disk space recovered may differ.",
            )
        else:
            summary_text = translate(
                "deletion_dialog",
                "{count} videos to delete · Estimated total: {size}\n{excluded} unavailable / unsafe "
                "files excluded. Sizes are logical file sizes; disk space recovered may differ.",
            )
        summary = QLabel(
            summary_text.format(
                count=count, size=size_text(total), excluded=len(candidates) - count
            )
        )
        summary.setWordWrap(True)
        layout.addWidget(summary)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(
            [
                translate("deletion_dialog", "Folder / full video path"),
                translate("deletion_dialog", "Videos"),
                translate("deletion_dialog", "Date"),
                translate("deletion_dialog", "Size / status"),
            ]
        )
        grouped = defaultdict(list)
        for item in candidates:
            grouped[str(Path(item.display_path or item.path).parent)].append(item)
        for folder, items in sorted(grouped.items(), key=lambda entry: entry[0].casefold()):
            eligible = [item for item in items if not item.problem]
            group = QTreeWidgetItem(
                self.tree,
                [
                    folder,
                    translate("deletion_dialog", "{count} to move / {count_2} marked").format(
                        count=len(eligible), count_2=len(items)
                    )
                    if recycle
                    else translate(
                        "deletion_dialog", "{count} to delete / {count_2} discarded"
                    ).format(count=len(eligible), count_2=len(items)),
                    "",
                    size_text(sum(item.size for item in eligible)),
                ],
            )
            group.setToolTip(0, folder)
            for item in items:
                child = QTreeWidgetItem(
                    group,
                    [
                        item.display_path or item.path,
                        "",
                        item.date,
                        translate("deletion_dialog", "Excluded: {problem}").format(
                            problem=item.problem
                        )
                        if item.problem
                        else size_text(item.size),
                    ],
                )
                for column in range(4):
                    child.setToolTip(column, child.text(column))
        self.tree.expandAll()
        self.tree.header().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.tree.setColumnWidth(0, 480)
        self.tree.setColumnWidth(1, 160)
        self.tree.setColumnWidth(2, 260)
        layout.addWidget(self.tree, 1)
        if recycle:
            note = QLabel(
                translate("deletion_dialog", "Space is freed when the Recycle Bin is emptied.")
            )
            role(note, "muted")
            layout.addWidget(note)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.delete_button = buttons.addButton(
            translate("deletion_dialog", "Move {count} files to Recycle Bin").format(count=count)
            if recycle
            else translate("deletion_dialog", "Permanently delete originals"),
            QDialogButtonBox.ButtonRole.AcceptRole,
        )
        role(self.delete_button, "danger")
        self.delete_button.setEnabled(count > 0)
        self.delete_button.setAutoDefault(False)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
