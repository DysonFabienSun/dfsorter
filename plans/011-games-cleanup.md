# P11 — Restore orphaned games, "No game" Home counts, aligned game identity panels

Status: review
Base: 49dc47a
Created: 2026-12-12 · Approved: 2026-12-12

> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal
This plan fixes four small leftovers from P7–P10 before the release and the Lite edition (F13):
- Clips never end up attached to a game the registry doesn't know. If a YAML config is deleted, its clips keep a real, editable game that NVIDIA scans recognise.
- Home's per-folder counts use the same "No game" wording as the capture-folder dialog.
- Switching between a learned game and a game with fields on the Games page no longer shifts the inputs.
- The UI layout guide describes the capture-folder dialog as it now behaves.

Ideas covered: F17, F20 (Home remainder), F21, F19.

## Context
Verified at 49dc47a.

### F20: Home "Unknown"
- `src/dfsorter/folder_controller.py:530-533` counts `clips[clip_id]["game"] or "Unknown"` for each folder's `counts` and `new_counts`.
- `catalogue.py:596` records deleted clips as `(clip_id, clip["game"] or "Unknown")`. Those feed `window.deleted_clip_counts` (`folder_controller.py:464`, `ui.py:237`) and are matched by name at `folder_controller.py:536-538` and `:563-566`.
- Details are sorted by count descending, then name (`:555`).
- `tests/test_ui.py:3427` (in `test_home_folder_hierarchy_and_summary`, line 3353) asserts `"Unknown: 1 (1 new)"`.
- Existing rules for "No game":
  - The capture-folder dialog shows **No game** last (`folder_preview_dialog.py:378-385`).
  - Spec `specs/dfsorter-specs-clean.md:567` says to show **No game** last in the Add and Edit game counts.
  - The Home summary already says "· n without a game" (`:574`).

### F17: orphaned config games
- **Folding.** `config.Registry._add_learned` (`config.py:67-98`) folds a learned game into a YAML game by ID, name or alias. `ui.Window.load_game_registry` (`ui.py:1692-1717`) applies the folds with `Catalogue.fold_into_config` → `_fold_game` (`catalogue.py:312-333`). That stores the learned name, aliases and `nvidia_cms_id` in `game_overlays(game_id, aliases, nvidia_cms_id)` keyed by `slug(config name)`, rewrites `clips.game`, `folders.forced_game` and `folder_rules.game` to the config name (`_rewrite_game`, `:294-302`), and deletes the `games` row.
- **The gap.** The overlay does not store the config's name or code. Once the YAML is deleted:
  - clips, rules and single-game folders keep the config name, but `Registry.game(name)` is `None`;
  - Editing shows "No configured game";
  - the next NVIDIA scan's `learn_game` (`catalogue.py:198-245`) creates a separate learned game because nothing in `games` carries the label.
- The same applies to any YAML game deleted while clips reference it, with or without an overlay. P9 R1-D noted it for `folder_rules`.
- **Schema.** `games.source` is `CHECK(source IN ('nvidia','folder'))` (`catalogue.py:83-87`).
- **Identity helpers.** `game_identity.slug` and `generate_code` live in `src/dfsorter/game_identity.py`. ID rule: spec `:31`.
- **Spec.** §7 fold paragraph: `specs/dfsorter-specs-clean.md:189`.
- **Tests.** `tests/test_game_identity.py:45` and `tests/test_core.py:488` cover folding.

### F21: identity panel alignment
- Both panes call `game_identity_pane.add_identity_rows` (`game_identity_pane.py:25-30`), which adds string labels to a `QFormLayout`:
  - The fields editor's form (`config_editor.py:921-932`) has "Command example", so its label column is wider (P10 R1-D: inputs at x≈592 against ≈571).
  - The learned pane (`GameIdentityPane`, `game_identity_pane.py:33-75`) also adds muted "Source"/"Clips" rows.
- The fields editor has a secondary description line above its tabs, "Edit game fields stored in configs/games." (`config_editor.py:800-802`). The learned pane has none, so its tabs also sit higher.
- Both panes are stacked in `ConfigEditor.content` (`config_editor.py:793-797`).

### F19: layout guide
- `specs/ui-layout-guide.md:218-244` ("Add / Manage capture folder dialog") still describes only the count list and assignment modes.
- It doesn't yet describe:
  - the P9 mapping table (`folder_mapping_table.py`);
  - the live Edit composition with "n clips will change game." beside Save;
  - **No game** listed last.
- The behaviour is in the main spec's §11.2 (`specs/dfsorter-specs-clean.md:567-574`).

## Decisions
- Q1 Home label: clips without a game are counted as **No game** and listed last in Home's per-folder details, after all games regardless of count. Deleted-clip counts use the same key (owner: Q1a). It matches the dialog and spec §11.2. Internally, use `None` as the key in both `folder_controller` and the catalogue deleted list and apply the label only when building text. A game really named "Unknown" or "No game" then can't merge with the bucket.
- Q2 F17 scope: on every registry load, any game name used by `clips.game`, `folder_rules.game` or `folders.forced_game` that `Registry.game()` cannot resolve becomes a learned game row with that exact name (owner: Q2a). This applies whether or not the name came from a fold, and every registered name resolves to a registry game afterwards. Clips are not rewritten, because the name is unchanged.
- Q3 Restored identity:
  - **Overlay present.** If `slug(name)` equals an overlay's `game_id`, the new row takes that `game_id`, the overlay's aliases and `nvidia_cms_id`, and `source='nvidia'` when a CMS ID is present, otherwise `'folder'`. The overlay row is deleted in the same transaction.
  - **No overlay.** `game_id = slug(name)`, `source='folder'`, no aliases.
  - **ID collision.** If the ID is taken, append `_2`, `_3`, ….
  - **Code.** Generated with `generate_code(name, taken codes)`, where taken codes are every registry code plus every `games.code` (owner: Q3a). The original YAML code is not recoverable without a schema change. The code is renameable on the Games page.

  When the YAML returns, the existing Q15 fold re-absorbs the row by ID or alias, and the config code wins again.
- Q4 Broken configs: skip restoration for any registry load where a YAML file under `configs/games` failed to load or validate (owner: Q4a). This applies to per-file errors in `Registry.errors`, but not the "No game YAML files found" case. A half-edited YAML then can't churn games into learned rows and back. Restoration runs on the next clean load.
- Q5 Transaction: restoration runs inside `load_game_registry`'s existing `BEGIN IMMEDIATE` transaction, after folds, and is followed by a registry rebuild, exactly like folds (owner: Q5a). It goes in a new `Catalogue.restore_orphan_games(registry, *, database)`, which returns the restored names.
- Q6 Identity panel alignment: both identity forms share one label column width. It is the widest rendered label among "Canonical name", "Display code", "Command example", "Game aliases", "Source" and "Clips", measured with the label's own font metrics (`QFontMetrics.horizontalAdvance`, not layout size hints). Apply it as a minimum width on `QLabel` objects created by `add_identity_rows` and on the Source/Clips labels (owner: Q6a).
- Q7 Learned-pane description: the learned pane gets a secondary description line above its tabs, styled like the fields editor's, reading "Game identity stored in the catalogue." The tabs then start at the same y in both panes (owner: Q7a). It is impersonal and parallels "Edit game fields stored in configs/games."

## Constraints
- Never touch the owner's live `data/dfsorter.db`. Any real-data probe copies it to `.scratch/2026-12-12-011-games-cleanup/` first.
- No catalogue schema or version change: still v12.
- YAML files are never written by restoration or folding.
- Don't change `configs/games/` or `configs/shipped/`.
- Clip games are never cleared. Restoration only inserts `games` rows and deletes the overlays it consumed.
- Label text, fonts and roles come from `theme.role`. No local stylesheets or hard-coded font sizes.
- Minimal tests per AGENTS.md: Dark-only selections for theme-parametrized UI tests, and no full-suite run.

## Steps
- [x] S1 F20: In `folder_controller.py` and `catalogue.py:596`, key games as `None` when unset, render `None` as "No game", and sort it after all games in `game_details`, including the deleted-only entries. Update `tests/test_ui.py:3427` to `"No game: 1 (1 new)"`. Add one assertion where a folder holds two games plus game-less clips, so No game comes last even when it has the highest count. Update the spec sentence near `specs/dfsorter-specs-clean.md:460`/`:574` to say Home counts use No game, listed last. — check: `uv run pytest -q tests/test_ui.py -k "home_folder_hierarchy_and_summary"` (Dark case only if parametrized) → pass.
- [x] S2 F17 core: add `Catalogue.restore_orphan_games(registry, *, database)` per Q2/Q3, plus tests in `tests/test_game_identity.py`. The tests need a copy of `configs`-style YAML in `tmp_path`. Cover:
  - a learned game folded into a YAML, then the YAML deleted: one `games` row with the original overlay aliases and CMS ID, the overlay is gone, clips are unchanged, and `Registry.game(name)` resolves;
  - a rule-only orphan and a forced-game-only orphan each restore;
  - a subsequent `learn_game` with the old NVIDIA label matches the restored row and creates no second row;
  - putting the YAML back re-folds the row, and the config code wins;
  - an ID collision gets `_2`.
  — check: `uv run pytest -q tests/test_game_identity.py` → pass.
- [x] S3 F17 wiring: call it from `ui.Window.load_game_registry` after the folds, in the same transaction, then rebuild the registry. Skip it under Q4. Add a sentence to spec §7 after `:189` describing restoration and the Q4 skip. — check: `uv run pytest -q tests/test_game_identity.py tests/test_core.py -k "fold or orphan or merge_game"` → pass; plus one new test that a YAML with a syntax error suppresses restoration for that load.
- [x] S4 F21/Q6–Q7: implement the shared label width in `game_identity_pane.py` and the learned-pane description. — check: a new offscreen Dark test in `tests/test_config_editor.py` selects a learned game and then a game with fields on the Games page. It asserts:
  - the `name` input's x-position relative to the pane is equal (±1 px);
  - the tab bar's y-position is equal (±1 px).
  Capture both panes to `.scratch/2026-12-12-011-games-cleanup/identity-{learned,fields}-dark.png`.
- [x] S5 F19: in `specs/ui-layout-guide.md`'s "Add / Manage capture folder dialog", describe:
  - the mapping table: placement, row content, the game selector items as in spec §11.2, and the New game sub-dialog;
  - the live Edit composition and the "n clips will change game." line beside Save;
  - **No game** listed last.

  Replace "Unclassified count" with the current No game wording. Keep the layout guide to layout and visual rules, and point to spec §11.2 for behaviour. Update `plans/README.md` Ideas: F17, F19, F21 → P11, and F20 resolved. — check: diff review only.


## Acceptance checks
- [x] `uv run pytest -q tests/test_ui.py -k "home_folder_hierarchy_and_summary"` → pass. Home details read `… No game: n` with No game last.
- [x] `uv run pytest -q tests/test_game_identity.py` → pass, including the S2 cases.
- [x] `uv run pytest -q tests/test_core.py -k "fold or orphan or merge_game or v11 or v12"` → pass.
- [x] `uv run pytest -q tests/test_config_editor.py -k "identity and dark"` → pass. The input x and tab y match between panes.
- [x] Games page, Dark, one learned game and one game with fields: `.scratch/2026-12-12-011-games-cleanup/identity-learned-dark.png` and `identity-fields-dark.png`. Inputs and tabs line up, and the description lines use the same secondary style (`specs/ui-layout-guide.md`, Config/Games page).
- [x] Real-data probe, read-only, on a copy of `data/dfsorter.db`: load the registry with the owner's current `configs/games` and record how many names restoration would create. 0 is expected if no orphan exists. Then confirm the live DB hash is unchanged.
- [x] `git grep -n '"Unknown"' src/dfsorter/folder_controller.py src/dfsorter/catalogue.py` → no matches.

## Out of scope
- Storing YAML codes in the catalogue (a v13 schema change) to restore the exact original code.
- Home's "Unclassified" assignment-mode wording and the "without a game" summary.
- F13 Lite, F6 config_editor split, F4 suite profiling, and the release itself.

## Execution notes

Baseline: `4b5eb1d`, 2026-12-12. Worktree clean; only plan documents changed since `49dc47a`. Home hierarchy: 1 passed, 392 deselected with the old Unknown label. Game identity: 18 passed. Core fold/orphan/merge_game/v11/v12: 15 passed, 123 deselected. The Unknown grep returned three matches. The new restoration and alignment cases did not exist.

- S1: 8adb8c2. Home hierarchy in Dark: 1 passed, 392 deselected. Diff check passed.

- S2: 79cf2d1. Game identity: 20 passed.

- S3: 44fd910. Game identity and core fold/orphan/merge_game: 19 passed, 140 deselected, including the broken-YAML and empty-directory regression.

- S4 pre-change check: the new Dark regression failed on a 21 px name-input offset (learned 108 px, fields 129 px).

- S4: 55d5260. Dark identity alignment: 1 passed, 83 deselected. Both panes at input x=129 px and tab y=22 px with matching secondary description typography.

- S5: `b058190`. Reviewed the guide against the dialog and main spec §11.2. `git diff --check` passed.

Acceptance at `b058190`:

- `uv run pytest -q tests/test_ui.py -k "home_folder_hierarchy_and_summary"` → 1 passed, 392 deselected in Dark.
- `uv run pytest -q tests/test_game_identity.py` → 21 passed.
- `uv run pytest -q tests/test_core.py -k "fold or orphan or merge_game or v11 or v12"` → 15 passed, 123 deselected.
- `uv run pytest -q -s -p identity_evidence tests/test_config_editor.py -k "identity and dark"` with the scratch folder on `PYTHONPATH` → 1 passed, 83 deselected. Both panes measured x=129 px and y=22 px relative to the pane. Both descriptions used the secondary role and 12 px Segoe UI.
- Read-only probe with current `configs/games`: `uv run python .scratch/2026-12-12-011-games-cleanup/probe_registry.py .scratch/2026-12-12-011-games-cleanup/dfsorter-probe.db` → schema v12, 12 registry games, 0 YAML file errors, 0 names to restore. The probe opened the scratch database read-only and ran registry loading on an in-memory clone. Both live and scratch SHA-256 stayed `02DCEFDEE5F173BB98F0FC05223834E5E552ED1722EC951FF0F5B1C8546E7177`.
- `git grep -n '"Unknown"' -- src/dfsorter/folder_controller.py src/dfsorter/catalogue.py` → no matches.

Evidence: `.scratch/2026-12-12-011-games-cleanup/identity-learned-dark.png`, `.scratch/2026-12-12-011-games-cleanup/identity-fields-dark.png`, and `.scratch/2026-12-12-011-games-cleanup/probe-registry.txt`.

Follow-ups: None.

Blocked: None.

Summary: Home folder counts place No game last. Registry loading restores unresolved catalogue names as learned games, preserves folded aliases and NVIDIA identity, and defers restoration when game YAML is invalid. Both identity panes align in Dark. The layout guide now covers the mapping table and live Edit composition.

## Review

### R1 — 2026-12-12
Verdict: pass
Reviewed: 49dc47a..d141d02
Checks run:
- Diff reviewed for S1–S5 against Q1–Q7. It matches:
  - `None` key with "No game" last, including deleted-only entries;
  - `restore_orphan_games` per Q2/Q3, overlay consumed in the same transaction;
  - Q4 via `Registry.has_file_errors`, set only by per-file failures, not by an empty directory;
  - shared label width measured with font metrics;
  - the learned-pane description.
  No schema change; YAML is never written. (reviewer)
- `git grep -n '"Unknown"' -- src/dfsorter/folder_controller.py src/dfsorter/catalogue.py` → no matches (reviewer).
- Screenshots `.scratch/2026-12-12-011-games-cleanup/identity-{learned,fields}-dark.png`, inspected by the reviewer:
  - description, tab bar and inputs line up (inputs x≈592 in both);
  - both descriptions use the same secondary style;
  - the muted Source/Clips labels sit in the same column.
- Home Dark 1 passed; game identity 21 passed; core fold/orphan/merge_game/v11/v12 15 passed; identity Dark 1 passed. Accepted from Execution notes at b058190; only plan-file commits follow.
- Read-only probe: 0 names to restore, and the live DB SHA-256 was unchanged. Accepted from Execution notes.
Findings:
- **R1-A** [note] Renaming a YAML game's canonical name in the editor does not rewrite `clips.game`. This was true before P11; such clips showed "No configured game". The old name now becomes a restored learned game with a generated code, unless it was kept as an alias. Games → Merge into… recovers it. A later plan could rewrite clips, rules and forced games on a YAML rename, or keep the old name as an alias automatically.
- **R1-B** [note] The labels in `add_identity_rows` are measured once at construction, so a later application font change would not resize them. This is acceptable while theme changes keep font metrics.
