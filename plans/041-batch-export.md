# P41 — Batch export from a capture folder in Lite
<!-- File plans/041-batch-export.md; ID P41 (P41 = plans/041). IDs: DFDesign standards/ids.md. -->

Status: done
Base: 6c95dbe
Created: 2026-12-26 · Approved: 2026-12-26 (owner `picks`, defaults)

> **Executor:** Claude Sonnet (owner, 2026-12-26). Read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order on a `plan/041-batch-export` branch, one commit per step where practical, and tick each step after its check passes. Record results and deviations under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done. No AI attribution in commit messages.

## Goal
In LITE, each capture folder on Home has a bright **Batch export** button (zh-CN **批量导出**, owner). It copies that folder's clips to another folder, filtered by game and by date and time. Optionally, clips with a custom title are named after it. Nothing has to be reviewed, tagged or put in a project first.

## Context
- Folder cards are painted by `CaptureFolderDelegate` (`src/dfsorter/widgets.py`, has a `lite` flag), not built from widgets. The delegate already handles a clickable area (`toggle_rect`, `eventFilter`, `editorEvent`), which the button follows. `folder_controller.refresh_folders` fills the cards. The context menu is `window.folder_context_menu`.
- Full's export is `project_export_dialog.ProjectExportDialog`: destination, filename format per game, By rating / Flat. It submits through `output.prepare_export_manifest`, `catalogue.enqueue_project_export` and `window.add_export_job`. `output.run_export_manifest` copies with progress, cancel, resume, checksums and numbered name collisions, and works from the frozen manifest alone. That part is reused unchanged.
- `output.validate` rejects clips without a verdict and kept clips with no title or fields, and `prepare_export_manifest` skips everything but Keep. Lite clips are mostly Unsorted and untitled, so Lite needs its own manifest builder.
- `catalogue.enqueue_project_export` needs a project. `catalogue.save_export_job` stores a job without one.
- `ui.Window.__init__` calls `restore_export_jobs()` only when not Lite, so an interrupted export would not come back in Lite.
- A Lite title is the clip's `mainline`. Capture time is `window.capture_datetime(clip)` and can be missing. `date_input.parse_capture_date` accepts `YYYY-M-D` and `M-D`, without a time.
- `output.check_destination` refuses a destination inside any capture folder. Keep that.
- Specs: `specs/dfsorter-specs-clean.md` §9.6, §10 and §16. Lite currently has no export.

Design board: `.scratch/2026-12-26-041-batch-export/01-batch-export/board.html`.

## Decisions
- Q1 Button on the card: filled cyan button at the right of the card's top row, with the status text to its left (owner: Q1a, default).
- Q2 Clips included at first: Unsorted and Keep (owner: Q2a, default). Three checkboxes (Unsorted, Keep, Delete later) let the user change it each time.
- Q3 Folder layout at first: one subfolder per game (owner: Q3a, default). The other choice stays available.
- Q4 Scope: LITE only. Full keeps project export. The button is on every capture folder card, paused ones included, and is disabled for a folder with no clips. The "Unlinked catalog clips" card has none. The same action is in the folder's context menu, for keyboard use.
- Q5 Dialog `BatchExportDialog` in a new `src/dfsorter/batch_export.py`, window-modal, title "Batch export · <folder name>". Sections in order, using Full's section and control styles:
  1. **Clips**: a game menu with checkboxes, counts and All games (all checked at first; clips without a game are listed as "No game"); the three verdict checkboxes; When: All / Today / Last 7 days / Last 30 days / Custom. Custom shows From and Through.
  2. **Destination**: path and Choose…
  3. **Filenames**: **Use custom titles** (off at first), then **Game code [CODE]** (enabled only with custom titles). A live preview of one titled clip.
  4. **Folder organization**: By game / Flat (Q3).
  5. Footer: count and total size, the line "Copies complete original files. Originals stay where they are.", Cancel, primary **Export**.
- Q6 Date and time: From and Through each accept a date with an optional time: `2026-12-20`, `12-20`, `2026-12-20 18:30`. From without a time starts at 00:00; Through without a time includes the whole day; Through with a time includes that minute. Local time. Presets count back from today's local date. Clips without a capture time appear only under All, and the summary says how many were left out. An invalid date or From after Through disables Export with an inline message.
- Q7 Names: with **Use custom titles** off, every file keeps its original name. On, clips with a title are named `<title>` or `<CODE>_<title>`, in the case the user typed. Clips without a title keep the original name, with no code added. Invalid characters are replaced by `safe_stem`; existing files are never overwritten and get a number.
- Q8 By game uses the canonical game name made safe with `safe_stem`; clips without a game go to `No game` (zh-CN `未分类`).
- Q9 Missing sources are left out, and the summary shows how many. With nothing left to export, Export is disabled. If the destination drive has less free space than the total size, show a warning and disable Export.
- Q10 Selection is frozen at submit: new `output.prepare_batch_manifest(...)` returns the same manifest shape as `prepare_export_manifest`, saved with `catalogue.save_export_job(job_id, manifest, "Queued")` and run by `window.add_export_job`. `project_name` holds the folder name, so existing job labels work. Clip verdicts, titles and catalog entries never change.
- Q11 Remembered in setting `batch_export` after a successful submit: destination (its first value is `export_folder`), custom titles, game code, folder layout. Filters always open at their first values.
- Q12 Call `restore_export_jobs()` in Lite too, so interrupted exports return paused in Output Jobs. Unfinished Full project exports then show in Lite as well, which is correct because the files are the same.
- Q13 zh-CN (planner; button from the owner): Batch export 批量导出 · Batch export · {folder} 批量导出 · {folder} · Clips 片段 · All games 全部游戏 · No game 未分类 · When 时间 · All 全部 · Today 今天 · Last 7 days 最近 7 天 · Last 30 days 最近 30 天 · Custom 自定义 · From 起始 · Through 截止 · Use custom titles 使用自定义标题命名 · By game 按游戏 · Flat uses the existing translation · Copies complete original files. Originals stay where they are. 复制完整的原始文件，原文件保留在原位置。 · {count} clips without a capture time left out {count} 个没有录制时间的片段未包含 · {count} unavailable clips left out {count} 个不可用的片段未包含 · Not enough free space at the destination. 目标位置的可用空间不足。
- Q14 Docs: README feature and Home text in both languages, specs §9.6, §10 and a new §16 part. The Lite tour does not change.

## Constraints
- Originals are never moved, renamed or changed. No trimming, conversion or audio mixing.
- `run_export_manifest`, Full's dialog and Full's eligibility rules do not change.
- Lite shows no ratings, tags or fields in this dialog. The exports do not use them.
- Never write to the real `data/` or `configs/games/`. Tests and captures use temporary copies.
- Styles come from `theme.py`; UI text is impersonal American English.

## Steps
- [x] S1 `prepare_batch_manifest` and the clip filter (Q6–Q10) as pure functions. Check: new `tests/test_batch_export.py`: games, verdicts, each preset, From and Through edges with and without times, missing capture time, missing source, titled and untitled names, By game and Flat, a destination inside a capture folder is refused.
- [x] S2 `BatchExportDialog` (Q5, Q9, Q11). Check: tests for counts, disabled states, preview and remembered settings.
- [x] S3 Card button and context menu (Q1, Q4). Check: tests that a click opens the dialog for that folder and does not change the selected card; the button is absent in Full and disabled for an empty folder; the hidden-games toggle still works.
- [x] S4 Submit and restore in Lite (Q10, Q12). Check: a test exports to a temporary folder, cancels, restarts the window in Lite and resumes; originals have unchanged size, time and hash.
- [x] S5 zh-CN, specs and README (Q13, Q14). Check: `uv run pytest tests/test_i18n.py`; diff review.

## Acceptance checks
- [x] `uv run pytest tests/test_batch_export.py tests/test_export_progress.py tests/test_i18n.py` → all pass, plus the narrowed Home card tests.
- [x] Lite Home at 150% in Dark, English and zh-CN, at normal and minimum window width: the button, status, folder path and recorder badge do not overlap. The picked look matches the board. Captures under `.scratch/2026-12-26-041-batch-export/`.
- [x] The dialog in Dark and Light, with Custom dates open: nothing clipped.
- [x] An export of two games over a custom time range from a temporary library gives exactly the expected files, and a job started in Lite opens and finishes in Full.

## Out of scope
- Batch export in Full, exporting several folders at once, trimming, MP4 conversion, moving or deleting originals.

## Execution notes
<!-- Executor only. -->
Baseline: 10f3fa9, 2026-12-26. `uv run pytest tests/test_export_progress.py tests/test_i18n.py` plus five Home card cases → 30 passed, 1 failed before any change (`test_home_capture_folder_hierarchy_and_summary`: expected card data lacks the `source` key added by P38).

- S1: bcb90dd, `tests/test_batch_export.py` → 18 passed.
- S2: 6dae25f, `tests/test_batch_export.py` → 20 passed.
- S3: e1d6214, batch export tests plus four Home card cases → 28 passed.
- S4: b5d498c, `tests/test_batch_export.py` → 25 passed, including cancel, restart in Lite or Full, and resume.
- S5: 1326b11, `tests/test_i18n.py` → 10 passed; `lrelease` → 1323 finished, 0 unfinished (53 new); diff review. The large `.ts` diff is `lupdate` refreshing source line numbers.

Choices within the Decisions:
- The card button uses `accent_default` with inverse text (the board's bright cyan), not Lite's muted `primary` fill. The dialog's Export keeps the standard Lite primary style.
- The game menu is a small `GameChecklistButton` on the shared `CheckMenu`: `FilterMenuButton` leaves individual games unchecked under All games, but Q5 has all checked at first.
- Blank From or Through imposes no bound, as in Full's date fields. Presets include today.
- Intentionally deleted clips are left out without being counted as unavailable, matching the library.
- The dialog adds the board's line "Clips without a title keep their original names."
- Game code starts checked (Q5 does not say).

Final checks:
- 1326b11 `uv run --no-sync pytest tests/test_batch_export.py tests/test_export_progress.py tests/test_i18n.py` + `test_ui.py` `test_home_folder_context_guards`, `_game_overflow_dark`, `_context_toggle`, `_label_stays_visible_when_full_text_fits`, `test_home_capture_folder_hierarchy_and_summary` → 55 passed, 1 failed (the baseline failure, unchanged).
- 1326b11 `ruff check` on `batch_export.py`, `output.py`, `widgets.py`, `folder_controller.py`, `theme.py`, `test_batch_export.py` → clean. `git diff --check main..HEAD` → clean.
- 1326b11 offscreen captures at 150%, temporary library: Lite Home, English and zh-CN, normal (1400×918) and minimum width (655 / 644): button, status, path and recorder badge do not overlap; top-right cyan button with status to its left matches the board. Light captured too.
- 1326b11 offscreen captures of the dialog, Dark and Light, English and zh-CN, Custom open: 640×520, nothing clipped, when the app starts in that theme (see Follow-ups for a live theme switch).
- Two-game custom-range export from a temporary library, started in Lite and finished in Lite or Full: exactly the three expected files, originals' size, mtime and SHA-256 unchanged (`test_cancelled_export_returns_paused_and_finishes_after_restart`).

Evidence: `.scratch/2026-12-26-041-batch-export/captures/` (`home-*`, `dialog-*`, `menu-*`); script `.scratch/2026-12-26-041-batch-export/capture.py`.

Follow-ups:
- Other custom painters still read the global `COLORS`, which a live Lite theme switch does not update; R1-A fixed only `FilenamePreview` and `CheckMenu`. The rest were not checked.
- At the minimum window height the Home footnote overlaps the folder list (`home-en-dark-minimum.png`). Card heights and Home layout are unchanged by this plan.
- "No detected games" on an empty folder card is not translated (existing literal in `folder_controller.py`).
- `test_home_capture_folder_hierarchy_and_summary` needs the `source` key.
- `specs/ui-layout-guide.md` does not describe the card button; Q14 did not list it.

Blocked: none.

Summary: Lite capture folder cards have Batch export (card button and context menu), a new dialog in `batch_export.py`, `output.prepare_batch_manifest`, and Lite now restores interrupted exports. `run_export_manifest` and Full's dialog and eligibility are unchanged. Look first at the delegate click handling in `widgets.py`.

### Response to R1 — 2026-12-26
- R1-A [must] fixed in dee2efb: `FilenamePreview` and `CheckMenu` (with `ProjectMembershipMenu`'s decoration) paint with `theme.current_colors`, which finds the Lite palette through parent widgets, including from dialogs and popups. `widget_colors` stops at the dialog or menu itself, so it would not have worked. `ui.set_theme` and `COLORS` are unchanged; Full has no window palette and still uses `COLORS`. Check: `test_preview_and_game_menu_stay_legible_after_live_theme_switches` failed before the fix (preview contrast 1.04) and passes after it.
- R1-B [should] fixed in 6993188: 全部游戏, 起始, 截止; the date error now reads 起始时间不能晚于截止时间。
- R1-C, R1-D, R1-E [note] no action.

Checks:
- dee2efb tree `uv run --no-sync pytest tests/test_batch_export.py tests/test_i18n.py tests/test_filter_menu.py` + export preview and membership menu cases (`test_project_workspace.py`), filter menu cases (`test_ui.py`, `test_lite_browse.py`), `-k "not light"` → 49 passed, 3 deselected. `ruff check` on touched files → clean.
- 6993188 `uv run --no-sync pytest tests/test_i18n.py tests/test_batch_export.py` → 36 passed.
- Full unchanged: export dialog, filter menus and membership menu in Full, Dark and Light, rendered from 3512a33 and from the fix → 10 of 10 pixel-identical (`.scratch/2026-12-26-041-batch-export/r1/`).
- Captures, offscreen at 150%: `.scratch/2026-12-26-041-batch-export/captures/r1/dialog-en-dark-switched-light.png`, `dialog-en-light-switched-dark.png`, `dialog-zh_CN-dark.png`, with matching `menu-*`.

## Review
<!-- Reviewer only. -->

### R1 — 2026-12-26
Verdict: fix needed
Reviewed: 10f3fa9..2d73210
Checks run:
- `pytest tests/test_batch_export.py` → 25 passed; `tests/test_export_progress.py tests/test_i18n.py` → 25 passed; `tests/test_project_workspace.py -k export` → 39 passed (run by the reviewer)
- `pytest tests/test_ui.py -k "home or folder"` → 44 passed, 1 skipped, 3 failed (run by the reviewer). The same three fail with the same messages on an export of `main`: `test_library_card_edge_aligns_with_search[Home]`, `test_home_and_session_cards_show_compact_time_without_rebuilding`, `test_home_capture_folder_hierarchy_and_summary`.
- Captures inspected: Home at normal and minimum width, the dialog in Dark, Light and after a live theme switch (reviewer)
- Second consumer of the manifest traced: `run_export_manifest` and `restore_export_jobs` use only destination, items and `project_name`; the restart test finishes a Lite job in both Lite and Full
Findings:
- **R1-A** [must] `src/dfsorter/widgets.py` `FilenamePreview.paintEvent` and `src/dfsorter/ui_menus.py` `CheckMenu` read the global `COLORS`, which keeps the startup palette after a live theme switch in Lite. After Dark → Light the filename preview is nearly invisible (`captures/dialog-en-dark-switched-light.png`). The cause predates this plan, but this dialog is the first to show it in Lite, where the theme button is in the toolbar. Expected: both use the widget's current colors, in both directions.
- **R1-B** [should, planner's error in Q13] zh-CN wording differs from the rest of the app. Q13 is corrected: All games 全部游戏, From 起始, Through 截止.
- **R1-C** [note] "No detected games" is untranslated on zh-CN folder cards (already F43).
- **R1-D** [note] The Home footnote overlaps the folder list at the minimum window height; not caused by this plan.
- **R1-E** [note] The three failing `test_ui.py` tests need their own small repair.

### R2 — 2026-12-26
Verdict: pass, accepted by the owner
Reviewed: 3512a33..e78cf85
Checks run:
- `pytest tests/test_batch_export.py` → 26 passed; `tests/test_i18n.py tests/test_export_progress.py` → 25 passed; `tests/test_filter_menu.py` → 4 passed; `tests/test_project_workspace.py -k "preview or membership or filename"`, 42 tests in four parallel parts → 42 passed (run by the reviewer)
- Captures after Dark → Light and in zh-CN Dark inspected (reviewer)
- Full's dialog and menus pixel-identical before and after, 10 of 10, accepted from the R1 response at dee2efb
Earlier findings:
- R1-A [must] fixed (dee2efb), verified by `test_preview_and_game_menu_stay_legible_after_live_theme_switches` and the capture
- R1-B [should] fixed (6993188), verified in the zh-CN capture
- R1-C, R1-D, R1-E [note] left for later
Findings:
- **R2-A** [note] Other custom-painted widgets that read the global `COLORS` may keep the old palette after a live theme switch in Lite. Not checked in this plan.
