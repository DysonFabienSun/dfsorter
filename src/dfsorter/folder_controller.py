import logging
import os
import stat
import time
from collections import Counter
from pathlib import Path

from PySide6.QtCore import QCoreApplication, Qt, QTimer
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QToolButton,
    QVBoxLayout,
)

from . import nvidia_profiles
from .batch_export import BatchExportDialog
from .catalogue import folder_overlaps
from .folder_assignment import assignment_summary, validate_assignment
from .folder_preview_dialog import FolderPathLabel, FolderPreviewDialog
from .recorder_sources import SOURCES, kinds, source
from .scanning import ScanCoordinator, ffprobe_unavailable_message, game_candidates
from .theme import font, game_palette, role
from .widgets import FOLDER_ROLE, CaptureFolderDelegate, button, set_icon, storage_gb

translate = QCoreApplication.translate


def folder_storage(paths, cancelled):
    sizes = {}
    for path in paths:
        total = 0
        failed = False

        def walk_error(error):
            nonlocal failed
            failed = True

        try:
            if not Path(path).is_dir():
                sizes[path] = None
                continue
            for directory, subdirectories, filenames in os.walk(
                path, followlinks=False, onerror=walk_error
            ):
                if cancelled():
                    return sizes
                subdirectories[:] = [
                    name for name in subdirectories
                    if not (Path(directory) / name).is_symlink()
                ]
                for filename in filenames:
                    if cancelled():
                        return sizes
                    try:
                        info = (Path(directory) / filename).stat(follow_symlinks=False)
                        if stat.S_ISREG(info.st_mode):
                            total += info.st_size
                    except OSError:
                        failed = True
                        continue
            sizes[path] = None if failed else total
        except OSError:
            sizes[path] = None
    return sizes


class FolderController:
    def __init__(self, window):
        self.window = window

    def add_folder(
        self, directory=None, *, assignment_mode="automatic", selected_game=None,
        dialog_parent=None, on_added=None,
    ):
        window = self.window
        parent = dialog_parent if dialog_parent is not None else window
        if window.current_panel == "Browse":
            return
        if window.worker is not None:
            window.error(translate("folder_controller", "Wait for the current operation to finish"))
            return
        directory = directory or QFileDialog.getExistingDirectory(
            parent, translate("folder_controller", "Capture folder")
        )
        if not directory:
            return
        directory = str(Path(directory).resolve())

        def done(result):
            found, profiles = result
            dialog = FolderPreviewDialog(
                directory, found, window.registry.games, parent,
                game_folder=bool(window.registry.resolve(Path(directory).name)
                                 or nvidia_profiles.profile_key(Path(directory).name) in profiles),
                assignment_mode=assignment_mode, selected_game=selected_game,
                registry=window.registry, profiles=profiles, lite=window.lite,
            )
            accepted = dialog.exec() == QDialog.DialogCode.Accepted
            forced_game = dialog.forced_game
            mode = dialog.assignment_mode
            assigned = dialog.assigned_items() if accepted else None
            rules, _, new_games = self.mapping_draft(dialog)
            edit_directory = dialog.edit_directory
            dialog.deleteLater()
            if edit_directory:
                return lambda: self.add_folder(
                    edit_directory, assignment_mode=mode, selected_game=forced_game,
                    dialog_parent=dialog_parent, on_added=on_added,
                )
            if accepted:
                validate_assignment(mode, forced_game, window.registry.games)
                candidates = (
                    game_candidates(window.registry, directory, assigned, kind="manual")
                    if mode == "automatic" else {}
                )
                taken_codes = {game.code for game in window.registry.games.values()}

                def ingest(cancelled, progress):
                    if cancelled():
                        raise InterruptedError(translate("folder_controller", "Import canceled"))
                    with window.catalogue.connection() as database:
                        database.execute("BEGIN IMMEDIATE")
                        for game in new_games:
                            window.catalogue.learn_game(**game, source="folder", database=database)
                        folder_id = window.catalogue.add_folder(
                            directory, forced_game, assignment_mode=mode, database=database,
                        )
                        window.catalogue.save_folder_mapping(folder_id, rules, [], [], database=database)
                        window.catalogue.ingest(
                            folder_id, assigned, cancelled, game_candidates=candidates,
                            taken_codes=taken_codes, database=database,
                        )
                    return assigned

                def applied(found):
                    window.remember_media(found)
                    self.reload_mapping_games(new_games or candidates)
                    window.refresh_references()
                    window.refresh_library()
                    if on_added is not None:
                        on_added(directory)

                return lambda: window.background(
                    ingest, applied, translate("folder_controller", "Updating catalog…")
                )

        def inspect_folder(cancelled, progress):
            coordinator = ScanCoordinator(window.catalogue, window.registry, cancelled, progress)
            profiles = nvidia_profiles.driver_profile_index()
            found = coordinator.folder({"path": directory}, profiles=profiles)
            if not coordinator.executable:
                for item in found:
                    if item.get("duration") is None:
                        item["error"] = translate("folder_controller", "ffprobe unavailable")
            logging.info("Folder preview metrics: %s", coordinator.metrics)
            return found, profiles

        window.background(
            inspect_folder,
            done,
            label=translate("folder_controller", "Inspecting capture folder…"),
        )

    def mapping_draft(self, dialog):
        table = dialog.mapping
        if table is None:
            return None
        taken = {game.code for game in self.window.registry.games.values()}
        games = [{**game, "taken": taken} for game in table.new_games]
        reassignments = (
            table.resolved_items(editing=True)[1]
            if dialog.folder and dialog.assignment_mode == "automatic" else []
        )
        return table.rules.copy(), reassignments, games

    def reload_mapping_games(self, new_games):
        if new_games:
            self.window.load_game_registry()
            self.window.config_editor.refresh_learned_rows()

    def edit_capture_folder(self):
        window = self.window
        if window.worker is not None or window.activities.busy() or window.current_panel == "Browse":
            return
        folder = next((entry for entry in window.catalogue.folders()
                       if entry["folder_id"] == window.selected_id(window.folders)), None)
        if folder is None:
            return
        clips = window.catalogue.rows(
            "SELECT clips.* FROM clips JOIN sources USING(clip_id) WHERE folder_id=?",
            (folder["folder_id"],),
        )

        def save(dialog):
            try:
                destination = dialog.edit_directory
                mapping = self.mapping_draft(dialog)
                if destination is not None:
                    new, rows, updates = window.catalogue.migration_plan(folder["folder_id"], destination)
                    found = sum(Path(path).is_file() for path, _ in updates)
                    if not window.confirm(
                        translate(
                            "folder_controller",
                            "Relink {count} catalog clips to:\n{new}\n\n{found} files found; {count_2} will be unavailable.\nKeep clip metadata, projects and review references. No files will be moved.",
                        ).format(count=len(rows), new=new, found=found, count_2=len(rows) - found)
                    ):
                        return False
                window.catalogue.update_folder(
                    folder["folder_id"], mode=dialog.assignment_mode, game=dialog.forced_game,
                    games=window.registry.games, destination=destination, mapping=mapping,
                )
            except Exception as error:
                window.error(error)
                return False
            window.media_info = window.catalogue.media_cache()
            if mapping is not None:
                self.reload_mapping_games(mapping[2])
            window.refresh_references()
            window.refresh_library()
            return True

        dialog = FolderPreviewDialog(
            folder["path"], clips, window.registry.games, window, folder=folder,
            assignment_mode=folder["assignment_mode"], selected_game=folder["forced_game"],
            registry=window.registry, lite=window.lite,
            rules=window.catalogue.folder_rules(folder["folder_id"]) if folder["kind"] == "manual" else None,
            save_handler=save,
            remove_handler=lambda: window.remove_folder(saved_folder_id=folder["folder_id"]),
        )
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()

    def toggle_folder(self):
        window = self.window
        if window.current_panel == "Browse":
            return
        if window.worker is not None:
            window.error(translate("folder_controller", "Wait for the current operation to finish"))
            return
        folder_id = window.selected_id(window.folders)
        for folder in window.catalogue.folders():
            if folder["folder_id"] == folder_id:
                window.catalogue.enable_folder(folder_id, not folder["enabled"])
        window.refresh_references()
        window.refresh_library()

    def confirm_folder_removal(self, folder, clips):
        window = self.window
        ids = {clip["clip_id"] for clip in clips}
        session = window.catalogue.state("session")
        in_session = len(ids.intersection(session["ids"])) if session else 0
        in_projects = len(
            ids.intersection(
                row["clip_id"]
                for row in window.catalogue.rows("SELECT DISTINCT clip_id FROM members")
            )
        )
        dialog = QMessageBox(window)
        dialog.setWindowTitle(
            translate("folder_controller", "Remove capture folder")
            if folder
            else translate("folder_controller", "Remove unlinked entries")
        )
        dialog.setText(
            folder["path"] if folder else translate("folder_controller", "Unlinked catalog clips")
        )
        dialog.setInformativeText(
            translate(
                "folder_controller",
                "{count} saved clips · {in_session} in the current review · {in_projects} in projects.\n\nRemove entries from the catalog, including their metadata and project and review references? A database backup will be saved first. Original files will stay untouched.",
            ).format(count=len(clips), in_session=in_session, in_projects=in_projects)
        )
        dialog.setDetailedText("\n".join(clip["source_path"] for clip in clips))
        remove = dialog.addButton(
            translate("folder_controller", "Remove from catalog"),
            QMessageBox.ButtonRole.DestructiveRole,
        )
        role(remove, "danger")
        cancel = dialog.addButton(QMessageBox.StandardButton.Cancel)
        dialog.setDefaultButton(cancel)
        dialog.exec()
        clicked = dialog.clickedButton()
        dialog.deleteLater()
        return clicked is remove

    def remove_folder(self, *, saved_folder_id=None):
        window = self.window
        if window.current_panel == "Browse":
            return
        if window.worker is not None:
            window.error(translate("folder_controller", "Wait for the current operation to finish"))
            return
        folder_id = saved_folder_id or window.selected_id(window.folders)
        folder = next(
            (row for row in window.catalogue.folders() if row["folder_id"] == folder_id), None
        )
        if folder_id == "__unlinked__":
            clips = window.catalogue.unlinked_clips()
        elif folder:
            ids = {
                row["clip_id"]
                for row in window.catalogue.rows(
                    "SELECT clip_id FROM sources WHERE folder_id=?", (folder_id,)
                )
            }
            clips = [clip for clip in window.catalogue.clips() if clip["clip_id"] in ids]
        else:
            return
        if not window.confirm_folder_removal(folder, clips):
            return
        try:
            backup = window.catalogue.backup()
            if folder:
                dismissed = window.catalogue.remove_folder(folder_id)
                window.notifications.clear_dismissals(dismissed)
            else:
                window.catalogue.remove_unlinked([clip["clip_id"] for clip in clips])
            window.media_info = window.catalogue.media_cache()
            for clip in clips:
                window.drafts.pop(clip["clip_id"], None)
                window.history.pop(clip["clip_id"], None)
            if window.current_id in {clip["clip_id"] for clip in clips}:
                window.current_id = None
                window.player.load(None)
            window.refresh_references()
            window.refresh_library()
            if backup:
                window.notifications.message(
                    translate(
                        "folder_controller", "Catalog entries removed. Backup: {backup}"
                    ).format(backup=backup)
                )
            return True
        except Exception as error:
            window.error(error)

    def show_folder_context_menu(self, position):
        window = self.window
        item = window.folders.itemAt(position)
        if item is None or item.data(Qt.ItemDataRole.UserRole) == "__unlinked__":
            return
        window.folders.setCurrentItem(item)
        window.update_folder_actions()
        window.folder_context_menu.popup(window.folders.viewport().mapToGlobal(position))

    def update_folder_actions(self):
        window = self.window
        folder_id = window.selected_id(window.folders)
        folder = next(
            (folder for folder in window.catalogue.folders() if folder["folder_id"] == folder_id),
            None,
        )
        for action in (
            window.folder_toggle_action,
            window.folder_edit_action,
        ):
            action.setEnabled(folder is not None and window.worker is None and not window.activities.busy())
        if window.folder_export_action is not None:
            item = window.folders.currentItem()
            data = item.data(FOLDER_ROLE) if item else None
            window.folder_export_action.setEnabled(bool(data and data.get("batch")))
        window.folder_toggle_action.setText(
            translate("folder_controller", "Pause scanning")
            if not folder or folder["enabled"]
            else translate("folder_controller", "Resume scanning")
        )
        window.folder_unlinked_remove_action.setVisible(folder_id == "__unlinked__")
        window.folder_unlinked_remove_action.setEnabled(
            folder_id == "__unlinked__" and window.worker is None
        )

    def open_batch_export(self, folder_id):
        window = self.window
        if window.close_requested or all(
            folder["folder_id"] != folder_id for folder in window.catalogue.folders()
        ):
            return
        dialog = BatchExportDialog(window, folder_id)
        dialog.exec()
        dialog.deleteLater()

    def update_folder_size_row(self, item, data):
        window = self.window
        path = data["path"]
        folder_bytes = window.folder_sizes.get(path)
        if folder_bytes is not None:
            size_text = storage_gb(folder_bytes)
        else:
            size_text = (
                translate("folder_controller", "Size unavailable")
                if path in window.folder_sizes
                else translate("folder_controller", "Calculating size…")
            )
        summary = translate("folder_controller", "{summary_base} · {size_text}").format(
            summary_base=data["summary_base"], size_text=size_text
        )
        if summary == data.get("summary"):
            return
        data["summary"] = summary
        text = translate(
            "folder_controller", "{path}\n{status} · {summary}{summary_new}\n{details}"
        ).format(
            path=path,
            status=data["status"],
            summary=summary,
            summary_new=data["summary_new"],
            details=data["details"],
        )
        item.setText(text)
        item.setToolTip(text)
        item.setData(FOLDER_ROLE, data)

    def request_folder_sizes(self, folders=None, *, force=False):
        from .ui import Worker

        window = self.window
        folders = folders if folders is not None else window.catalogue.folders()
        paths = tuple(folder["path"] for folder in folders)
        if window.folder_size_worker is not None:
            window.folder_size_pending |= force or paths != window.folder_size_paths
            return
        if not paths or window.close_requested:
            return
        if not force and paths == window.folder_size_paths and time.monotonic() - window.folder_size_updated_at < 30:
            return
        window.folder_size_paths = paths
        window.folder_size_worker = Worker(
            lambda cancelled, progress: folder_storage(paths, cancelled)
        )
        results = []
        window.folder_size_worker.succeeded.connect(results.append)

        def finished():
            window.folder_size_worker.deleteLater()
            window.folder_size_worker = None
            if window.close_requested:
                QTimer.singleShot(0, window.close)
                return
            if results:
                window.folder_sizes = results[0]
                window.folder_size_updated_at = time.monotonic()
                for row in range(window.folders.count()):
                    item = window.folders.item(row)
                    if item.data(Qt.ItemDataRole.UserRole) != "__unlinked__":
                        window.update_folder_size_row(item, item.data(FOLDER_ROLE))
            if window.folder_size_pending:
                window.folder_size_pending = False
                window.request_folder_sizes(force=True)

        window.folder_size_worker.finished.connect(finished)
        window.folder_size_worker.start()

    def rescan(self, force=False, *, quiet=False):
        window = self.window
        if window.close_requested:
            return
        window.scan_retry_timer.stop()
        folders = window.catalogue.folders()
        if not quiet:
            window.refresh_source_roots()
            self.refresh_source_detection(folders)
        enabled = [folder for folder in folders if folder["enabled"]]
        if enabled:
            self.scan_folders(enabled, force=force, quiet=quiet)

    def suggested_root(self, kind, folders):
        window = self.window
        recorder = source(kind)
        root = window.source_roots.get(kind)
        if recorder and root is not None:
            dismissed = window.catalogue.state(recorder.dismissed_state_key)
            if (
                (dismissed is None or root != Path(dismissed))
                and root.is_dir() and not folder_overlaps(root, folders)
            ):
                return root
        return None

    def suggested_roots(self, folders):
        return [
            (recorder, root)
            for recorder in SOURCES
            if (root := self.suggested_root(recorder.kind, folders)) is not None
        ]

    def refresh_source_detection(self, folders):
        window = self.window
        eligible = {recorder.kind: root for recorder, root in self.suggested_roots(folders)}
        registered = {folder["kind"] for folder in folders}
        for recorder in SOURCES:
            row = window.source_detections[recorder.kind]
            root = eligible.get(recorder.kind)
            row.setVisible(root is not None)
            if root is not None:
                title = translate(
                    "folder_controller",
                    recorder.moved_title if recorder.kind in registered else recorder.found_title,
                )
                row.title.setText(title)
                row.path.directory = str(root)
                row.path.setToolTip(str(root))
                row.path.update_text()
                row.setAccessibleName(
                    translate("folder_controller", "{title} {root}").format(title=title, root=root)
                )

    def dismiss_source_folder(self, kind):
        window = self.window
        recorder = source(kind)
        root = window.source_roots.get(kind)
        if recorder and root is not None:
            window.catalogue.set_state(recorder.dismissed_state_key, str(root))
            self.refresh_source_detection(window.catalogue.folders())

    def add_source_folder(self, kind):
        window = self.window
        root = window.source_roots.get(kind)
        if root is None or window.close_requested:
            return
        if window.worker is not None or window.activities.busy():
            window.error(translate("folder_controller", "Wait for the current operation to finish"))
            return
        try:
            folder_id = window.catalogue.add_folder(root, kind=kind)
        except (OSError, ValueError) as error:
            window.error(error)
            return
        folder = next(folder for folder in window.catalogue.folders() if folder["folder_id"] == folder_id)
        window.refresh_references()
        self.scan_folders([folder])
        return root

    def report_scan_problem(self, message):
        self.window.notifications.report(
            f"scan:{message}", translate("folder_controller", "Automatic scan"), message
        )

    def scan_folders(self, folders, *, force=False, quiet=False):
        window = self.window

        def scan(cancelled, progress):
            return ScanCoordinator(window.catalogue, window.registry, cancelled, progress, force).run(
                folders
            )

        def done(result):
            found, _, metrics = result
            notifications = window.notifications
            notifications.replace_file_problems(metrics["scanned_folder_ids"], metrics["file_problems"])
            errors = metrics["folder_errors"]
            for key in tuple(notifications.problems):
                if key.startswith("scan:") and key[5:] not in errors:
                    notifications.resolve(key)
            for error in errors:
                self.report_scan_problem(error)
            if metrics["ffprobe_unavailable"]:
                notifications.report("ffprobe", ffprobe_unavailable_message())
            else:
                notifications.resolve("ffprobe")
            started = time.perf_counter()
            window.deleted_clip_counts.update(metrics["deleted"])
            window.catalogue.hidden_deleted_ids()
            window.remember_media(found)
            if metrics["learned_games"]:
                window.load_game_registry()
                window.config_editor.refresh_learned_rows()
            window.refresh_references()
            window.request_folder_sizes(force=True)
            window.refresh_library()
            logging.info("Scan UI refresh: %.3fs", time.perf_counter() - started)

        window.background(
            scan, done, label=translate("folder_controller", "Discovering files…"), quiet=quiet
        )

    def request_auto_scan(self):
        window = self.window
        if window.close_requested:
            return
        if not window.scan_retry_timer.isActive():
            window.scan_retry_timer.start()

    def auto_scan(self):
        window = self.window
        if window.close_requested:
            return
        if (window.worker is not None or window.activities.busy()
                or QApplication.activeModalWidget() is not None):
            window.scan_retry_timer.start()
            return
        window.rescan(quiet=True)

    def reinspect(self):
        window = self.window
        window.rescan(force=True)

    def remember_media(self, found):
        window = self.window
        from .catalogue import normalized

        browse = getattr(window, "browse", None)
        source = browse.clip["source_path"] if browse is not None and browse.clip else None
        refresh_share = False
        for item in found:
            path = normalized(item["path"])
            window.media_info[path] = item
            refresh_share |= path == source
        if refresh_share:
            browse.update_share()

    def refresh_folders(self, clips=None):
        window = self.window
        if clips is None:
            clips = {clip["clip_id"]: clip for clip in window.catalogue.clips()}
            window.game_palette = game_palette(clips.values())
        folder_selection = window.selected_id(window.folders)
        window.folders.clear()
        folders = window.catalogue.folders()
        self.refresh_source_detection(folders)
        window.request_folder_sizes(folders)
        palette = window.game_palette
        linked_clip_count = 0
        kind_order = {kind: index for index, kind in enumerate(kinds())}
        # Catalogue supplies path order, which stable sorting keeps within each kind.
        for folder in sorted(folders, key=lambda folder: kind_order.get(folder["kind"], len(kind_order))):
            ids = [
                row["clip_id"]
                for row in window.catalogue.rows(
                    "SELECT clip_id FROM sources WHERE folder_id=?", (folder["folder_id"],)
                )
            ]
            counts = Counter(clips[clip_id]["game"] or None for clip_id in ids)
            new_counts = Counter(
                clips[clip_id]["game"] or None
                for clip_id in ids
                if clip_id not in window.opening_clip_ids
            )
            deleted_counts = Counter({
                game: count for (deleted_folder, game), count in window.deleted_clip_counts.items()
                if deleted_folder == folder["folder_id"]
            })
            new_bytes = 0
            for clip_id in ids:
                if clip_id in window.opening_clip_ids:
                    continue
                stamp = window.source_stat(clips[clip_id]["source_path"])
                if stamp is not None:
                    new_bytes += stamp.st_size
            new_size_text = (
                translate("folder_controller", " (+{size} new)").format(size=storage_gb(new_bytes))
                if new_bytes
                else ""
            )
            linked_clip_count += len(ids)
            game_bytes = Counter()
            for clip_id in ids:
                stamp = window.source_stat(clips[clip_id]["source_path"])
                if stamp is not None:
                    game_bytes[clips[clip_id]["game"] or None] += stamp.st_size
            game_details = [
                {
                    "text": translate("folder_controller", "{game}: {count}").format(
                        game=translate("folder_controller", "No game") if name is None else name,
                        count=counts[name],
                    ),
                    "name": name,
                    "label": translate("folder_controller", "No game") if name is None else name,
                    "count": counts[name],
                    "new": new_counts[name],
                    "deleted": deleted_counts[name],
                    "size": storage_gb(game_bytes[name]) if counts[name] else "",
                    "color": palette.get(name),
                }
                for name in sorted(
                    counts.keys() | deleted_counts.keys(),
                    key=lambda name: (name is None, -counts[name], name or ""),
                )
            ]
            games = "   ".join(
                detail["text"]
                + (
                    translate("folder_controller", " ({new} new)").format(new=detail["new"])
                    if detail["new"]
                    else ""
                )
                + (
                    translate("folder_controller", " ({deleted} deleted)").format(
                        deleted=detail["deleted"]
                    )
                    if detail["deleted"]
                    else ""
                )
                for detail in game_details
            )
            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, folder["folder_id"])
            # Lite cards carry Batch export, disabled while the folder has no clips.
            batch = {"batch": bool(ids)} if window.lite else {}
            summary = translate("folder_controller", "{value} · {count} clips").format(
                value=assignment_summary(folder), count=len(ids)
            )
            if folder["kind"] == "manual" and folder["assignment_mode"] == "automatic":
                unclassified = sum(clips[clip_id]["game"] is None for clip_id in ids)
                if unclassified:
                    summary += translate(
                        "folder_controller", " · {unclassified} without a game"
                    ).format(unclassified=unclassified)
            window.update_folder_size_row(
                item,
                {
                    "path": folder["path"],
                    "status": translate("folder_controller", "Enabled")
                    if folder["enabled"]
                    else translate("folder_controller", "Paused"),
                    "enabled": bool(folder["enabled"]),
                    "summary_base": summary,
                    "summary_new": new_size_text,
                    "details": games or "No detected games",
                    "game_details": game_details,
                    "source": folder["kind"] if folder["kind"] in kind_order else None,
                    **batch,
                },
            )
            window.folders.addItem(item)
            if folder["folder_id"] == folder_selection:
                window.folders.setCurrentItem(item)
        unlinked = window.catalogue.unlinked_clips()
        if unlinked:
            item = QListWidgetItem(
                translate(
                    "folder_controller",
                    "Unlinked catalog clips\n{count} clips from removed folders · Select More → Remove saved entries… to review",
                ).format(count=len(unlinked))
            )
            item.setData(Qt.ItemDataRole.UserRole, "__unlinked__")
            item.setData(
                FOLDER_ROLE,
                {
                    "path": translate("folder_controller", "Unlinked catalog clips"),
                    "summary": translate(
                        "folder_controller", "{count} clips from removed folders"
                    ).format(count=len(unlinked)),
                    "details": translate(
                        "folder_controller", "Select More → Remove saved entries… to review"
                    ),
                },
            )
            item.setToolTip(
                "\n".join(sorted({str(Path(clip["source_path"]).parent) for clip in unlinked}))
            )
            window.folders.addItem(item)
            if folder_selection == "__unlinked__":
                window.folders.setCurrentItem(item)
        if window.folders.count() == 1 and window.folders.currentRow() < 0:
            window.folders.setCurrentRow(0)
        folder_label = (
            translate("folder_controller", "{count} folder")
            if len(folders) == 1
            else translate("folder_controller", "{count} folders")
        )
        clip_label = (
            translate("folder_controller", "{count} clip")
            if linked_clip_count == 1
            else translate("folder_controller", "{count} clips")
        )
        window.folder_summary.setText(
            translate("folder_controller", "{folders} · {clips}").format(
                folders=folder_label.format(count=len(folders)),
                clips=clip_label.format(count=linked_clip_count),
            )
        )
        return clips

    def build_home(self):
        window = self.window
        home = window.pages["Home"][1]
        explanation = QLabel(
            translate(
                "folder_controller",
                "Add folders containing recordings. Rescans discover new clips; source media is never modified.",
            )
        )
        explanation.setWordWrap(True)
        role(explanation, "secondary")
        home.addWidget(explanation)
        window.folder_summary = window.page_strips["Home"].summary
        folder_controls = QHBoxLayout()
        window.add_folder_button = button(
            translate("folder_controller", "Add folder…"), lambda: window.add_folder()
        )
        role(window.add_folder_button, "prominentNeutral")
        window.add_folder_button.setProperty("captureFolderAction", True)
        set_icon(window.add_folder_button, "folder-plus", "accent_default")
        folder_controls.addWidget(window.add_folder_button)
        window.game_configs_button = button(
            translate("folder_controller", "Games…"), lambda: window.navigate_panel("Config")
        )
        window.game_configs_button.setProperty("captureFolderAction", True)
        folder_controls.addWidget(window.game_configs_button)
        window.rescan_button = button(translate("folder_controller", "Rescan"), window.rescan)
        window.rescan_button.setProperty("captureFolderAction", True)
        set_icon(window.rescan_button, "refresh-cw")
        window.rescan_button.setToolTip(
            translate(
                "folder_controller",
                "Find new files in all enabled folders. Reuse cached media information for unchanged files.",
            )
        )
        folder_controls.addWidget(window.rescan_button)
        window.folder_more = QToolButton()
        window.folder_more.setObjectName("captureFolderMenuButton")
        window.folder_more.setProperty("captureFolderAction", True)
        window.folder_more.setText(translate("folder_controller", "More…"))
        window.folder_more.setToolTip(translate("folder_controller", "More capture folder actions"))
        window.folder_more.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        window.folder_menu = QMenu(window.folder_more)
        window.folder_toggle_action = window.folder_menu.addAction(
            translate("folder_controller", "Pause scanning"), window.toggle_folder
        )
        window.folder_edit_action = window.folder_menu.addAction(
            translate("folder_controller", "Edit or remove folder…"), window.edit_capture_folder
        )
        window.folder_toggle_action.setToolTip(
            translate(
                "folder_controller",
                "Pause scanning and exclude this folder from new reviews. Existing clips and reviews remain.",
            )
        )
        window.folder_unlinked_remove_action = window.folder_menu.addAction(
            translate("folder_controller", "Remove saved entries…"), window.remove_folder
        )
        window.folder_menu.addSeparator()
        rebuild = window.folder_menu.addAction(
            translate("folder_controller", "Rebuild media information…"), window.reinspect
        )
        rebuild.setToolTip(
            translate(
                "folder_controller",
                "Rescan all enabled folders and reread every file’s media information, ignoring the cache.",
            )
        )
        window.folder_menu.setToolTipsVisible(True)
        window.folder_menu.aboutToShow.connect(window.update_folder_actions)
        window.folder_more.setMenu(window.folder_menu)
        window.folder_more.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        folder_controls.addWidget(window.folder_more)
        folder_controls.addStretch()
        home.addLayout(folder_controls)
        folder_surfaces = QVBoxLayout()
        folder_surfaces.setSpacing(12)
        self.build_source_detection(folder_surfaces)
        window.folders = QListWidget()
        delegate = CaptureFolderDelegate(window.folders, lite=window.lite)
        window.folders.setItemDelegate(delegate)
        window.folders.setMinimumHeight(120)
        window.folders.setWordWrap(True)
        window.folder_context_menu = QMenu(window.folders)
        window.folder_export_action = None
        if window.lite:
            window.folder_export_action = window.folder_context_menu.addAction(
                translate("folder_controller", "Batch export…"),
                lambda: self.open_batch_export(window.selected_id(window.folders)),
            )
            # Open after the click has finished, outside the list's event filter.
            delegate.batchExportRequested.connect(
                self.open_batch_export, Qt.ConnectionType.QueuedConnection
            )
        window.folder_context_menu.addAction(window.folder_edit_action)
        window.folder_context_menu.addAction(window.folder_toggle_action)
        window.folder_context_menu.setToolTipsVisible(True)
        window.folders.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        window.folders.customContextMenuRequested.connect(window.show_folder_context_menu)
        folder_surfaces.addWidget(window.folders, 1)
        home.addLayout(folder_surfaces, 1)
        note = QLabel(
            translate(
                "folder_controller",
                "Right-click a folder to edit its settings or pause or resume scanning.\n"
                "Paused folders remain in the library but are excluded from new reviews. "
                "Unlinked clips are saved entries from folders no longer tracked.",
            )
        )
        note.setWordWrap(True)
        role(note, "muted")
        home.addWidget(note)

    def build_source_detection(self, folder_surfaces):
        self.window.source_detections = {}
        for recorder in SOURCES:
            row = SourceDetectionRow(recorder, self)
            self.window.source_detections[recorder.kind] = row
            folder_surfaces.addWidget(row)


class SourceDetectionRow(QFrame):
    def __init__(self, recorder, controller):
        super().__init__()
        self.setObjectName("sourceDetection")
        self.setProperty("recorderSource", recorder.kind)
        self.setProperty("contentSurface", "secondary")
        layout = QHBoxLayout(self)
        # Match the list's 4 px padding and the folder delegate's 11 px text inset.
        layout.setContentsMargins(15, 6, 15, 6)
        layout.setSpacing(8)
        labels = QVBoxLayout()
        labels.setSpacing(2)
        self.title = QLabel()
        self.title.setFont(font("md", "semibold"))
        labels.addWidget(self.title)
        self.path = FolderPathLabel("")
        self.path.setFont(font("sm"))
        self.path.setTextFormat(Qt.TextFormat.PlainText)
        role(self.path, "secondary")
        labels.addWidget(self.path)
        layout.addLayout(labels, 1)
        self.add = button(
            translate("folder_controller", "Add"), lambda: controller.add_source_folder(recorder.kind)
        )
        layout.addWidget(self.add)
        self.dismiss = button("×", lambda: controller.dismiss_source_folder(recorder.kind))
        dismiss_label = translate("folder_controller", recorder.dismiss_label)
        self.dismiss.setAccessibleName(dismiss_label)
        self.dismiss.setToolTip(dismiss_label)
        layout.addWidget(self.dismiss)
        self.hide()
