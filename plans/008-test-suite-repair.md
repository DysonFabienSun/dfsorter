# P8 — Repair the failing offscreen tests and harden Windows file replacement
<!-- File plans/008-test-suite-repair.md; ID P8. IDs: DFDesign standards/ids.md. -->

Status: in progress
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
- [ ] S3 Group B: update the ten stale tests to current behaviour. Long-code: expect `0 fields`. Freeform: use the current `-- mainline -- description` syntax per spec §13.3. Legacy path-case: delete only the two stale trailing lines. Settings tabs: `['General', 'Appearance', 'Video']`. Browse mock: match the current call signature. Clip-card title: locate the widget the current UI uses. — check: those IDs → all pass.
- [ ] S4 Group C: apply Q2 to each of the 17 tests (delete, keep and update to the rule, or fix the UI), recording the justification per test — check: the kept group C IDs → all pass. Deleted ones no longer collect (`uv run pytest --collect-only -q` shows them absent).
- [ ] S5 Group D: diagnose and resolve each of the 7 per Q3, including the run-order isolation. Record the diagnosis per test — check: those IDs → pass or strict-xfail with an `F` reference; `test_nvidia_hdr_override_settings_persist_refresh_and_explain` passes both alone and when run right after `tests/test_ui.py -k "playback_preferences or browse_form"` (or whichever predecessor S5 identifies as leaking state; name it).
- [ ] S6 Group E: mark the font test `desktop` — check: offscreen it is reported as skipped; `uv run pytest --desktop -m desktop -q tests/test_ui.py::test_checklist_symbols_use_font_with_glyph_coverage` → 1 passed (if a native window can't open in the executor's environment, record that instead).
- [ ] S7 Bookkeeping in `plans/README.md`: mark F16 → P8. Note in F2, F8 and F9 how each was resolved (deleted pin, fixed, or new F). Add any new F items from Q3.

## Acceptance checks
- [ ] In pwsh: `$collected = uv run pytest --collect-only -q | Where-Object { $_ -match '::' }; $ids = Get-Content .scratch/2026-12-11-f16/failing.txt | Where-Object { $_ -in $collected }; uv run pytest -q -p no:cacheprovider @ids tests/test_file_ops.py` → 0 failed. Record the passed, skipped and xfailed counts.
- [ ] `uv run pytest --collect-only -q` → total is Base's 1,054 minus the deleted tests plus the new ones, with the arithmetic shown in Execution notes.
- [ ] `git diff 22f1935..HEAD --stat -- tests` touches only files containing the 38 IDs, `tests/test_file_ops.py`, and any shared helper recorded under Q8.
- [ ] Execution notes have one line per group C and D test: its outcome (deleted, updated, UI fixed, bug fixed, or xfail F<N>) and the justification.
- [ ] Reviewer check: `uv run pytest -q tests/test_config_editor.py -k "external_edit_resets_only_changed_game_undo_history or legacy_comma_aliases_split_on_structured_save"` → all pass.

## Out of scope
- Full offscreen suite runs (Q5b) and suite speed (F4).
- `release_update.py` replacements.
- F15 (manual-folder game mapping), which becomes the next plan.
- Restyling not required by a guide rule under Q2.

## Execution notes

Baseline: `02b236e`, 2026-12-11, clean working tree. Collection: 1,054. The 38-ID rerun at `02b236e` recorded 37 failed and 1 passed (NVIDIA settings). See `.scratch/2026-12-11-008/baseline.txt`. The authoritative 38-ID inventory contains 9 Group B and 19 Group C cases; the group totals in the plan prose differ.

- S1: `fbdec9d`, two named cases passed.
- S2: `3e440f1`, `uv run pytest -q tests/test_file_ops.py` → 4 passed. The failure cleanup check exercises GameFile, which owns its temporary file.

## Review
