import logging
import os
import stat
import time
from collections import Counter
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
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
from .catalogue import folder_overlaps
from .folder_assignment import assignment_summary, validate_assignment
from .folder_preview_dialog import FolderPathLabel, FolderPreviewDialog
from .scanning import ScanCoordinator, game_candidates
from .theme import SIZES, font, role
from .widgets import FOLDER_ROLE, CaptureFolderDelegate, button, heading, set_icon, storage_gb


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

    def add_folder(self, directory=None, *, assignment_mode="automatic", selected_game=None):
        window = self.window
        if window.current_panel == "Browse":
            return
        if window.worker is not None:
            window.error("Wait for the current operation to finish")
            return
        directory = directory or QFileDialog.getExistingDirectory(window, "Capture folder")
        if not directory:
            return
        directory = str(Path(directory).resolve())

        def done(result):
            found, profiles = result
            dialog = FolderPreviewDialog(
                directory, found, window.registry.games, window,
                game_folder=bool(window.registry.resolve(Path(directory).name)
                                 or nvidia_profiles.profile_key(Path(directory).name) in profiles),
                assignment_mode=assignment_mode, selected_game=selected_game,
                registry=window.registry, profiles=profiles,
            )
            accepted = dialog.exec() == QDialog.DialogCode.Accepted
            forced_game = dialog.forced_game
            mode = dialog.assignment_mode
            assigned = dialog.assigned_items() if accepted else None
            rules, _, new_games = self.mapping_draft(dialog)
            edit_directory = dialog.edit_directory
            dialog.deleteLater()
            if edit_directory:
                return lambda: window.add_folder(edit_directory, assignment_mode=mode, selected_game=forced_game)
            if accepted:
                validate_assignment(mode, forced_game, window.registry.games)
                candidates = (
                    game_candidates(window.registry, directory, assigned, kind="manual")
                    if mode == "automatic" else {}
                )
                taken_codes = {game.code for game in window.registry.games.values()}

                def ingest(cancelled, progress):
                    if cancelled():
                        raise InterruptedError("Import cancelled")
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

                return lambda: window.background(ingest, applied, "Updating catalogue…")

        def inspect_folder(cancelled, progress):
            coordinator = ScanCoordinator(window.catalogue, window.registry, cancelled, progress)
            profiles = nvidia_profiles.driver_profile_index()
            found = coordinator.folder({"path": directory}, profiles=profiles)
            if not coordinator.executable:
                for item in found:
                    if item.get("duration") is None:
                        item["error"] = "ffprobe unavailable"
            logging.info("Folder preview metrics: %s", coordinator.metrics)
            return found, profiles

        window.background(
            inspect_folder,
            done,
            label="Inspecting capture folder…",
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
                        f"Relink {len(rows)} catalogue clips to:\n{new}\n\n"
                        f"{found} files found; {len(rows) - found} will be unavailable.\n"
                        "Keep clip metadata, projects and session references. No files will be moved."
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
            registry=window.registry,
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
            window.error("Wait for the current operation to finish")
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
        dialog.setWindowTitle("Remove capture folder" if folder else "Remove unlinked entries")
        dialog.setText(folder["path"] if folder else "Unlinked catalogue clips")
        dialog.setInformativeText(
            f"{len(clips)} saved clips · {in_session} in the current session · {in_projects} in projects.\n\n"
            "Remove entries from the catalogue, including their metadata and project/session references? "
            "A database backup will be saved first. Original files will stay untouched."
        )
        dialog.setDetailedText("\n".join(clip["source_path"] for clip in clips))
        remove = dialog.addButton("Remove from catalogue", QMessageBox.ButtonRole.DestructiveRole)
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
            window.error("Wait for the current operation to finish")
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
                window.catalogue.remove_folder(folder_id)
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
                window.statusBar().showMessage(f"Catalogue entries removed. Backup: {backup}", 20000)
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
        window.folder_toggle_action.setText(
            "Pause scanning" if not folder or folder["enabled"] else "Resume scanning"
        )
        window.folder_unlinked_remove_action.setVisible(folder_id == "__unlinked__")
        window.folder_unlinked_remove_action.setEnabled(
            folder_id == "__unlinked__" and window.worker is None
        )

    def update_folder_size_row(self, item, data):
        window = self.window
        path = data["path"]
        folder_bytes = window.folder_sizes.get(path)
        if folder_bytes is not None:
            size_text = storage_gb(folder_bytes)
        else:
            size_text = "Size unavailable" if path in window.folder_sizes else "Calculating size…"
        summary = f"{data['summary_base']} · {size_text}"
        if summary == data.get("summary"):
            return
        data["summary"] = summary
        text = f"{path}\n{data['status']} · {summary}{data['summary_new']}\n{data['details']}"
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
            window.refresh_nvidia_root()
            self.refresh_nvidia_detection(folders)
        enabled = [folder for folder in folders if folder["enabled"]]
        if enabled:
            self.scan_folders(enabled, force=force, quiet=quiet)

    def refresh_nvidia_detection(self, folders):
        window = self.window
        root = window.nvidia_root
        dismissed = window.catalogue.state("nvidia_dismissed_root")
        show = (
            root is not None and (dismissed is None or root != Path(dismissed))
            and root.is_dir() and not folder_overlaps(root, folders)
        )
        window.nvidia_detection_row.setVisible(show)
        if show:
            moved = any(folder["kind"] == "nvidia" for folder in folders)
            title = "NVIDIA now saves to" if moved else "NVIDIA recordings found"
            window.nvidia_detection_title.setText(title)
            window.nvidia_detection_path.directory = str(root)
            window.nvidia_detection_path.setToolTip(str(root))
            window.nvidia_detection_path.update_text()
            window.nvidia_detection_row.setAccessibleName(f"{title} {root}")

    def dismiss_nvidia_folder(self):
        window = self.window
        if window.nvidia_root is not None:
            window.catalogue.set_state("nvidia_dismissed_root", str(window.nvidia_root))
            self.refresh_nvidia_detection(window.catalogue.folders())

    def add_nvidia_folder(self):
        window = self.window
        if window.nvidia_root is None or window.close_requested:
            return
        if window.worker is not None or window.activities.busy():
            window.error("Wait for the current operation to finish")
            return
        try:
            folder_id = window.catalogue.add_folder(window.nvidia_root, kind="nvidia")
        except (OSError, ValueError) as error:
            window.error(error)
            return
        folder = next(folder for folder in window.catalogue.folders() if folder["folder_id"] == folder_id)
        window.refresh_references()
        self.scan_folders([folder])

    def scan_folders(self, folders, *, force=False, quiet=False):
        window = self.window
        def scan(cancelled, progress):
            return ScanCoordinator(window.catalogue, window.registry, cancelled, progress, force).run(
                folders
            )

        def done(result):
            found, errors, metrics = result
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
            metrics["ui_refresh"] = time.perf_counter() - started
            logging.info("Scan including UI refresh: %s", metrics)
            if not quiet or errors:
                window.statusBar().showMessage(
                    ("Automatic scan: " + " · ".join(errors))
                    if quiet
                    else f"Scan: {metrics['hits']} cached, {metrics['probes']} inspected, "
                    f"{metrics['warnings']} warnings. " + " · ".join(errors),
                    12000,
                )

        window.background(scan, done, label="Discovering files…", quiet=quiet)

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

        for item in found:
            window.media_info[normalized(item["path"])] = item

    def refresh_folders(self):
        window = self.window
        folder_selection = window.selected_id(window.folders)
        window.folders.clear()
        clips = {clip["clip_id"]: clip for clip in window.catalogue.clips()}
        folders = window.catalogue.folders()
        self.refresh_nvidia_detection(folders)
        window.request_folder_sizes(folders)
        linked_clip_count = 0
        for folder in sorted(folders, key=lambda folder: folder["kind"] != "nvidia"):
            ids = [
                row["clip_id"]
                for row in window.catalogue.rows(
                    "SELECT clip_id FROM sources WHERE folder_id=?", (folder["folder_id"],)
                )
            ]
            counts = Counter(clips[clip_id]["game"] or "Unknown" for clip_id in ids)
            new_counts = Counter(
                clips[clip_id]["game"] or "Unknown"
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
            new_size_text = f" (+{storage_gb(new_bytes)} new)" if new_bytes else ""
            linked_clip_count += len(ids)
            game_details = [
                {
                    "text": f"{name}: {count}",
                    "new": new_counts[name],
                    "deleted": deleted_counts[name],
                }
                for name, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))
            ]
            games = "   ".join(
                detail["text"]
                + (f" ({detail['new']} new)" if detail["new"] else "")
                + (f" ({detail['deleted']} deleted)" if detail["deleted"] else "")
                for detail in game_details
            )
            for name, count in sorted(deleted_counts.items()):
                if name not in counts:
                    game_details.append({"text": f"{name}: 0", "new": 0, "deleted": count})
                    games += ("   " if games else "") + f"{name}: 0 ({count} deleted)"
            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, folder["folder_id"])
            summary = f"{assignment_summary(folder)} · {len(ids)} clips"
            if folder["kind"] == "manual" and folder["assignment_mode"] == "automatic":
                unclassified = sum(clips[clip_id]["game"] is None for clip_id in ids)
                if unclassified:
                    summary += f" · {unclassified} without a game"
            window.update_folder_size_row(
                item,
                {
                    "path": folder["path"],
                    "status": "Enabled" if folder["enabled"] else "Paused",
                    "enabled": bool(folder["enabled"]),
                    "summary_base": summary,
                    "summary_new": new_size_text,
                    "details": games or "No detected games",
                    "game_details": game_details,
                    **({"nvidia": True} if folder["kind"] == "nvidia" else {}),
                },
            )
            window.folders.addItem(item)
            if folder["folder_id"] == folder_selection:
                window.folders.setCurrentItem(item)
        unlinked = window.catalogue.unlinked_clips()
        if unlinked:
            item = QListWidgetItem(
                f"Unlinked catalogue clips\n{len(unlinked)} clips from removed folders · "
                "Select More → Remove saved entries… to review"
            )
            item.setData(Qt.ItemDataRole.UserRole, "__unlinked__")
            item.setData(
                FOLDER_ROLE,
                {
                    "path": "Unlinked catalogue clips",
                    "summary": f"{len(unlinked)} clips from removed folders",
                    "details": "Select More → Remove saved entries… to review",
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
        folder_word = "folder" if len(folders) == 1 else "folders"
        clip_word = "clip" if linked_clip_count == 1 else "clips"
        window.folder_summary.setText(
            f"{len(folders)} {folder_word} · {linked_clip_count} {clip_word}"
        )
        return clips

    def build_home(self):
        window = self.window
        home = window.pages["Home"][1]
        home.setContentsMargins(SIZES["panel_padding"], 4, SIZES["panel_padding"], SIZES["panel_padding"])
        home_title_row, _home_title = heading("Capture folders", "folder-open")
        home.addLayout(home_title_row)
        explanation = QLabel(
            "Add folders containing recordings. Rescans discover new clips; source media is never modified."
        )
        explanation.setWordWrap(True)
        role(explanation, "secondary")
        home.addWidget(explanation)
        window.folder_summary = QLabel()
        role(window.folder_summary, "secondary")
        home.addWidget(window.folder_summary)
        folder_controls = QHBoxLayout()
        window.add_folder_button = button("Add folder…", lambda: window.add_folder())
        role(window.add_folder_button, "prominentNeutral")
        window.add_folder_button.setProperty("captureFolderAction", True)
        set_icon(window.add_folder_button, "folder-plus", "accent_default")
        folder_controls.addWidget(window.add_folder_button)
        window.game_configs_button = button("Games…", lambda: window.navigate_panel("Config"))
        window.game_configs_button.setProperty("captureFolderAction", True)
        folder_controls.addWidget(window.game_configs_button)
        window.rescan_button = button("Rescan", window.rescan)
        window.rescan_button.setProperty("captureFolderAction", True)
        set_icon(window.rescan_button, "refresh-cw")
        window.rescan_button.setToolTip(
            "Find new files in all enabled folders. Reuse cached media information for unchanged files."
        )
        folder_controls.addWidget(window.rescan_button)
        window.folder_more = QToolButton()
        window.folder_more.setObjectName("captureFolderMenuButton")
        window.folder_more.setProperty("captureFolderAction", True)
        window.folder_more.setText("More…")
        window.folder_more.setToolTip("More capture folder actions")
        window.folder_more.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        window.folder_more.setFixedHeight(SIZES["large"])
        window.folder_menu = QMenu(window.folder_more)
        window.folder_toggle_action = window.folder_menu.addAction("Pause scanning", window.toggle_folder)
        window.folder_edit_action = window.folder_menu.addAction("Edit capture folder…", window.edit_capture_folder)
        window.folder_toggle_action.setToolTip(
            "Pause scanning and exclude this folder from new sessions. Existing clips and sessions remain."
        )
        window.folder_unlinked_remove_action = window.folder_menu.addAction(
            "Remove saved entries…", window.remove_folder
        )
        window.folder_menu.addSeparator()
        rebuild = window.folder_menu.addAction("Rebuild media information…", window.reinspect)
        rebuild.setToolTip(
            "Rescan all enabled folders and reread every file’s media information, ignoring the cache."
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
        self.build_nvidia_detection(folder_surfaces)
        window.folders = QListWidget()
        window.folders.setProperty("contentSurface", "secondary")
        window.folders.setItemDelegate(CaptureFolderDelegate(window.folders))
        window.folders.setMinimumHeight(120)
        window.folders.setWordWrap(True)
        window.folder_context_menu = QMenu(window.folders)
        window.folder_context_menu.addAction(window.folder_edit_action)
        window.folder_context_menu.addAction(window.folder_toggle_action)
        window.folder_context_menu.setToolTipsVisible(True)
        window.folders.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        window.folders.customContextMenuRequested.connect(window.show_folder_context_menu)
        folder_surfaces.addWidget(window.folders, 1)
        home.addLayout(folder_surfaces, 1)
        note = QLabel(
            "Right-click a folder to edit its settings or pause or resume scanning.\n"
            "Paused folders remain in the library but are excluded from new sessions. "
            "Unlinked clips are saved entries from folders no longer tracked."
        )
        note.setWordWrap(True)
        role(note, "muted")
        home.addWidget(note)

    def build_nvidia_detection(self, folder_surfaces):
        window = self.window
        row = QFrame()
        window.nvidia_detection_row = row
        row.setObjectName("nvidiaDetection")
        row.setProperty("contentSurface", "secondary")
        layout = QHBoxLayout(row)
        # Match the list's 4 px padding and the folder delegate's 11 px text inset.
        layout.setContentsMargins(15, 6, 15, 6)
        layout.setSpacing(8)
        labels = QVBoxLayout()
        labels.setSpacing(2)
        title = QLabel()
        title.setFont(font("md", "semibold"))
        window.nvidia_detection_title = title
        labels.addWidget(title)
        path = FolderPathLabel("")
        path.setFont(font("sm"))
        path.setTextFormat(Qt.TextFormat.PlainText)
        role(path, "secondary")
        window.nvidia_detection_path = path
        labels.addWidget(path)
        layout.addLayout(labels, 1)
        window.nvidia_detection_add = button("Add", self.add_nvidia_folder)
        layout.addWidget(window.nvidia_detection_add)
        window.nvidia_detection_dismiss = button("×", self.dismiss_nvidia_folder)
        window.nvidia_detection_dismiss.setAccessibleName("Dismiss NVIDIA recording folder")
        window.nvidia_detection_dismiss.setToolTip("Dismiss NVIDIA recording folder")
        layout.addWidget(window.nvidia_detection_dismiss)
        row.hide()
        folder_surfaces.addWidget(row)
