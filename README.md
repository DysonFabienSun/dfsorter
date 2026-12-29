<p align="center"><img src="docs/images/dfsorter-icon.png" alt="DFSorter icon" width="128"></p>

# DFSorter

English | [简体中文](README.zh-CN.md) · [Website](https://dysonfabiensun.github.io/dfsorter/?lang=en)

DFSorter is a portable Windows app for browsing gameplay recordings and triaging clips for montage editing. It tracks ShadowPlay, Medal, OBS, and other capture folders as new clips arrive, with searchable playback, mixed audio tracks, and sharing of whole clips or selected ranges. DFSorter catalogs original recordings by reference rather than duplicating them; Share and Export create output files only when requested.

![DFSorter Lite Browse with a clip playing](docs/images/en/browse-lite.png)

DFSorter has two interfaces in one app:

- **Lite** (the default for new installs): Home, Browse and Games. Watch clips, give them a title, sort them into Keep or Delete later, share them, and batch export a capture folder’s clips.
- **Full**: adds Review Queue, Editing and Export for montage work, with keyboard-led reviews, structured metadata such as agent or map, ratings, tags, projects and whole-file exports.

Switch between them with the **FULL | LITE** switch at the top right; DFSorter restarts in the chosen interface. Both use the same library, settings and game definitions.

Functionalities:

- Live tracking of common recording folders (NVIDIA ShadowPlay, Medal, OBS, etc.), including automatic discovery of NVIDIA App recordings and Medal clips.
- Interactive gallery of all tracked clips with hardware-accelerated video engine support.
- Robust, editor-friendly clip triage system with ground-up-customizable tags and remarks.
- Share whole clips or selected ranges as MP4 files with mixed audio tracks. Share removes detected black bars by default. The picture tag can keep the original or stretch narrower landscape pictures to 16:9, with stretch remembered per game.
- In Lite, batch export a capture folder's original files, filtered by game and date and time, without reviewing them first.
- Assemble projects and export complete original files with configurable filenames and folder organization.
- In Full, hand changes to game fields, values and aliases to a coding agent such as Codex or Claude Code with **Edit with agent (external)**.
- English and Simplified Chinese interfaces, in Dark and Light themes.
- Portable software where all databases stay local on the machine, in the folder.

## Install

Download the latest version from [Releases](https://github.com/DysonFabienSun/dfsorter/releases).

1. **Windows installer.** Run `DFSorter-vX.Y.Z-Windows-x64-Setup.exe`. The default folder is `%LOCALAPPDATA%\Programs\DFSorter`. Setup runs without administrator rights and lets another writable folder be selected. **Create a Start menu shortcut** is checked by default and adds **DFSuite → DFSorter**. Setup also adds DFSorter to Apps & Features.
2. **Portable ZIP.** Use **Extract All** on `DFSorter-vX.Y.Z-Windows-x64.zip` and choose a writable destination such as `C:\Users\<name>`. Open `DFSorter.exe` inside the resulting `DFSorter` folder and keep the folder together.

Windows SmartScreen may show a prompt when opening the unsigned installer or application. Both packages include everything needed to run DFSorter, including playback tools. The first launch opens in Lite and Dark, in the Windows display language, with a short welcome that adds the first capture folder and offers a guided tour.

In either release copy, choose **Create Start menu shortcut** from the cog menu to add or repair **DFSuite → DFSorter**. DFSorter asks before replacing a shortcut that opens another copy.

## Update

Installed and portable copies update the same way. DFSorter checks once on each launch and prompts only when a newer release is available. To check manually, choose **Settings → Check for updates…**. After confirmation, DFSorter closes, updates its files, and reopens. Update backups are kept in `backups\updates\` inside the application folder.

The catalog, settings, and editable game definitions remain in that folder under `data\` and `configs\games\`. Updates merge revised game defaults with local edits when the changes affect different settings. When both change the same setting, the local value is kept and the conflict is reported. Incoming copies and conflict details appear in `configs\default-updates\`. Older installs without previous default files preserve edited definitions and offer incoming copies there for review. Capture recordings stay in their original locations. To back up either copy or move a portable copy, close DFSorter and copy the whole application folder.

## Quick Start

1. On first launch, the welcome window offers each available NVIDIA App and Medal capture folder, or **Choose folder…** when there are no suggestions. Later folders are added on **Home** with **Add folder…**: select a recorder folder containing game-named subfolders, review the scan preview and add it. Clips appear in the library without being copied.
2. Open **Browse** to play recordings and find clips with search and filters; double-clicking a clip on Home also opens it there. In Lite, give a clip a title, press **U**, **K** or **D** to mark it Unsorted, Keep or Delete later, and use the **Share** bar to save it as an MP4. Marked clips are deleted only after **Delete marked…** is confirmed.
3. In Full, open **Review Queue** and start a review from the selected pending clips, the first N pending results, or all pending results. **Editing** then opens the queue: type metadata and a working title in the command bar, and mark clips Keep or Discard as the review progresses.
4. In Full, open **Export**, use **More → New project…**, filter **Available**, and use **Bulk actions → Add all matching** or **Add selected** below the list. Preview and remove exceptions in **Assigned**, then open **Export…** to configure and queue whole-file copies.

**Settings → Guided tour** replays the tour for the current interface at any time; Full has its own tour, shown once the first time Full opens.

![The Lite guided tour on Home](docs/images/en/guided-tour.png)

The sections below give a little more context for each part of the app. The top navigation switches between pages. At the upper right are the FULL | LITE switch, Undo and Redo, the notifications bell, output jobs, the theme toggle and the settings menu. **Settings** also sets the language (System, English or 简体中文), the theme (System, Light or Dark) and the interface.

## Using DFSorter

### Home

![Home with the library and capture folders](docs/images/en/home-lite.png)

Home manages capture folders and shows the clip library. **Add folder…** registers a recorder folder, **Rescan** checks for new recordings, and right-clicking a folder edits its settings or pauses scanning. Removing a folder never deletes its video files.

In Lite, **Batch export** on a folder card copies that folder's clips to another folder, filtered by game, verdict and capture date and time. Nothing has to be reviewed or tagged first. Files keep their original names, or are named after their custom titles, and can be arranged in a folder for each game. Originals stay where they are.

### Browse

![Full Browse with the Share panel](docs/images/en/browse-full.png)

Browse is for watching and finding clips without starting a review. Search and filter the library, play a clip, mark a range with I and O, and **Share** it as an MP4 of the whole clip or the range. In Lite, Browse is also where clips get a title and a verdict; in Full, **Edit clip…** opens the clip in Editing.

### Review Queue

![Review Queue with per-game progress](docs/images/en/review-queue.png)

Review Queue (Full) shows progress per game and starts a review from the selected, first N or all pending clips. A review keeps its list and order, so it can be resumed later.

### Editing

![Editing with the command bar and field chips](docs/images/en/editing.png)

Editing (Full) is where a review happens. Type fields and a working title in one line in the command bar, for example `1v4 3k jett vandal -- mainline`, add a rating or tags, and mark the clip Keep or Discard; Shift+Enter moves on to the next pending clip. The **Projects** menu adds the clip to projects for export.

### Projects

![Export with a project selected](docs/images/en/export.png)

Projects (Full) group clips for export on the **Export** page. Collect clips from **Available**, refine them in **Assigned**, and check the readiness counters before **Export…** copies the complete original files with configurable filenames and folders.

### Games

![Games with a game definition open](docs/images/en/games.png)

Games lists every game DFSorter recognizes, built in or learned from NVIDIA App, Medal and other capture folders. A game's code, such as VAL, is the prefix on its clips; learned games can be given a new code or merged. In Full, game definitions (the fields, values and aliases the command bar accepts) are edited here. In a source checkout, copy desired defaults from `configs/shipped/` to `configs/games/`; personal game YAML files there are ignored by Git.

#### Editing game fields with an agent

In Full, **Edit with agent (external)** at the top right of **Games** lets a coding agent such as Codex or Claude Code change game fields, values and aliases. The agent runs outside DFSorter and needs access to files on this computer; DFSorter only copies a prompt and sends nothing.

1. Describe the change, or leave the box empty for suggestions, then select **Copy prompt**.
2. Paste the prompt into the agent.
3. Keep DFSorter open. Saved changes load by themselves, and problems are listed in `configs\validation-report.txt` for the agent to fix.

The prompt asks the agent to back up each file before changing it, in `configs\agent-backups\`. To restore, copy a backup back into `configs\games\`.

### Notifications

The bell at the upper right collects scan problems, damaged files and other notices. Dismissed notices stay dismissed after a restart until the file or error changes.

## File & Data Storage

DFSorter keeps its catalog and settings in `data\` inside the extracted app folder. Editable game definitions live in `configs\games\`; disposable caches live in `cache\`. Capture recordings remain in their original folders. Share and Export create new files in the output folders selected for those actions.

For a backup or move, close DFSorter and copy the entire extracted folder. Back up the source recordings separately if needed; they are not included in the DFSorter folder.

## Feedback

Bug reports, feature suggestions, and recommendations are welcome through [GitHub Issues](https://github.com/DysonFabienSun/dfsorter/issues). A short description of what happened or what would be useful is enough to start a conversation. Thank you for helping improve DFSorter :O

## Friends

- [LINUX DO](https://linux.do): a Chinese-language tech community

## License

DFSorter is released under the [MIT License](LICENSE).
