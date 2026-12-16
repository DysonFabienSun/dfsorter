# P22 — Folder cards: collapse the grey game tail

Status: done
Base: 5c12491
Created: 2026-12-16 · Updated: 2026-12-16 · Approved: 2026-12-16

> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Leave new zh translations empty (the coordinator writes them). Set Status to `review` when every step is done.

## Goal
A capture folder with many games no longer takes a huge amount of vertical space on Home. Each folder card shows every coloured game, at most three grey games, and a toggle row that expands to show the rest.

## Context
Verified at Base `5c12491`.
- Folder cards are painted by `CaptureFolderDelegate` in `src/dfsorter/widgets.py` (D11b-Q3a, commit d9c32e9): a share bar, then one row per game via `game_rows()`, `breakdown_height()` and `_paint_breakdown()`. Used by Full and Lite Home (`window.folders`, a `QListWidget`).
- Row data comes from `FolderController.refresh_folders()` in `src/dfsorter/folder_controller.py`: each `game_details` entry has `name` (None for no game), `label`, `count`, `new`, `deleted`, `size`, `color` (a `game_palette_N` key for the library-wide top 7, else None) and `text`. Rows are sorted by count descending with "No game" last.
- Grey = `color` is None. Today all grey rows are shown, e.g. MEDAL\Clips shows 7 grey games plus No game.
- Existing counterpart: the Review Queue Games table (`session_games.py:226`) uses "+{remaining} more games" / "Show fewer".
- Design record: DFDesign `art/app-themes/dfsorter/` D11b.

## Decisions
- Q1 Which rows show when collapsed: every coloured game; the first three grey games in the existing order (largest count first); the "No game" row always, last, not counted among the three. A card with at most three grey games has no toggle.
- Q2 The toggle is one more row after the visible rows, in the row font, `accent_default` colour, left-aligned with the game names: "+{count} more games" collapsed (count = hidden games), "Show fewer" expanded, with a small chevron (down / up) after the text. Separate English sources for 1 game: "+1 more game". Same wording as the Review Queue Games table.
- Q3 Expanded shows every row in the existing order, with the toggle last (before nothing; "No game" stays immediately above it).
- Q4 The share bar always shows all games, hidden ones included.
- Q5 Clicking the toggle row toggles that folder only and does not change the list selection or current item; clicking elsewhere on the card behaves as today. Hover over the toggle uses the pointing-hand cursor. State is kept per folder id for this run only (not persisted) and survives folder list refreshes.
- Q6 Same behaviour in Full and Lite.

## Constraints
- Reuse theme tokens (`folder_row_gap` etc.) and the existing delegate; no new widget per card.
- English captions and layout of cards without overflow are unchanged.

## Steps
- [x] S1 Delegate: visible-row selection (Q1, Q3), toggle row painting and size (Q2), click handling via `editorEvent` without selection change, hover cursor, expanded state per folder id that survives `refresh_folders()` (Q5); keep the bar complete (Q4). Wrap the new strings for translation and run `pyside6-lupdate -no-obsolete` over `src/dfsorter/*.py`, leaving them empty. — check: a focused test builds a card with 3 coloured, 6 grey and a No-game row: collapsed shows 3 + 3 + No game + toggle "+3 more games", height grows after a toggle click and returns after a second click, the selection is unchanged, and a card with 3 grey games has no toggle; existing folder-card tests pass (Dark).
- [x] S2 Check: Dark captures of Home with a folder of 12 games, collapsed and expanded, in Full and Lite, plus a folder with no overflow (unchanged). — check: captures under `.scratch/2026-12-16-022-folder-overflow/`; then report with `worker_done`.

## Acceptance checks
- [x] The S1 test and the existing Home folder-card tests pass (`tests/test_ui.py` folder cases, `tests/test_interface_mode.py::test_lite_folder_card_reflow`).
- [x] Captures show at most three grey rows plus No game while collapsed, and all rows after expanding.

## Out of scope
- Changing the palette size or ranking; per-card colour ranking.

## Execution notes

Baseline: `ab31ef6`, 2026-12-16. The only change since `5c12491` was adding P22. The working tree was clean. `uv run --offline --no-sync pytest -q tests/test_ui.py::test_home_folder_count_without_a_game_dark tests/test_ui.py::test_home_capture_folder_hierarchy_and_summary tests/test_interface_mode.py::test_lite_folder_card_reflow` → 3 passed. Source inspection confirmed that all grey rows were visible and that no toggle existed.
- S1: `33605e7`. `uv run --offline --no-sync pytest -q tests/test_ui.py::test_home_folder_game_overflow_dark tests/test_ui.py::test_home_folder_count_without_a_game_dark tests/test_ui.py::test_home_capture_folder_hierarchy_and_summary tests/test_ui.py::test_home_folder_context_toggle tests/test_ui.py::test_home_folder_context_guards tests/test_ui.py::test_home_folder_new_counts_use_opening_catalogue_baseline tests/test_ui.py::test_home_removes_folder_entries_after_confirmation tests/test_ui.py::test_home_folder_label_stays_visible_when_full_text_fits tests/test_interface_mode.py::test_lite_folder_card_reflow` → 10 passed. The new test checks the pointer cursor, visible rows, height, share bar, selection, refresh and the three-grey-row boundary.
- S1 Dark check for summary and removal cases: set `PYTHONPATH` to the evidence directory and run `uv run --offline --no-sync pytest -q -p dark_window tests/test_ui.py::test_home_folder_new_counts_use_opening_catalogue_baseline tests/test_ui.py::test_home_shows_deleted_and_new_counts_separately tests/test_ui.py::test_home_removes_folder_entries_after_confirmation` → 3 passed at `33605e7`. The earlier grouped run included default-theme fixtures for the baseline count, removal and compact clip label.
- S1 localization: `uv run --offline --no-sync pyside6-lupdate -no-obsolete @sources -ts i18n/dfsorter_zh_CN.ts` with explicit `src/dfsorter/*.py` paths → 3 new sources, 1173 existing. Cleared the same-text heuristic's inferred translation and verified all three new entries are empty and unfinished.
- S2: `33605e7`. With `QT_QPA_PLATFORM=offscreen` and `QT_QPA_FONTDIR` pointing to Windows Fonts, ran `uv run --offline --no-sync python .scratch/2026-12-16-022-folder-overflow/capture.py full` and the same command with `lite`. Both produced Dark captures at 1400 × 1000. Visual inspection confirmed seven colored games, three grey games and No game when collapsed, followed by the toggle. Both expanded captures show all 12 games followed by No game and Show fewer. The script compared the smaller card pixel-for-pixel across toggle states in each mode.

Evidence in `.scratch/2026-12-16-022-folder-overflow/`
- `home-full-dark-collapsed.png`, `home-full-dark-expanded.png`, `folder-full-dark-no-overflow.png`
- `home-lite-dark-collapsed.png`, `home-lite-dark-expanded.png`, `folder-lite-dark-no-overflow.png`

Follow-ups: Coordinator to translate the three new zh-CN captions. The canonical Home spec still describes game counts as chips, which predates the existing row layout.

Blocked: None.

Summary: Full and Lite share the delegate. The collapsed card keeps the colored games, the three highest-ranked grey games and No game. The toggle preserves the current item and selection, and per-folder expansion survives refreshes. Both acceptance checks passed.

## Review

### R1 — 2026-12-16
Verdict: pass
Reviewed: ab31ef6..5518082
Checks run:
- Read the S1 diff in `src/dfsorter/widgets.py` and the new test (run by the reviewer): visible rows follow Q1 (all coloured, first three grey, No game last), the toggle row follows Q2, the bar keeps every game (Q4), the click is consumed without changing selection and expansion is keyed by folder id (Q5).
- Read the Full Dark collapsed and expanded captures (run by the reviewer): collapsed shows 7 coloured + 3 grey + No game + "+2 more games"; expanded shows all 12 + No game + "Show fewer"; the second card without overflow is unchanged.
- Focused tests (10) and the Lite captures, accepted from Execution notes at 33605e7 / d2efb7d.
- Coordinator translated the three captions in 5518082 (收起, 另有 1 个游戏, 另有 {count} 个游戏); `pyside6-lrelease` → 1176 finished, 0 unfinished; `uv run --no-sync pytest -q tests/test_ui.py::test_home_folder_game_overflow_dark tests/test_i18n.py` → 9 passed (run by the reviewer).
Findings:
- **R1-A** [note] `specs/dfsorter-specs-clean.md` still describes Home game counts as chips (worker follow-up); update the spec wording separately.

Owner, 2026-12-16: P22 accepted.
