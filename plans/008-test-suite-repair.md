# P8 — Repair the failing offscreen tests and harden Windows file replacement
<!-- File plans/008-test-suite-repair.md; ID P8. IDs: DFDesign standards/ids.md. -->

Status: done
Base: 22f1935
Created: 2026-12-11 · Approved: 2026-12-11

> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal
Every currently failing offscreen test is accounted for. Each one is either updated to match the intended behaviour, deleted because it pins arbitrary numbers, marked desktop-only, or turned into a fixed bug. Saving a game-fields YAML and publishing a project export no longer fail when Windows briefly refuses a file replace, for example while antivirus scans a freshly written file. No Defender exception is needed.

## Context
Verified at Base `22f1935`.

- **Inventory:** `.scratch/2026-12-11-f16/inventory.md` (planner, 2026-12-11). The full offscreen run found 38 distinct failing tests and 30 skips. The same 38 were re-run at HEAD and at `26d8fee` (pre-P7). Raw output: `.scratch/2026-12-11-f16/full-suite-part1.txt`, `remaining-run.txt`, `head-failing.txt`, `base-failing.txt`, and the ID list `failing.txt`. Groups:
  - **A. P7 regressions (2):**
    - `test_core.py::test_game_alias_whitespace_matching_and_collisions`: `config.Registry._load` raises `Duplicate game ID` (`config.py:234`) before `Game alias already used by another game` (`:236`).
    - `test_portable_release.py::test_live_build_rejects_missing_checkout`: the test expects the pre-Q19 "game configs" text.
  - **B. Stale expectations (10):**
    - the three `test_long_game_code_survives_creation_editing_and_reload` cases (new games have 0 fields since `912c26e`);
    - `test_freeform_and_quoted_boundaries` (description syntax, `parsing.py:99`);
    - `test_legacy_path_case_migration` (its last two lines expect a missing empty clip to survive a rescan);
    - `test_compact_controls_no_pane_and_auto_add` and `test_playback_preferences_persist` (Settings now has a Video tab);
    - `test_browse_is_hidden_before_player_cleanup` (mock signature vs `ui.py:861`);
    - `test_clip_card_title_sizes_are_shared_with_export` (StopIteration finding a widget).
  - **C. Pixel, geometry and colour pins (17):** listed in the inventory. They include F2 (Config sidebar surfaces, Editing header inset), F8 (heading icon centerline) and F9 (history icon tint).
  - **D. Behaviour failures (7):** `test_export_folder_structure_defaults_and_pointer_states`, `test_clip_list_positions_only_on_first_page_open[Export]`, `test_editing_tips_rotate_on_pane_return_but_not_clip_change`, `test_filter_button_labels_follow_selected_options`, `test_folder_preview_handles_empty_games_and_long_results`, `test_home_and_session_cards_show_compact_time_without_rebuilding` (F2), and `test_nvidia_hdr_override_settings_persist_refresh_and_explain` (fails in a full run and at Base; passes alone at HEAD, so it depends on run order).
  - **E. Environment (1):** `test_checklist_symbols_use_font_with_glyph_coverage` (offscreen resolves `sans-serif`, not `Segoe UI Symbol`).
- **Windows replace.** `config_store.GameFile.save` writes a temp file and then `os.replace(temporary, self.path)` (`config_store.py:141`). Project export publishes with `temporary.rename(target)` on Windows (`output.py:299`), treating `FileExistsError` as a name collision. Neither retries `PermissionError`. During P7, `test_external_edit_resets_only_changed_game_undo_history[manual|hidden]` and `test_legacy_comma_aliases_split_on_structured_save` hit "access denied" at this replace intermittently. `release_update.py:256-269` also uses `os.replace` but is out of scope.
- **Desktop marker.** `tests/conftest.py` skips `desktop`-marked tests offscreen (`pytest_collection_modifyitems`); AGENTS.md runs them with `uv run pytest --desktop -m desktop`.
- **Rubric for layout judgements:** `specs/ui-layout-guide.md`, plus `specs/dfsorter-specs-clean.md` §20.

## Decisions
- Q1 Inventory: done by the planner with one full offscreen run (owner: Q1a). It's the input to this plan; the executor does not repeat the full run.
- Q2 Pixel, geometry and colour tests (group C) (owner: Q2a):
  - **Delete** a test whose failing assertion pins an absolute pixel count, size or sampled colour that no rule in `ui-layout-guide.md` or spec §20 requires.
  - **Keep** a test that asserts a relation the guide requires (counterpart alignment, equal sizes or typography between counterparts, insets the guide names). If the current UI breaks that rule, fix the UI with shared theme or widget helpers. If the rule changed deliberately, update the test to the rule, not to whatever number the UI now produces.
  - If one test function mixes both kinds, keep the relational assertions and delete only the absolute pins.
  - For each group C test, record in Execution notes which guide rule (section or quote) justified keeping it, or "no rule" for a deletion.
- Q3 Behaviour failures (group D) (owner: Q3a): diagnose each one.
  - A stale test is updated to the current specified behaviour, citing the spec section.
  - A real bug whose fix is about 30 changed source lines or fewer is fixed in this plan, with the test as its check.
  - A larger bug is recorded as a new `F` item in `plans/README.md`, and the test gets `@pytest.mark.xfail(strict=True, reason="F<N>: <one line>")`.
  - The run-order failure (`test_nvidia_hdr_override…`): find the shared state that leaks between tests and isolate it in the test or a fixture. Don't add retries or ordering marks.
- Q4 Font test (group E): mark `test_checklist_symbols_use_font_with_glyph_coverage` with `@pytest.mark.desktop` (owner: Q4a). It is not deleted.
- Q5 Done criterion: the 38 IDs in `.scratch/2026-12-11-f16/failing.txt` plus the new tests, run together, give 0 failed. Deleted tests are absent, desktop-marked ones are skipped, and `xfail` ones xfail. No full-suite run (owner: Q5b).
- Q6 Group A fixes (planner):
  - In `Registry._load`, check alias collisions before the game-ID collision, so a config that collides on both reports `Game alias already used by another game`. The test is unchanged.
  - Update the live-build test's expected text to "game fields" (P7-Q19). The product text is unchanged.
- Q7 Windows replace retry (planner, from the owner's instruction "just try to avoid that happening"):
  - Add `src/dfsorter/file_ops.py` with `replace_with_retry(source, target, *, attempts=10, delay=0.1, operation=os.replace)`. It retries only `PermissionError`, sleeping `delay` seconds between attempts (about 1 s total), then re-raises the last error.
  - Use it in `GameFile.save` instead of `os.replace`.
  - In `output.py`'s Windows publish path, wrap `temporary.rename(target)` the same way (`operation=lambda source, target: Path(source).rename(target)`). `FileExistsError` still means the next suffix, immediately and without retry.
  - Existing cleanup (temp-file deletion, `on_abort`) still runs when every attempt fails. Each retry is logged at debug level. No UI change.
- Q8 Other test edits: no test outside the 38 IDs and the new tests is modified, except helpers they share. If a shared helper changes, record which other tests use it.

## Constraints
- Do not modify `configs/games/*.yaml` or `configs/shipped/*.yaml`.
- Product behaviour changes only where Q3 (small real bugs), Q6 (check order) or Q7 (retry) allow. No UI restyling beyond what Q2 requires for a guide rule.
- Deleting a test removes the whole function, or only its parametrisation if just some cases are pins. Never comment tests out or wrap assertions in `if`.
- No retries, sleeps or ordering marks added to tests to make them pass.
- Run tests offscreen in Dark only where a test is theme-parametrised (AGENTS.md), except when the Q5 check includes Light IDs from `failing.txt`.

## Steps
- [x] S1 Group A: reorder the alias/ID checks in `config.Registry._load`; update the live-build test text — check: `uv run pytest -q tests/test_core.py::test_game_alias_whitespace_matching_and_collisions tests/test_portable_release.py::test_live_build_rejects_missing_checkout` → 2 passed.
- [x] S2 Q7: add `file_ops.replace_with_retry` and use it in `config_store.py` and `output.py`. Add tests in new `tests/test_file_ops.py`:
  - two `PermissionError`s then success → target replaced, temp file gone;
  - always `PermissionError` → raises, original target unchanged, temp file gone;
  - `GameFile.save` with a monkeypatched `os.replace` failing twice → the save succeeds;
  - the export publish path with `FileExistsError` → next suffix and no sleep.
  — check: `uv run pytest -q tests/test_file_ops.py` → all pass.
- [x] S3 Group B: update the ten stale tests to current behaviour. Long-code: expect `0 fields`. Freeform: use the current `-- mainline -- description` syntax per spec §13.3. Legacy path-case: delete only the two stale trailing lines. Settings tabs: `['General', 'Appearance', 'Video']`. Browse mock: match the current call signature. Clip-card title: locate the widget the current UI uses. — check: those IDs → all pass.
- [x] S4 Group C: apply Q2 to each of the 17 tests (delete, keep and update to the rule, or fix the UI), recording the justification per test — check: the kept group C IDs → all pass. Deleted ones no longer collect (`uv run pytest --collect-only -q` shows them absent).
- [x] S5 Group D: diagnose and resolve each of the 7 per Q3, including the run-order isolation. Record the diagnosis per test — check: those IDs → pass or strict-xfail with an `F` reference; `test_nvidia_hdr_override_settings_persist_refresh_and_explain` passes both alone and when run right after `tests/test_ui.py -k "playback_preferences or browse_form"` (or whichever predecessor S5 identifies as leaking state; name it).
- [x] S6 Group E: mark the font test `desktop` — check: offscreen it is reported as skipped; `uv run pytest --desktop -m desktop -q tests/test_ui.py::test_checklist_symbols_use_font_with_glyph_coverage` → 1 passed (if a native window can't open in the executor's environment, record that instead).
- [x] S7 Bookkeeping in `plans/README.md`: mark F16 → P8. Note in F2, F8 and F9 how each was resolved (deleted pin, fixed, or new F). Add any new F items from Q3.

## Acceptance checks
- [x] In pwsh: `$collected = uv run pytest --collect-only -q | Where-Object { $_ -match '::' }; $ids = Get-Content .scratch/2026-12-11-f16/failing.txt | Where-Object { $_ -in $collected }; uv run pytest -q -p no:cacheprovider @ids tests/test_file_ops.py` → 0 failed. Record the passed, skipped and xfailed counts.
- [x] `uv run pytest --collect-only -q` → total is Base's 1,054 minus the deleted tests plus the new ones, with the arithmetic shown in Execution notes.
- [x] `git diff 22f1935..HEAD --stat -- tests` touches only files containing the 38 IDs, `tests/test_file_ops.py`, and any shared helper recorded under Q8.
- [x] Execution notes have one line per group C and D test: its outcome (deleted, updated, UI fixed, bug fixed, or xfail F<N>) and the justification.
- [x] Reviewer check: `uv run pytest -q tests/test_config_editor.py -k "external_edit_resets_only_changed_game_undo_history or legacy_comma_aliases_split_on_structured_save"` → all pass.

## Out of scope
- Full offscreen suite runs (Q5b) and suite speed (F4).
- `release_update.py` replacements.
- F15 (manual-folder game mapping), which becomes the next plan.
- Restyling not required by a guide rule under Q2.

## Execution notes

Baseline: `02b236e`, 2026-12-11, clean working tree. Collection: 1,054. The 38-ID rerun at `02b236e` recorded 37 failed and 1 passed (NVIDIA settings). See `.scratch/2026-12-11-008/baseline.txt`. The authoritative 38-ID inventory contains 9 Group B and 19 Group C cases; the group totals in the plan prose differ.

- S1: `fbdec9d`, two named cases passed.
- S2: `3e440f1`, `uv run pytest -q tests/test_file_ops.py` → 4 passed. The failure cleanup check exercises GameFile, which owns its temporary file.

- S3: `4635728`, all nine named cases passed in the initial run and two focused reruns. The current UI uses the shared clip list for all five pages. Refreshing references followed by refreshing the list populates the current Home page before the typography assertions. Settings General also includes Updates (§9.2).
- S4: the 14 Dark/default cases passed across the initial run and the export-dialog rerun. Five explicit Light IDs await the acceptance run.
  - `test_export_dialog_live_filename_examples_and_compact_fields[dark]`: UI fixed. Guide §6 requires filename fields to wrap without clipping. The two wrapping widgets now propagate their height-for-width size policy.
  - `test_export_dialog_live_filename_examples_and_compact_fields[light]`: same UI fix and §6 rule.
  - `test_export_label_setting_and_shared_pane_width`: kept. Guide §§3 and 6 require retaining the shared width when navigating or opening the dates drawer. Correct Windows font metrics restored this result.
  - `test_export_sidebar_preserves_editing_minimum_width`: kept. Guide §6 requires Export's minimum width to fit Editing's. Correct Windows font metrics restored this result.
  - `test_browse_form_alignment_and_title_style`: UI fixed. Guide §6 and spec §10.1 require aligned controls and retain the 140 px selector. Two pixels of existing right padding now go to the label in normal and focused states.
  - `test_config_heading_matches_workspace_sections_in_dark_mode`: kept. Guide §6 requires alignment to Home/Session workspace headings. The apparent horizontal shift came from font fallback changing the splitter widths.
  - `test_config_sidebar_uses_continuous_surfaces[dark]`: updated. Guide §3 puts the first row flush against the continuous sidebar and permits an accent at its left edge. Geometry now checks the flush top and sides while the background samples remain.
  - `test_config_sidebar_uses_continuous_surfaces[light]`: same test update and §3 rule.
  - `test_editing_header_uses_compact_left_inset`: updated. Guide §3 requires 14 px and equal visible top/left insets. Measure the painted title's top and vertical alignment instead of the old 12 px widget offsets.
  - `test_editing_session_counts_and_list_height`: updated. Guide §3 requires the 14 px Editing header and 8 px progress inset. Measure the footer contents edge directly.
  - `test_facelift_heading_icons_share_title_centerline[dark]`: kept. Guide §2 requires the painted heading center to align with the icon. Correct Windows font metrics restore this result.
  - `test_facelift_heading_icons_share_title_centerline[light]`: same test and §2 rule.
  - `test_library_hover_covers_owned_separator[dark]`: updated setup. Guide §3 requires hover paint at both boundaries and suppression of the next separator. Populate the current Home list before sending pointer events to its rows.
  - `test_library_hover_covers_owned_separator[light]`: same setup and §3 rule.
  - `test_library_selection_reaches_both_row_boundaries[dark]`: updated. Guide §3 requires full selection boundaries and permits rows to grow with font metrics. Keep row minimums and the Export extra-line relation, and use the current Editing inset and Export entry.
  - `test_library_selection_reaches_both_row_boundaries[light]`: same test update and §3 rules.
  - `test_session_overview_scrolls_above_pinned_setup`: kept. Guide §4 requires the overview to occupy the available column and scroll above a pinned setup area. Correct Windows font metrics let the overview fit the viewport.
  - `test_session_pane_top_rows_preserve_heading_and_toolbar_insets`: kept. Guide §4 requires the Home and Session headings to align and the Session heading to sit 4 px above search. Correct Windows font metrics restored this result.
  - `test_history_controls_availability`: updated. Guide §§2–3 require theme-consistent normal and disabled utility styles. Apply Dark explicitly before measuring icon tints.
- Q8 shared helper: `tests/conftest.py::pytest_configure` now supplies the installed Windows font directory when the Windows offscreen test process has no `QT_QPA_FONTDIR` override. This runs for all pytest modules, and only Windows offscreen Qt consumers use the font setting. Native desktop and other platforms bypass the change. The layout probe measured 182 px for Browse's label without a resolved font and 87 px with Segoe UI. It also reproduced false width failures in the shared splitter and Session overview.
Evidence: `.scratch/2026-12-11-008/layout_probe.py`, `.scratch/2026-12-11-008/with-windows-fonts.txt`, `.scratch/2026-12-11-008/export_layout_probe.py`, and `.scratch/2026-12-11-008/export-fields-dark-narrow.png`.

- S4 commit: `6f3a306`.
- S5 checks: six cases passed together, then the isolated export folder-structure check passed after correcting the modal focus setup. NVIDIA passed alone and after `test_playback_preferences_persist` and `test_browse_form_alignment_and_title_style` (3 passed).
  - `test_export_folder_structure_defaults_and_pointer_states`: updated offscreen setup. Open the dialog modally and verify its focused child and the pressed state. Qt's offscreen platform can keep application activation on the parent while the dialog records the correct focused child. Guide §6 still governs the segmented states and default.
  - `test_clip_list_positions_only_on_first_page_open[Export]`: updated stale tracker assertion. Spec §§9.5 and 16 give Export project/view restoration. The test retains visible first-row placement, selection without scroll jumps, and refresh without repositioning.
  - `test_editing_tips_rotate_on_pane_return_but_not_clip_change`: updated fixture to change to a distinct Session clip. With Windows fonts, the checklist leaves room to paint the tip. The timer, clip-switch and page-return assertions verify spec §13.3.
  - `test_filter_button_labels_follow_selected_options`: updated stale expectations. Specs §§9.5 and 10.1 give Browse an independent project filter. The test now exercises returning to both scopes with different selections.
  - `test_folder_preview_handles_empty_games_and_long_results`: checked in explicit Dark mode. The long path shows the final folder name with Windows fonts as required by guide §2. Without fonts, even the basename exceeded the path widget.
  - `test_home_and_session_cards_show_compact_time_without_rebuilding`: updated fixture. The current Home page does not refresh solely when reentered after `refresh_references()` has updated the catalogue stamp. Refresh the list explicitly after direct fixture writes, then verify spec §9.5's in-place relative-time updates.
  - `test_nvidia_hdr_override_settings_persist_refresh_and_explain`: isolated a pending preload timer. Opening Settings can dispatch the timer armed by `set_theme`, clearing the synthetic non-catalogued source. The probe verified an armed timer, Limited before the callback, then metadata with no loaded clip after it. No predecessor was found mutating the source. The timing failure reproduced in the font-enabled combined run.
Additional evidence: `.scratch/2026-12-11-008/hdr_preload_probe.py`.

- S5 commit: `a3dda83`.
- S6 checks: `uv run pytest -q tests/test_ui.py::test_checklist_symbols_use_font_with_glyph_coverage` → 1 skipped. `uv run pytest --desktop -m desktop -q tests/test_ui.py::test_checklist_symbols_use_font_with_glyph_coverage` → 1 passed.

- S6 commit: `b2d4bce`.

- S7: `5efaf43`. F16 points to P8. F2, F8 and F9 record their dispositions.

Acceptance at `5efaf43`, 2026-12-11
- `uv run pytest -q -p no:cacheprovider @ids tests/test_file_ops.py`, using the plan's collection-filtered list of 38 IDs, returned 41 passed, 1 skipped (desktop glyph test), 0 xfailed and 0 failed in 112.02 s. It included all five Light IDs. Transcript: `.scratch/2026-12-11-008/acceptance.txt`.
- `uv run pytest --collect-only -q` returned 1,058 collected (1,054 at baseline − 0 deleted + 4 new). All 19 Group C cases retained at least one applicable guide rule.
- `git diff 22f1935..HEAD --stat -- tests` listed the five inventoried test files, the new `tests/test_file_ops.py`, and the Windows offscreen setup in the shared `tests/conftest.py`.
- Execution notes contain 26 individual case entries across Groups C and D.
- `uv run pytest -q tests/test_config_editor.py -k "external_edit_resets_only_changed_game_undo_history or legacy_comma_aliases_split_on_structured_save"` returned 4 passed, 79 deselected in 26.20 s.
- `git diff --check` and the diff check from Base passed. No configuration YAML changes.

Follow-ups: F15 remains tracked for the next plan. No new items.
Blocked: none.
Summary: Alias collisions take precedence over game-ID collisions. Game saves and Windows export publication retry transient permission errors and preserve caller cleanup and export collision handling. Group C preserves guide-based UI coverage, adds usable Windows fonts to offscreen runs, and fixes narrow Export field wrapping and Browse label clipping. Group D aligns test setup with current behavior and isolates a pending preload timer from the HDR test. The full suite was not run, per Q1 and Q5.

## Review

### R1 — 2026-12-11
Verdict: pass
Reviewed: 02b236e..2763542
Checks run:
- `uv run pytest -q tests/test_file_ops.py tests/test_core.py::test_game_alias_whitespace_matching_and_collisions tests/test_core.py::test_freeform_and_quoted_boundaries` → 6 passed (reviewer, 2763542).
- `uv run pytest -q tests/test_scanning.py tests/test_folder_assignment.py tests/test_game_identity.py tests/test_nvidia.py` → 55 passed (reviewer, 2763542). These are the non-UI neighbours of the `config.py` check-order change.
- Wider check of the suite-wide font change in `tests/conftest.py`, scoped down at the owner's request instead of a full run: `uv run pytest -q -k "(align or width or inset or layout or size or font or height or centerline or elid or wrap or clip_card or heading or title) and not light" tests` → 83 passed, 8 skipped (desktop), 0 failed in 109 s (reviewer, 2763542; `.scratch/2026-12-11-008-review/layout-sample.txt`).
- The 38-ID acceptance gave 41 passed, 1 skipped, 0 failed, with 1,058 collected. The four YAML-save regressions passed 4 of 4. Both accepted from Execution notes at 5efaf43; only plan files changed afterwards.
- Diff review: `file_ops.replace_with_retry` makes 10 attempts, retries only `PermissionError`, and re-raises on the last attempt. `GameFile.save` keeps its temp-file cleanup. The export publish path still treats `FileExistsError` as the next suffix without retrying. `config.py` only reorders the alias and ID checks. The UI fixes (height-for-width on the Export field rows, 2 px of Browse share-mode padding) are small and use shared theme rules.
Findings:
- **R1-A** [note] The suite-wide offscreen font change (`QT_QPA_FONTDIR`) was verified on 91 layout- and font-sensitive Dark tests, not the full suite (owner: lighter variant). Any other test affected by real font metrics shows up in the next full run. Record this with F4.
- **R1-B** [note] `test_freeform_and_quoted_boundaries` now asserts `-- R3 -- Player moment` → mainline `R3`, so the old rating-plus-description case is no longer covered. Consider also asserting that the old form `R3 -- Player's moment` raises the spec §13.3 error.
- **R1-C** [note] No tests were deleted. Every group C test turned out to have a layout-guide rule, and the missing Windows fonts in offscreen runs were the main root cause. This contradicts the plan's premise that most were stale pins.

Owner accepted on 2026-12-11.
