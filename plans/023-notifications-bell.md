# P23 — Replace the status bar with a notifications bell

Status: done
Base: d218f11
Created: 2026-12-16 · Approved: 2026-12-16

> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Leave new zh-CN translations empty (the coordinator writes them). Set Status to `review` when every step is done.

## Goal
Nothing appears at the bottom of the window any more. Problems (an unreadable recording, a failed automatic scan, configuration errors, settings that could not be saved) and confirmations ("Added 3 clips", "Review complete…") are collected in a bell menu in the navigation bar. A yellow filled circle with a number on the bell shows how many problems have not been seen. Every problem names what is wrong, so a lone "1 warning" with no explanation can't happen again.

## Context
Verified at Base `d218f11`.
- Status bar: `ScanStatusBar` in `src/dfsorter/widgets.py` (~line 387: scan-summary chips `scan_metrics` / `scan_warnings` / `scan_details`, 12 s `scan_timer`, `update_visibility()` added in 92d0284 so it hides when empty). Installed in `Window.__init__` (`src/dfsorter/ui.py:325`, `self.status_bar`, `setStatusBar`). Browse fullscreen hides/restores it (`src/dfsorter/browse.py` `_set_fullscreen`, `window.statusBar()` in the hidden-widget list, and `window.status_bar.update_visibility()` on exit).
- `statusBar().showMessage` callers (21), grouped by Decision Q2:
  - Problems: `ui.py` `Window.error()` (~806; also sets `command_error`, which stays), `ui.py:552` "Configuration errors — see Games", `ui.py:1792/1808` "Automatic scan: …", `folder_controller.py:524` "Automatic scan: {errors}", `project_export_dialog.py:438` "Job queued; application preferences could not be saved: {error}".
  - Confirmations: `editing.py:904, 977, 988, 1032` (review-end and pending-clip messages), `clip_library.py:123` "Filters widened to show this clip", `project_workspace.py:1333, 1389` (added/removed counts), `browse.py:933` (deletion status such as "Moved to Recycle Bin"), `folder_controller.py:327` "Catalog entries removed. Backup: {backup}", `unavailable_dialog.py:219`, `ui.py:2128, 2136` "Closing after … stops…".
  - Dropped: `ui.py:1052/1060` "Loading…" (slow page navigation; the tab state already shows it).
- Scan summary: `folder_controller.py:518–521` calls `window.status_bar.show_scan_summary(hits, probes, warnings, errors)` after non-quiet scans. `ScanCoordinator` (`src/dfsorter/scanning.py`) counts `metrics["warnings"]` from per-file `item["error"]` (line ~192), a missing ffprobe (~217) and folder exceptions (~244). Only folder-level `errors` are returned as text; per-file errors are counted but never named.
- Re-probe bug: `ScanCoordinator.inspect` (~line 94) reuses a cache entry only if `cached["hdr"] is not None`. Failed inspections are stored with `hdr` NULL, so a damaged file is re-probed on every scan, including the 30 s quiet scans. The 24 h retry rule (`time.time() - cached["inspected_at"] < 86400`) never applies. Seen live: `data/dfsorter.log` has 1,436 scans with `probes: 1, warnings: 1`. The file is `E:\2. Library\Recordings\VAL\…\20240907-144346--4-KillStreakAchv-6c72.mp4` with "moov atom not found" (an unfinalized recording).
- Counterpart to adapt: Output Jobs, `src/dfsorter/activities.py` (`Activities`: a `QMenu` popup of `QWidgetAction` cards, header with `paneHeading` title and close button, empty state, unseen-completion state) and its 26 px icon-only nav button (`ui.py:395–405`, properties `navUtility` / `navUtilityStyle="ghost"`). Icons: `icon()` / `set_icon()` in `widgets.py`; Lucide source `node_modules/lucide-static/icons/bell.svg`, copy it into `resources/icons/` (LICENSE already there).
- Specs that mention the status bar: `specs/ui-layout-guide.md` (~line 370: the status-bar paragraph, updated in d218f11; Output Jobs paragraph right after it), `specs/dfsorter-specs-clean.md:526` (Browse fullscreen hides "status bar"), `:580` ("Report failures in the status bar").
- Tests touching the status bar: `tests/test_ui.py` (17 references, including the scan-summary test at ~7465 and `test_status_bar_exists_before_deferred_startup_work`), `tests/test_project_workspace.py` (3), `tests/test_lite_browse.py` (3).

## Decisions
- Q1 Status bar: removed entirely. No scan summary or message at the bottom of the window in either mode. Scan statistics (cached / inspected counts) go only to the log (owner: "Let's just not have a scan summary or other message down there").
- Q2 What the bell holds: problems and confirmations. Problems are warnings and errors (Context list). Confirmations are listed in the bell too but never count toward the badge. "Loading…" is dropped (owner, Q1 Problems only plus Q2 "Bell": the later, more specific answer puts confirmations in the bell, so the problems-only part is read as applying to the badge).
- Q3 Badge: a yellow filled circle (`status_warning` fill) with the number of unseen problems in `text_inverse`, 10 px semibold, centred on the bell's top-right corner. It shows `9+` above 9 and is hidden at 0. Opening the menu marks every current problem seen and hides the badge. A problem that reappears in a later scan with the same key stays seen. A new key is unseen (owner: "yellow filled circle with a number"). The icon is Lucide `bell` in every state; the badge carries the state, so no `bell-dot`.
- Q4 Placement: icon-only 26 px nav utility between Redo and Output Jobs, styled like Output Jobs (`navUtility`, ghost). Spacing: Redo, 16 px, Bell, 8 px, Output Jobs. Tooltip and accessible name "Notifications"; with unseen problems, "Notifications · {count} problems" (separate singular source "1 problem") (owner: Q4a).
- Q5 Menu layout, adapting `Activities`: header "Notifications" with a close button. Then a **Problems** section (only when there are problems), one card per problem: a warning dot, a one-line title, a secondary reason line (elided, full text in the tooltip), and actions **Show in folder** (file problems only; selects the file in Explorer like the Share job) and **Dismiss**. Then a **Messages** section, newest first, each line with the local time (`HH:mm`) and text, plus a **Clear** text button in the section header. With neither, show the empty state "No notifications". Width and card styling match Output Jobs.
- Q6 One entry per problem (owner: Q3a). Keys: file problems `file:<path>`, automatic-scan failures `scan:<message>`, configuration errors `config`, settings-save failure `settings`, `Window.error` `error:<message>`. A repeat updates the existing entry's text and time and does not add a new one.
- Q7 File problems come from scans. After each scan, quiet or not, the set of file problems for the scanned folders is replaced by that scan's errored files: a file that now reads fine, or no longer exists, drops out. Title: the file name. Reason: the ffprobe / OS error text, first line, trimmed. Missing ffprobe is one problem, `ffprobe`, "ffprobe unavailable; uncached media metadata cannot be inspected". Folder-level scan exceptions are `scan:<message>` problems and are replaced likewise on the next scan.
- Q8 Dismiss hides a problem for this run. A dismissed file problem comes back only if the file's size or modification time changes. Other dismissed keys come back only if their text changes. Nothing is persisted: problems, dismissals and messages last for this run (owner: Q3a).
- Q9 `config` resolves (drops out) when the configuration reloads without errors.
- Q10 Messages keep the newest 50 for this run. Confirmations never open the menu or animate anything.
- Q11 Re-probe fix: a cached entry whose `error` is set is reused for 24 h after `inspected_at` regardless of `hdr`; a successful entry still requires `hdr`. Its cached error still counts as a file problem (Q7), so the problem persists across scans without re-running ffprobe.
- Q12 Browse fullscreen: the bell sits in the navigation strip, which fullscreen already hides; nothing else changes.

## Constraints
- `command_error` (the inline error label set by `Window.error`) is unchanged.
- Output Jobs behaviour and layout unchanged apart from the 8 px gap before it.
- English strings impersonal and American (AGENTS.md); wrap all new strings for translation. Run `pyside6-lupdate -no-obsolete` over `src/dfsorter/*.py` and leave new zh-CN entries empty and unfinished.
- Reuse theme tokens and the Output Jobs card styling; no hard-coded colours.
- No persistence or schema change.

## Steps
- [x] S1 Scanning: apply the Q11 cache fix in `ScanCoordinator.inspect`. Expose per-file problems in the scan result: each errored item's `path`, `folder_id`, `error`, `size`, `mtime_ns`, plus the scanned folder ids. Keep the `run()` return shape backward-compatible for existing callers, or update every caller and test. — check: a focused test where an errored cache entry with `hdr=None` and a recent `inspected_at` is reused without calling `inspect_media`, and one older than 24 h is re-probed; the result lists the errored file; existing `tests/test_scanning.py` cases for inspection/cache pass.
- [x] S2 Notifications model and bell UI in a new `src/dfsorter/notifications.py` (Q3–Q6, Q8, Q10): `Notifications(QObject)` with `report(key, title, reason="", path=None, signature=None)`, `resolve(key)`, `replace_file_problems(folder_ids, problems)`, `message(text)`, `dismiss(key)`, `clear_messages()`, and a `changed` signal. Add the bell button and badge painting to the navigation bar (`ui.py`), the menu adapted from `Activities`, and the `bell.svg` icon. No callers yet. — check: focused tests (Dark) for badge count, `9+`, seen-on-open, repeat-is-seen, dismiss and reappear-on-signature-change, file-problem replacement, the 50-message cap and the empty state.
- [x] S3 Route every caller (Context list, Q2) to `window.notifications`. Feed scan results into `replace_file_problems` and folder errors into `scan:` problems after every scan (Q7). Raise `config` and resolve it on a clean reload (Q9). Remove `ScanStatusBar`, the status bar (`setStatusBar(None)` or equivalent so `statusBar()` is never shown), the fullscreen status-bar handling and the "Loading…" message. Update the affected tests to assert on notifications instead. — check: `grep -rn "statusBar()\|status_bar\|show_scan_summary" src/dfsorter` → no matches; the rewritten scan test shows a named file problem and no bottom message; the affected tests in `tests/test_ui.py`, `tests/test_project_workspace.py` and `tests/test_lite_browse.py` pass.
- [x] S4 Specs and strings: replace the status-bar paragraph in `specs/ui-layout-guide.md` with the bell (placement, badge, menu sections) and fix `specs/dfsorter-specs-clean.md:526` and `:580` ("Report failures in the bell's Problems section"). Run lupdate (Constraints). — check: diff review; `tests/test_i18n.py` passes.
- [x] S5 Captures, Dark, Full, 1400×950: (a) no problems, menu closed; (b) one damaged-file problem plus two messages, badge "1", menu closed; (c) the same with the menu open; (d) after opening, badge gone; (e) bottom of the window with no strip below the panels. Lite: (b) only. Register `msyh.ttc` if any capture uses zh-CN (see `.scratch/2026-12-16-zh-scale/capture.py`). — check: captures under `.scratch/2026-12-16-023-notifications/`; then report with `worker_done`.

## Acceptance checks
- [x] S1 and S2 focused tests pass, plus the scanning, i18n and status-replacement tests named in S3/S4, all Dark (`uv run pytest -q <selected cases>`).
- [x] `grep -rn "statusBar()\|status_bar\|show_scan_summary\|ScanStatusBar" src/dfsorter` → nothing.
- [x] Re-probe fixed: with a damaged file in a folder, two consecutive scans inspect it at most once (`probes` 0 on the second), and it is listed once in Problems with its file name and the reason.
- [x] Captures (S5) show the bell between Redo and Output Jobs, matching Output Jobs' size and ghost style; the yellow numbered badge only while problems are unseen; nothing below the panels except the 8 px window ground; menu cards styled like Output Jobs (`specs/ui-layout-guide.md`, Output Jobs paragraph).
- [x] The Browse fullscreen desktop tests still pass (`uv run pytest --desktop -m desktop tests/test_ui.py -k browse_fullscreen_restores`).

## Out of scope
- Persisting notifications or dismissals across runs.
- Toasts or any other on-screen transient message.
- Repairing or ignoring damaged recordings (beyond Show in folder and Dismiss).
- zh-CN translations (coordinator).

## Execution notes

Baseline: `6e47539`, 2026-12-16. `uv run pytest -q tests/test_scanning.py tests/test_ui.py::test_status_bar_exists_before_deferred_startup_work` → 22 passed. Only the plan and index differ from Base. Status-bar search also found the range editor clearing temporary messages.

- S1 `3171749`. `uv run pytest -q tests/test_scanning.py` → 21 passed. The strengthened cache regression failed on the baseline with 3 repeat probes instead of 0.
- S2 `bbb1057`. `uv run pytest -q tests/test_ui.py -k 'notification_bell_badge or notification_replacement'` → 2 passed, 403 deselected.

- S3 `590adb1`. Affected UI checks → 14 passed, then 4 Dark cases passed including the submission test. Project Workspace and Lite Browse → 7 passed. Source search → no matches.
- S4 `26908c7`. Diff reviewed. `uv run pyside6-lupdate -no-obsolete` over the source glob → 13 new, 1168 existing, 8 obsolete removed. `uv run pytest -q tests/test_i18n.py` → 8 passed.
- S5 `2eecfd5`, `9a1833c`, `b380fc3`. Native captures exposed a 28 px computed bell height and popup placement to the right of the bell. Matched the shared 26 px size, right-aligned the popup with the bell and moved card actions below the reason to retain filename width. Confirmed the badge stays cleared when a previously seen key returns. Refreshed TS locations with `-disable-heuristic sametext` to keep all 13 new entries empty and unfinished.

Acceptance:
- `9a1833c`: `uv run pytest -q tests/test_scanning.py tests/test_i18n.py tests/test_ui.py tests/test_project_workspace.py tests/test_lite_browse.py -k 'test_scanning or test_i18n or notification or shift_enter_twice_ends or review_advance_skips or review_advance_is_separate or next_undefined_navigation or auto_scan_discovers or navigation_waits or skip_status_reports or home_opens_clip_by_widening or lite_immediate_recycle'` → 51 passed, 545 deselected.
- `b380fc3`: `uv run pytest -q tests/test_ui.py -k 'notification_bell_badge or notification_replacement'` → 2 passed, 403 deselected. `uv run pytest -q tests/test_i18n.py tests/test_ui.py -k 'test_i18n or scan_notifications_name_failed_file or config_notification_resolves'` → 11 passed, 402 deselected. The scan cases assert probe counts [1, 0] and one filename and reason in both scan modes.
- `b380fc3`: `rg -n 'statusBar\(\)|status_bar|show_scan_summary|ScanStatusBar' src/dfsorter` → no matches. Ruff passed for changed Python files.
- `2eecfd5`: `uv run pytest --desktop -m desktop tests/test_ui.py -k browse_fullscreen_restores` → 2 passed, 403 deselected.
- `b380fc3`: `uv run python .scratch/2026-12-16-023-notifications/capture.py` → six native Dark captures with a 1400×950 window. Measured 16 px after Redo, 8 px before Output Jobs and 8 px of ground below the panels. Inspected the card, badge and menu states visually.

Evidence: `.scratch/2026-12-16-023-notifications/` contains `full-a-no-problems.png`, `full-b-unseen-problem.png`, `full-c-problems-and-messages.png`, `full-d-problem-seen.png`, `full-e-bottom.png` (bottom crop), and `lite-b-unseen-problem.png`.

Follow-ups: Coordinator supplies zh-CN translations.
Blocked: None.

Summary: Full and Lite now use the bell for problems and confirmations. Scan results maintain named file problems even when the inspection is cached. A failed single-clip deletion uses Problems, while a successful deletion uses Messages. A canceled scan leaves problems for unscanned folders in place. The command error label remains inline.

### Response to R1 — 2026-12-16

- R1-A [should] fixed in `2df1582`. File problems skip path-only lines and remove the leading ffprobe diagnostic tag. Manual and quiet scan checks both verify that the reason is exactly “moov atom not found.”
- R1-B [should] fixed in `2df1582`. The bell shares Output Jobs' 1 px default outline, hover and pressed styles. Refreshed all six native Dark captures in `.scratch/2026-12-16-023-r1-ab/` and inspected `review.png`.
- R1-C and R1-D were outside the requested fix.

Checks: `uv run pytest -q tests/test_ui.py -k 'notification_bell_badge or notification_replacement or scan_notifications_name_failed_file'` → 4 passed, 401 deselected. Ruff on changed Python files and `git diff --check` passed.

## Review

### R1 — 2026-12-16
Verdict: pass
Reviewed: d218f11..f9c22b3
Checks run:
- Read the full diff (`scanning.py`, `folder_controller.py`, `ui.py`, `browse.py`, `theme.py`, new `notifications.py`, tests): Q1–Q12 implemented as decided; caller routing matches the Context list; `command_error` kept (run by the reviewer).
- Focused suite (51 passed), Browse fullscreen desktop (2 passed), re-probe probe counts [1, 0], status-bar `rg` (no matches) and Ruff, accepted from Execution notes at 9a1833c / b380fc3 / 2eecfd5; only plan and translation commits follow.
- Coordinator translated the 13 new strings in f9c22b3; `pyside6-lrelease` → 1181 finished, 0 unfinished; `uv run pytest -q tests/test_i18n.py` → 8 passed (run by the reviewer).
- Read the native Dark captures in `.scratch/2026-12-16-023-notifications/` (run by the reviewer): bell between Redo and Output Jobs with 16 / 8 px gaps, yellow numbered badge only while unseen, menu sections, 8 px ground below the panels. Review sheet: `.scratch/2026-12-16-023-review/`.
Findings:
- **R1-A** [should] `notifications.py:85` — the reason is ffprobe's first line, which for the owner's damaged file reads "[mov,mp4,m4a,3gp,3g2,mj2 @ 000002310ac0da80] moov atom not found" and elides before the useful part. Expected: strip a leading `[demuxer @ 0x…]` tag and skip lines that only repeat the path, so the card reads "moov atom not found". (The plan's Q7 asked for the first line; this is a plan gap, not an executor error.)
- **R1-B** [should] `theme.py:655` — the bell is a borderless ghost button, while Output Jobs beside it has a 1 px `border_default` outline (`QToolButton#activitiesButton`). The plan asked for Output Jobs' styling; either give the bell the same outline/hover/pressed rules, or confirm the borderless look (it matches Theme and Settings).
- **R1-C** [should] `scanning.py:70` — the manual-scan progress dialog no longer shows "Cached · Inspected · Warnings · Catalog updates" (outside Q1, which covered only the bottom bar). Restore the counts there, or keep them log-only.
- **R1-D** [note] "Review complete — press Shift+Enter again to end the review." is an instruction that now appears only in the bell's Messages (owner Q2). If it is missed in practice, consider an inline hint in the Editing command area.

### R2 — 2026-12-16
Verdict: pass
Reviewed: 6dbcf7b..ad8225a
Checks run:
- Read the `2df1582` diff: `_file_problem_reason` strips the `[demuxer @ 0x…]` tag and skips path-only lines; the bell shares Output Jobs' outline, hover and pressed rules (run by the reviewer).
- Native Dark capture `.scratch/2026-12-16-023-r1-ab/full-c-problems-and-messages.png`: the card reads "moov atom not found"; the bell has the same 1 px outline as Output Jobs (run by the reviewer).
- `uv run pytest -q tests/test_ui.py -k 'notification_bell_badge or notification_replacement or scan_notifications_name_failed_file'` → 4 passed, Ruff and `git diff --check` clean, accepted from the Response at 2df1582; only a plan commit follows.
Earlier findings:
- R1-A [should] fixed (2df1582), verified in the capture and the scan tests.
- R1-B [should] fixed (2df1582), verified in the capture.
- R1-C [should] still open: the manual-scan progress counts are gone; awaiting the owner's call (restore or waive).
- R1-D [note] open as a follow-up.
Findings: none new.

Owner, 2026-12-16: R1-C waived (scan counts stay log-only); P23 accepted.
