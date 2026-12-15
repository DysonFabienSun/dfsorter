# P17 — Bring the D10 design to DFSorter Lite

Status: review
Base: 8477ffb
Created: 2026-12-14 · Approved: 2026-12-14

> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal

Give Lite a quieter workspace with a large player, one native title, legible panel headings and consistent controls. Preserve current workflows, data and keyboard operation.

## Context

- The owner resolved D2–D9 and invoked `picks` on D10. D10-Q1a is the unclicked recommendation to plan. The visual reference is `D:/1. Workflow/2. Resources (for Projects)/DFS/DFDesign/art/app-themes/dfsorter/passes/10-lite-review/board.html` and its subject's README and FEEDBACK. Open via DFDesigner. Use D5 for control states and D6 for baseline alignment. The HTML is a mockup with sample content and simulated controls. It uses CSS crops of the original screenshots for the player and thumbnails. Never ship the HTML, screenshots, example data or mock behavior.
- Read `specs/dfsorter-specs-clean.md` §9.6, §10.1, Games and the docked workspace rules, and `specs/ui-layout-guide.md` §§2–6. P15/P16 already provide docked frames, a native caption, stacked Clip, three verdicts and folding Share. DFDesign `standards/patterns.md` points back to this project's theme, PanelFrame, PanelGround, PanelHeader and window_chrome. Reuse them and keep mpv free of graphics effects.
- At Base, `src/dfsorter/ui.py` (2,040 lines) applies the theme before choosing Lite and again on theme changes. Window constructs the native title through `app_paths.app_identity` and already has a single tab row. Startup and reset_layout both request [420, 980] with stretch 0/1. That request is about 30%. The 56% pictured in the original screenshot is not a coded default. Measure actual settled Qt geometry and minimum widths before adjusting. Browse restores splitter sizes on fullscreen exit.
- `theme.py` (697 lines), `widgets.py` (1,786), `browse.py` (898) and `config_editor.py` (2,159) share components with Full. Six PanelHeader construction sites include Full-only pages. `panel_heading` also supplies `browse_share.ShareBarHeader`. At Base 46 test lines match `panel_heading|panel_header|panel_label|splitter\.|PanelHeader|library_panel|share_bar|verdict_switch`. Full tests explicitly require 28 px strips and 11 px tracked uppercase. Keep those assertions. Add Lite-specific checks.
- `CaptureFolderDelegate.title_layout` already elides in the middle and reserves status/marker space. Its sizeHint reserves one chip line. `ShareBarSummary` already shares a baseline for folder and filename. `GameIdentityPane` and the reduced config editor already enforce editing permissions. Preserve those paths.
- Resources are resolved by `app_paths.resource_path`. `packaging/build-release.ps1` and `packaging/build-live.ps1` explicitly copy assets. Neither currently bundles Geist.

## Decisions

- Q1 Scope (D10, proposed boundary for approval). Implement the Lite workspace only. Scope the Slate palette to Lite Dark, including System resolved dark. Use the existing Light palette for the same Lite structure, with semantic roles for contrast. Preserve Full appearance, first-run chooser, existing mode restart behavior and all settings. Reuse shared helpers with explicit Lite styling and avoid leaking state across windows or theme switches. No new appearance preference.
- Q2 Workspace (D2). At first settled layout and explicit reset aim for 37% of usable splitter width, excluding the handle. Honor both minimums. Keep dragging and ordinary resize behavior, never snap back on a page change, rescan, theme change or fullscreen exit. No new persistence. At 1402×950 and 1100×760 aim within one percentage point unless limited by actual minimums. Resolve accidental oversized hints instead of clipping controls. Keep existing card metrics, player, timeline, fullscreen and caption controls.
- Q3 Palette and type (D3-Q1d, Q2b and title-case follow-up). Ground #111820, panel #19222C, header surface where used #1D2833, control #263341, border #303E4C, primary #DCE5ED, muted #A1B1C0, selection #233B46, row rule #24303B. Keep cyan #43B6C3 for position, selection edges and focused panel corners. Neutral scrollbars. Use Geist Semibold 600 at 15 logical px, natural title case without uppercase tracking, for panel headings. Keep existing UI, clip title, code, filename and fallback type roles. Preserve CJK fallback. Bundle verified Geist with its redistribution license in resources/fonts, register once via Qt, fall back to the UI semibold face if unavailable. Use the D10 font as the match reference. Verify source and license before copying, never depend on installed Geist.
- Q4 Shell (D9-Q1b supersedes D4-Q1c, D4-Q2c stays). Use only the native app identity, preserving release/dev distinctions and native fallback. Muted light Slate caption text #C5D1DC where supported. No second wordmark. Tab group starts at the workspace's outer panel edge, 10 px in D10. Aim for a 42 px navigation row, soft active fill and right-aligned utility controls. Integrated headings with a muted leading Lucide icon, no shaded band or bottom rule, 36 px reference height, 15 px inset, 8 px icon gap. Use library, folders, monitor-play, film, share-2, gamepad-2 and id-card for Library, Capture folders, Preview, Clip, Share, Games and Game identity. Keep existing counts, actions and quiet focus corners. Use shared icon() and licensed local SVGs.
- Q5 Controls (D5-Q1b/Q2b). Soft fills, subtly inset search with search icon, 5 px control radius, quiet ghost actions and restrained destructive fill. Preserve hover, press, visible keyboard focus, disabled and selection distinctions. Use D5's inset three-way switch with one selected segment, internal U/K/D hints, star and delete-later glyphs. Neutral, green and muted red checked states. Centre each icon/text/hint group. D5 reference is 366×40 with 4 px inset and 3 px gaps. Allow content-driven growth for actual fonts and scaling. Preserve exclusive selection, shortcuts, history, safeguards and accessibility. Keep native Qt widgets and handlers.
- Q6 Browse (D6-Q1a/Q2a). Keep the title and pencil above source filename, verdict below, folded Share in one row. Match the 44 px D10 folded row where space permits. Align the heading, range, arrow, path, separator and filename including suffix on one text baseline. Vertically centre icons, chevron and Share button. Preserve path priority, elision, tooltips, title editing, keyboard toggle, folded-state preference, expansion collapse of Clip metadata, encoding details, errors, cancellation and actual export behavior. D10 sample strings do not replace live summaries.
- Q7 Home (D7-Q1a). Keep full-path cards with status, summary and outlined game counts. Preserve the final path component where it fits and full tooltip. Wrap counts to further lines when needed using one measured layout for size and paint, recompute on viewport resize. Keep status, NVIDIA marker, unmapped and changed counts, context actions, discovery and empty states. Never aggregate real games into the board's illustrative Other games entry.
- Q8 Games (D7-Q2a). In Lite replace the redundant single Identity tab chrome with the Game identity panel and selected game heading. Align labels and values in shared columns. Render read-only values as selectable quiet text, preserve all aliases, show a dash for no aliases. Only the learned display code looks editable. Retain source, clip count when available, Merge rules, validation, read-only configured identities and Full-mode explanation. No new queries just for sample data. Keep list controls and existing Full editor unchanged.

## Constraints

- Keep scope within D10. Use shared theme tokens, Qt metrics, layouts and existing role helpers. Preserve accessible names, focus order and adequate hit areas. D10 sizes are logical targets, not fixed input widths. Compare equivalent client areas allowing for native frame metrics.
- No changes to data, settings schema, game files, language behavior, media, network access at runtime, build outputs or release defaults. Keep tests and evidence isolated from personal data. No live build, ZIP, push, tag or DFDesign edits.

## Steps

- [x] S1 Update the two canonical specs for Q1–Q8 including Lite exceptions to the panel strip, identity tab, folder counts and Share geometry. Check the diff for conflicts with Full and existing functional requirements.
- [x] S2 Add licensed font and used icon assets, explicit live and release copy rules, registration, fallback, Lite theme routing and Slate tokens. Check C1 and static asset paths. Do not invoke builds.
- [x] S3 Apply the single-title navigation, integrated panel headings, neutral scrollbar and splitter defaults. Check C2 and capture settled widths before and after reset.
- [x] S4 Apply soft controls and inset verdict styling, then align the Share header across mixed fonts. Check C3 in Dark.
- [x] S5 Adapt Home folder cards and chip wrapping in the existing delegate. Check C4 at both widths.
- [x] S6 Adapt Lite game identity presentation for both game sources. Check C5 and retain Full form layout.
- [x] S7 Inspect integrated Dark states, finish any directly related fixes, record evidence, checks and deviations, tick steps and acceptance, and set plan and index to review. Check C6. Do not repeat passing checks unless affected.

## Acceptance checks

- [x] C1 Add focused Dark tests in `tests/test_interface_mode.py` for Lite theme isolation, font registration with no preinstalled face required and the missing-font fallback. Run `uv run pytest -q tests/test_interface_mode.py -k "lite_slate or lite_heading_font"` with new test names matching that selection. Verify resources and license paths in both scripts by diff. Parse edited PowerShell files without executing them.
- [x] C2 Add Dark cases named with `lite_workspace` in the same file for heading metrics and startup/reset, drag, resize, page switch and fullscreen restoration. Run `uv run pytest -q tests/test_interface_mode.py -k "lite_workspace or navigation_and_settings"` and `uv run pytest -q tests/test_ui.py::test_panel_heading_uses_shared_typography_and_centerline[dark]`. Verify the existing Full contract still holds.
- [x] C3 Extend the D6 baseline assertion through heading and range using actual font metrics. Text baselines and centred controls within one logical px. Run `uv run pytest -q tests/test_lite_browse.py -k "verdict_keys_and_buttons or share_bar_paints_folder or share_bar_keeps_last or share_bar_row_toggles or title_pencil_follows"`. Confirm title and filename priorities, folding and verdict behavior remain intact.
- [x] C4 Add a Dark `test_lite_folder_card_reflow` in `tests/test_interface_mode.py`. Run `uv run pytest -q tests/test_interface_mode.py::test_lite_folder_card_reflow`. Check narrow, wide and back with many counts, a long path, a marker and paused status. No overlap, clipping or stale heights.
- [x] C5 Run `uv run pytest -q tests/test_interface_mode.py::test_lite_game_identities`. Extend to verify both aligned layouts, read-only styling and accessible values. Preserve existing write protection and learned code save assertions.
- [x] C6 Capture Dark Lite Home, Browse and Games at both D10 sizes under `.scratch/YYYY-MM-DD-017-lite-review/` with synthetic data. Include Home long paths, paused and empty, Browse short, long and untitled, Share folded and expanded, three verdicts, keyboard focus and disabled Share, Games learned and configured. Check hover and pressed controls and one separate scaled-display sample. Record actual player and library sizes. Compare to D10 and the updated layout guide. Review-specific check: independently compare the narrow Browse and Home captures with D10 and inspect the native-caption fallback and resource copy paths. Run `git diff --check` and inspect status before commits.

## Out of scope

Full redesign, new Light palette, P14 localization, new playback or folder features, broad refactors, shared DFDesign standards, release work and live builds.

## Execution notes

Baseline: 8c1f850, 2026-12-14. Only the approval plan and index differ from 8477ffb. Clean initial tree. The Dark navigation and Games selection passed (3 passed, 10 deselected), and the Full Dark panel heading contract passed (1 passed). D10 opened in DFDesigner.

- S1 (2927b40). Canonical spec and layout guide diff reviewed against the Full rules and Lite workflows. Git diff check passed.

- S2 / C1 (2dfeb73). Targeted Lite Slate and font tests passed (3 passed, 13 deselected). Both PowerShell scripts parsed and their font/icon copy paths were reviewed. The D10 font SHA256 is 39FB61A385B9BBAC6FF86C03A948D32F6D5626CD993E4A7E1A62D73D3A54BC79. Its embedded Geist version, authors and SIL OFL 1.1 match Vercel Geist 1.8.0 and the Google Fonts license. The board and upstream binaries differ, so the board font is the reference asset and the upstream OFL is the included license.

- S3 / C2 (86ddb42). Lite workspace and navigation checks passed (4 passed, 14 deselected). The unchanged Full Dark heading test passed (1 passed). The baseline probe measured Home at 784/594 and 694/382 px after ordinary resize, with a 443 px library minimum. The natural-width filter flow drops the measured library minimum to 180 px. Reset at comparable client widths gives 508/866 and 397/675 px, both 37.0%. Ordinary window growth stays in the content pane. The offscreen backend cropped Qt's saved normal window geometry on fullscreen exit, so Lite restores the previously recorded normal client rectangle directly.

- S4 / C3 (bffd349). Targeted Lite Browse checks passed (5 passed, 30 deselected). The test measures the heading, range and arrow text baselines, the painter positions for path and filename, and the centered icon, Share and chevron. Verdict keyboard and button behavior, filename priority, folded toggling and title pencil remain covered.

- S5 / C4 (dda47e2). Dark folder card reflow passed (1 passed). The viewport resize test checks all 12 chips, paused status, marker, path tail, full tooltip, fitting rects and matching narrow heights after a wide resize.

- S6 / C5 (710d10d). Dark Lite identity check passed (1 passed). It verifies both value columns, selectable accessible labels, displayed aliases, source and clip count, learned edit persistence and configured write protection.

- S7 / C6. Inspected native Windows Dark Home, Browse and Games at 1402 x 950 and 1100 x 760 client sizes, and Home/Browse on a separate 150% display. Compared narrow captures with the D10 Home long-path and Browse short-title board states and the revised guide. The 10 px alignment, integrated headings, folded Share, verdict layout and folder reflow match the D10 composition. Native library widths are 508 and 397 px (37% of 1374 and 1072 px). Folded player widgets are 862 x 597 and 671 x 407 px. The video containers are 838 x 503 and 647 x 313 px. D10's narrow mock renders a 593 x 334 px 16:9 frame; DFSorter fits about 556 x 313 px in the native narrow player at the comparable client size. The native window keeps its status bar and original transport geometry. Home retains its footer placement and the narrow filter row can wrap when live labels require it. Native caption code keeps the existing DWM failure behavior and the release/dev identity path.
- Final relevant checks. Interface-mode selection matching C1, C2, C4 and C5 passed (9 passed, 10 deselected). Lite Browse C3 selection passed (5 passed, 30 deselected). Full Dark heading and lazy icon rendering passed (2 passed). Full Dark Games identity and DWM failure handling passed separately (1 each). Scoped Ruff passed. Both packaging scripts parsed without execution and the resource paths resolve to the bundled app assets.

Evidence: `.scratch/2026-12-14-017-lite-review/` contains the 1402x950 and 1100x760 PNG sets for Home (including empty), Browse (short, long, untitled/disabled Share/keyboard focus, expanded Share, plus narrow hover and pressed) and Games (learned and configured). See `scaled-150pct-home.png`, `scaled-150pct-browse.png`, `desktop-geometry.txt`, `scaled-geometry.txt`, `d10-narrow-home.png` and `d10-narrow-browse.png`. Native window capture uses PrintWindow for the caption, Qt for client widgets and the decoded synthetic clip frame at the measured mpv surface bounds. No personal data or screenshots are included in the committed resources.

Follow-ups: None.

Blocked: None.

Summary: Lite now uses Slate in Dark, integrated Geist headings, a settled 37% starting splitter, soft controls, reflowing Home cards and quiet aligned Games fields. Browse keeps the existing player/transport and the live title, verdict and Share paths. The narrow video geometry differs from the mock as recorded above.

### Response to R1 — 2026-12-15

- R1-A [must] fixed in `491b0ce`. Rich library titles use the supplied window palette for mainline text after a Dark refresh. The regression test reproduced the global `#334455` leak before the fix. Checks passed with `uv run pytest -q tests/test_lite_browse.py -k 'lite_slate_rich_title or title_keys_and_focus_save'` (2 passed, 34 deselected) and `uv run pytest -q tests/test_interface_mode.py::test_lite_slate_dark_isolates_windows` (1 passed). A direct style check confirmed Full Dark and on-video colors. The rerun of the reviewer's probe retained Slate `#DCE5ED` before and after the global palette mutation. Output and refreshed offscreen captures are in `.scratch/2026-12-15-017-r1-a/`. Scoped Ruff and `git diff --check` passed.

### Response to R2 — 2026-12-15

- R2-A [must] fixed in `a67bc43`. The Browse rich working title uses the window palette and is rebuilt by the existing theme refresh. In Lite, the rich label is hidden and the inline editor and game-code label are visible. The regression checks the rich label's Slate prefix and mainline after changing the global primary to `#334455` and reapplying Dark. At baseline `c7e7529` with the test added, the rendered colors were `#8A96A3` and `#334455` (1 failed, 2 passed, 34 deselected). After the fix, `uv run pytest -q tests/test_lite_browse.py -k "lite_slate_rich_title or working_title or title_keys_and_focus_save"` reported 3 passed, 34 deselected. `uv run ruff check src/dfsorter/browse.py tests/test_lite_browse.py` and `git diff --check` passed.
- R2-B [note] is tracked as F25.

## Review

### R1 — 2026-12-14
Verdict: fix needed
Reviewed: 8477ffb..96942ce

Checks run:
- Reviewer ran the combined C1–C5 Lite selections from tests/test_interface_mode.py and tests/test_lite_browse.py with uv run pytest -q (14 passed, 40 deselected). Accepted the additional Full heading, Games, icon and DWM results recorded by Sol at 710d10d. Only plan commits followed.
- Reviewer ran git diff --check 8477ffb..96942ce (clean), inspected native-caption fallback and both scripts' resource paths, and compared narrow Home and Browse to D10. The native controls and status bar account for the documented video difference. The filter buttons wrap and remain accessible through a narrow drag and return.
- Reviewer ran QT_QPA_PLATFORM=offscreen with uv run python on probe.py and drag.py in .scratch/2026-12-14-017-review/. Dark Home, Browse and Games settled at 397/675. Offscreen mpv had no native video surface, so video geometry was assessed from Sol's native evidence. See result.txt for the color probe.

Findings:
- **R1-A** [must] src/dfsorter/theme.py:838 and src/dfsorter/clip_library.py:227 — title_styles takes the prefix from the window palette but still reads non-video mainline text from global COLORS. Browse rich titles used #EEF2F6 instead of Slate #DCE5ED. Changing only the global primary to #334455 then reapplying Dark to Lite put #334455 into live library spans. A global Light palette can therefore leave dark titles on Slate after a switch. Honor the supplied palette throughout this role and add a targeted Dark isolation regression covering rich mainline text after refresh. Preserve Full and on-video behavior.

### R2 — 2026-12-15
Verdict: fix needed
Reviewed: 8477ffb..20e4dd9 (new since R1: 491b0ce, 20e4dd9)

Checks run:
- `uv run pytest -q tests/test_lite_browse.py -k 'lite_slate_rich_title or title_keys_and_focus_save'` → 2 passed, and `tests/test_interface_mode.py::test_lite_slate_dark_isolates_windows` → 1 passed. Accepted from Execution notes at 491b0ce; only a plan commit followed.
- Reviewer read the diff of 491b0ce. `title_styles` now takes non-video mainline colour from the supplied `colors`, and on-video and Full defaults are unchanged (`colors=None` falls back to `COLORS`).
- Reviewer audited every `title_styles(` caller in `src/`. Only `clip_library.py:227` passes `colors=widget_colors(window)`. `browse.py:575` (the Lite Browse working title) passes nothing. `config_editor.py:1063` and `editing.py:1590/1597` are Full surfaces. `browse.py:516` is on-video.
- Reviewer ran an offscreen probe of the Lite Dark `browse` fixture with `uv run pytest -q -s .scratch/2026-12-15-017-review-r2/test_probe.py` (output in `result.txt`). Library span is Slate `#A1B1C0`/`#DCE5ED`, so R1-A holds. The Browse working title renders `#8A96A3` prefix and `#EEF2F6` mainline (Full Dark).

Earlier findings:
- R1-A [must] fixed (491b0ce), verified by the accepted tests above and the reviewer probe of the library span.

Findings:
- **R2-A** [must] src/dfsorter/browse.py:575: the Lite Browse working title (above the source filename) builds its rich text with `title_styles()` and no `colors`, so in Lite Dark its prefix and mainline use global Full Dark `#8A96A3`/`#EEF2F6` instead of Slate `#A1B1C0`/`#DCE5ED`. The same title in the library uses Slate, so the two surfaces disagree. R1 missed this sibling of R1-A. Expected: pass `colors=widget_colors(self)` (or the window palette) and refresh on theme change, as the library does. Add a Dark assertion on `working_title.text()` next to `test_lite_slate_rich_title_uses_window_palette_after_refresh`, covering the global-mutation case. Lite Light is unaffected, since global and window palettes match there.
- **R2-B** [note] src/dfsorter/widgets.py:761: `tag_prefix` reads the tag colour from global `COLORS`. Slate inherits `tag` from Dark, so nothing visible differs today. If Slate ever overrides `tag`, it needs the same palette parameter.

### R3 — 2026-12-15
Verdict: pass
Reviewed: 8477ffb..f39f8e3 (new since R2: a67bc43, f39f8e3)

Checks run:
- `uv run pytest -q tests/test_lite_browse.py -k "lite_slate_rich_title or working_title or title_keys_and_focus_save"` → 3 passed, 34 deselected (1 failed before the fix), plus scoped Ruff and `git diff --check`. Accepted from Execution notes at a67bc43; only a plan commit followed.
- Reviewer read a67bc43. The working title now uses `title_styles(colors=widget_colors(self.window))`. Full windows have no `theme_colors`, so `widget_colors` falls back to `COLORS` and Full output is unchanged. The on-video and Full editor callers are untouched. The new test asserts Slate prefix and mainline after the global-primary mutation.

Earlier findings:
- R2-A [must] fixed (a67bc43), verified as above. Correction to R2: `browse.py:149` hides the rich working title in Lite (the inline editor and game-code label show instead), so the leak was latent, not visible. The fix still keeps the hidden label consistent if it's ever shown.
- R2-B [note] tracked as F25.

Findings: none.
