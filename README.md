# DFSorter

English | [简体中文](README.zh-CN.md)

DFSorter is a portable Windows app for browsing gameplay recordings and triaging clips for montage editing. It tracks ShadowPlay, Medal, OBS, and other capture folders as new clips arrive, with searchable playback, mixed audio tracks, and sharing of whole clips or selected ranges. For montage work, Review Queue organizes clips for Keep/Discard decisions, descriptions, tags, and project organization. DFSorter catalogs original recordings by reference rather than duplicating them; Share and Export create output files only when requested.

Functionalities:

- Live tracking of common recording folders (NVIDIA Shadowplay, Medal, OBS, etc.).
- Interactive gallery of all tracked clips with hardware-accelerated video engine support.
- Robust, editor-friendly clip triage system with ground-up-customizable tags and remarks.
- Share whole clips or selected ranges as MP4 files with mixed audio tracks.
- Assemble projects and export complete original files with configurable filenames and folder organization.
- Portable software where all databases stay local on the machine, in the folder.

## Install

1. Download `DFSorter-Windows-x64.zip` from [Releases](https://github.com/DysonFabienSun/dfsorter/releases).
2. In **Extract All**, choose a writable destination such as `C:\Users\<name>`. The ZIP creates a `DFSorter` folder there. Keep that folder together; do not move `DFSorter.exe` out of it.
3. Double-click `DFSorter.exe`, then add capture folders in the app.

No Git, Python, `uv`, FFmpeg, or 7-Zip installation is required. An unsigned release may show a Windows SmartScreen prompt on first launch.

## Update

The portable app checks for updates once on each launch and prompts only when a newer release is available. To check manually, choose **Settings → Check for updates…**. After confirmation, DFSorter closes, updates its files, and reopens. Update backups are kept in `backups\updates\` inside the extracted folder.

The catalog, settings, and editable game definitions remain in that folder under `data\` and `configs\games\`. Updates merge revised game defaults with local edits when the changes affect different settings. When both change the same setting, the local value is kept and the conflict is reported; incoming copies and conflict details appear in `configs\default-updates\`. Older installs without previous default files preserve edited definitions and offer incoming copies there for review. Capture recordings stay in their original locations. To move or back up DFSorter, close it first and copy the whole extracted folder.

## Quick Start

1. Open DFSorter and, on **Home**, choose **Add folder…**. Select a recorder folder containing game-named subfolders. Review the scan preview and add the folder; clips will appear in the library without being copied.
2. Open **Browse** to play recordings and find clips with search and filters. Select a clip to watch it, or double-click a clip on Home or Review Queue to open it in Browse. Use **Edit clip…** to work on that clip directly.
3. Open **Review Queue** to create a review queue from selected clips, the first N results, or all current results. **Editing** then opens the queue: add a working title or other metadata, and mark clips Keep or Discard as the review progresses.
4. Open **Export**, use **More → New project…**, filter **Available**, and use **Bulk actions → Add all matching** or **Add selected** below the list. Preview and remove exceptions in **Assigned**, then open **Export…** to configure and queue whole-file copies. Use **Share** for an individual clip or marked range.

The sections below give a little more context for each part of the app. The top navigation switches between pages; the theme toggle and settings menu are at the upper right.

## Using DFSorter

### Home

Home manages capture folders and shows the clip library. Use **Rescan** to check for new recordings. Right-click a capture folder to pause or resume scanning, relink a moved folder, or remove it from the catalog. **More…** also offers pause or resume scanning and **Rebuild media information…**. Pausing scanning keeps existing clip information but excludes that folder from new reviews. Removing a folder from the catalog does not delete its video files.

### Browse

Browse is for watching and finding clips without starting a review. Search and filter the library, select a clip to play it, and use the player controls to mark a range. **Share** creates a separate MP4 of the whole clip or a chosen range. **Edit clip…** opens the selected clip in Editing without changing an existing review.

### Review Queue

Review Queue shows an overview of the library and sets up a review queue. Search, filter, and sort the library first, then start a review from selected pending clips, the first N pending results, or all pending results. A review keeps that list and its order while review progress is saved, so it can be resumed later.

### Editing

Editing is where clips in a review are reviewed. Play the selected clip, enter metadata in the command bar, and decide whether to Keep or Discard it. The field checklist previews the command before it is saved. Ratings, tags, descriptions, and In/Out points can add context; the Projects checkbox menu changes current-clip memberships. Right-click a project in the same menu to collect newly kept clips automatically; cycling arrows mark the destination, and Projects has a cyan outline while collection is enabled. Right-click the active project again to turn collection off; auto-add starts off each launch. **Edit clip…** from Browse provides the same workspace for a single clip.

### Projects

Projects group clips for export. **Export** owns project creation, rename, deletion, assembly and output. Choose or create a project, collect through Editing auto-add or **Available** bulk actions, then refine the collection in **Assigned**. Each view keeps its own search, game/verdict filters and sorting; inclusive capture-date bounds are shared between both views for the same project. **Dates** reveals those bounds. **Clear filters**, beside Assigned's search, clears search, game, verdict, date and readiness filters to show the complete project while preserving sort order.

Selected-clip actions appear below the list; all-matching operations live in **Bulk actions** and include offscreen results. Removing more than 20 matching members asks for confirmation. Remove exceptions in Assigned, or use **Skip selected** in Available to hide nonmember candidates for that project until restart. Add, remove and skip batches share Undo/Redo. Add/remove and Undo/Redo clear selection; Skip selects the surviving preview. Right-click opens the pointed clip's menu without changing selection or preview. **Edit clip…** opens single-clip Editing, with Save or Revert returning to the originating view. In/Out ranges can be saved for preview and Share; range changes stay outside Export Undo/Redo.

Readiness counters describe the whole project: **Ready** can export, **Pending** needs a verdict, **Blocked** needs repair, and **Skipped** means Discard members. Click a counter to inspect that category in Assigned. Resolve or remove Pending and Blocked members before export; temporary candidate skips do not affect readiness.

**Export…** opens Destination, Filename format with a live preview, and independent **By rating / Flat** folder organization. Filename Rating and By rating folders default on for new choices; filename ratings and folder grouping can be changed independently. The footer shows Ready count and original-file size. Settings are remembered per project only after successful submission. Saved membership determines export scope regardless of selection, filters or temporary skips. Assembly preserves verdicts and never starts a review. Project Export copies whole original video files; In/Out points affect preview and Share only.

### Configs

The **Config** page manages game definitions used to recognize games, interpret metadata commands, and build working titles. Choose a game to inspect or edit its fields, aliases, and title order. Changes remain drafts until **Save**. New games can also be added here. In a source checkout, copy desired defaults from `configs/shipped/` to `configs/games/` before running the application; personal game YAML files in `configs/games/` are ignored by Git.

## File & Data Storage

DFSorter keeps its catalog and settings in `data\` inside the extracted app folder. Editable game definitions live in `configs\games\`; disposable caches live in `cache\`. Capture recordings remain in their original folders. Share and Export create new files in the output folders selected for those actions.

For a backup or move, close DFSorter and copy the entire extracted folder. Back up the source recordings separately if needed; they are not included in the DFSorter folder.

## Feedback

Bug reports, feature suggestions, and recommendations are welcome through [GitHub Issues](https://github.com/DysonFabienSun/dfsorter/issues). A short description of what happened or what would be useful is enough to start a conversation. Thank you for helping improve DFSorter :O

## License

DFSorter is released under the [MIT License](LICENSE).
