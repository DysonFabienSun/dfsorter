# P9 — Map subfolders of manual capture folders to games
<!-- File plans/009-folder-game-mapping.md; ID P9. IDs: DFDesign standards/ids.md. -->

Status: done
Base: 0de4f69
Created: 2026-12-11 · Approved: 2026-12-11

> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal
When adding or editing a manually added capture folder, the dialog lists its game folders. Each one can be pointed at an existing game, a new game, or no game. The choice is saved with the capture folder and used by every later scan. A recorder-agnostic nested layout like `MEDAL\Clips\<Game>` then gets complete, correct games without YAML and without recorder-specific code. Junk folders such as `temp` or `Screen Recording` can be set to no game. Home shows when a folder still has clips without a game.

## Context
Verified at Base `0de4f69`.

- **Dialog.** `folder_preview_dialog.FolderPreviewDialog` (`src/dfsorter/folder_preview_dialog.py:139`, 356-line module) shows Folder, `AssignmentControls` (`:25`; modes from `folder_assignment.MODES`), and a per-game count list (`:209-234`, `ResultScrollArea`). The explanation is "Automatic detection uses the nearest recognized folder name, including the selected folder." (`:236`). `assigned_items()` (`:322`) applies the mode.
  - Add flow: `folder_controller.FolderController.add_folder` (`src/dfsorter/folder_controller.py:75`) discovers with `media.discover_paths`, shows the dialog, then `catalogue.add_folder` + `catalogue.ingest` (`:104-113`).
  - Edit flow: `edit_capture_folder` (`:138`) builds `found` from the folder's catalogue clips (no rescan) and saves through `catalogue.update_folder(mode, game, games, destination)` (`:163`; `catalogue.py:737`).
- **Detection.** `media.discover_paths` (`src/dfsorter/media.py:63`) walks each MP4's ancestors and takes the first `registry.resolve(parent.name)`, with the P7 NVIDIA branch on `kind`. `scanning.ScanCoordinator.folder` (`scanning.py:82`) calls it for every enabled folder. `Catalogue.ingest` only fills `clips.game` where it is NULL.
- **Games.** P7 catalogue v11 (`catalogue.py:171`): `games` table (`source IN ('nvidia','folder')`), `Catalogue.learn_game(...)` (generates the code), `rename_game`/`merge_game`/`_rewrite_game` (`catalogue.py:286`; rewrites `clips.game` and `folders.forced_game`). `folders.kind` is `manual|nvidia`. Registry layering is in `config.Registry` (`learned=`, `overlays=`). Name and code validation for learned games lives in `ConfigEditor.validate_game_identity` and `game_identity_pane.py`.
- **Home summary.** `folder_controller.py:535` builds `"summary_base": f"{assignment_summary(folder)} · {len(ids)} clips"`.
- **Owner's real folders** (read-only probe at `26d8fee`):
  - `E:\2. Library\Recordings\MEDAL`: 96 clips. 54 detected (`Clips\Arknights Endfield`, `Counter-Strike 2`, `HELLDIVERS 2`, `Overwatch 2`). 42 with no game: real games (`007 First Light`, `Arknights`, `Forza Horizon 6`, `NieR Automata`, `PLAYERUNKNOWNS BATTLEGROUNDS`, `Palworld`, `Phoenix Wright Ace Attorney Trilogy`, `Subnautica 2`, `Thank You For Your Application`, `Totally Accurate Battle Simulator`) and junk (`Screen Recording` 14, `temp` 8, `Edits` 1).
  - `E:\2. Library\Recordings\VAL`: 53 clips in 29 UUID folders, all VALORANT through the root name `VAL` (alias).
- **Spec:** `specs/dfsorter-specs-clean.md` §11.1 (line 527) and §11.2 (line 552). Layout rubric: `specs/ui-layout-guide.md`.

## Decisions
- Q1 Rows (owner: Q1a). The dialog lists one row per *game folder*:
  - For a video whose game comes from a folder name, the row is the ancestor folder that matched.
  - For a video with no game, the row is its immediate parent folder.
  - For a video governed by a saved mapping (Q6), the row is the mapping's folder.

  Each row shows the path relative to the capture folder (`Clips\Palworld`; the root itself shows as the folder's own name, muted "(this folder)") and a clip count. Rows sort with no-game rows first, then by path, case-insensitive. Expected: `VAL` gives 1 row and `MEDAL` about 17.
- Q2 Row choices (owner: Q2a). Each row has a combo box with:
  - **Detected: <game>** or **Detected: no game** (the default when no mapping is saved), meaning "no mapping, use folder-name detection";
  - a separator, then every existing game (config and learned), sorted by name;
  - **New game…**;
  - **No game**.

  **New game…** opens a small dialog with Name (prefilled with the folder name, whitespace collapsed) and Code (prefilled by `game_identity.generate_code`). It validates like the Games page (unique name across names and aliases; unique code `[A-Z0-9]{2,6}`; inline error; Create disabled until valid). The new game is not written until the capture-folder dialog is saved. It appears in the other rows' lists at once as "<name> (new)". Cancelling the sub-dialog restores the row's previous choice.
- Q3 Existing clips on edit (owner: Q3a). When a row's effective game changes from G_old (the previous mapping, or the detected game, or none) to G_new, the clips in that row whose current `clips.game` equals G_old, or is NULL, are set to G_new (NULL for No game). Clips with any other game were changed by hand and are left alone. Before Save, the dialog shows a muted line: "n clips will change game." (hidden when n = 0). This uses the same transaction as saving the mappings. It doesn't enter catalogue undo, and the undo history isn't cleared (the same treatment as P7 merges).
- Q4 NVIDIA folders (owner: Q4a): no mapping UI. `kind='nvidia'` folders keep P7 learning and ignore `folder_rules`.
- Q5 Home indicator (owner: Q5a): for a `manual` folder in automatic mode, when its linked clips include any with `game IS NULL`, the summary becomes `"<assignment> · <n> clips · <m> without a game"`. Not shown for zero, for NVIDIA folders, or for other modes.
- Q6 Storage (planner): catalogue v12 adds `folder_rules(folder_id TEXT NOT NULL REFERENCES folders ON DELETE CASCADE, relative_path TEXT NOT NULL, game TEXT, PRIMARY KEY(folder_id, relative_path))`.
  - `game` NULL means No game. A missing row means detected.
  - `relative_path` uses `\` separators, with `.` for the root. Comparison is case-insensitive on Windows, so store and look up `os.path.normcase` forms and keep the display spelling from the filesystem.
  - Relinking keeps the rules unchanged (paths are relative).
  - `Catalogue._rewrite_game` also rewrites `folder_rules.game`, so renames, merges and Q15 folds carry over.
  - Removing a folder deletes its rules.
  - Older builds refuse v12, as before.
- Q7 Scan semantics (planner): for a `manual` folder in automatic mode, walk each video's ancestors from its immediate parent up to and including the root. At each level, a `folder_rules` entry for that relative path decides first (its game, or none). Otherwise a folder-name match decides. The nearest deciding level wins. A No-game rule stops the walk with no game. Ingest stays fill-only for scans; only Q3 edits change existing games. In `single_game` and `unclassified` modes the rules are kept but not used or shown (the table is hidden, as today's controls are for those modes).
- Q8 Add flow (planner): saving the Add dialog does the following in one catalogue transaction, before ingest:
  - creates the pending new games (`learn_game` with `source='folder'` and the chosen code; add an optional `code` argument to `learn_game`);
  - registers the folder;
  - writes its rules.

  Ingest then uses the effective games from Q7. If anything fails, nothing is kept: no folder, rules or games. The registry reloads after save, as P7 does after learning.
- Q9 Module layout (planner): put the row grouping and rule resolution in a new pure module, `src/dfsorter/folder_mapping.py`, with no Qt. Put the table widget and the New game sub-dialog in a new module, `src/dfsorter/folder_mapping_table.py`. `folder_preview_dialog.py` only hosts the widget. The explanation text becomes "Games come from the nearest folder name or the choice below. Clips in folders set to No game stay unclassified."
- Q10 Medal (owner, earlier): no recorder-specific detection or filename parsing. `MEDAL\Clips\<Game>` is handled only by Q1/Q7.

## Constraints
- No changes to NVIDIA learning, `configs/`, or YAML.
- Scans never overwrite an existing clip game (spec §11.1). Only an explicit edit-dialog save (Q3) and existing P7 rename and merge do.
- Shared theme and widget helpers only. Dialog layout per `specs/ui-layout-guide.md`. Impersonal UI text.
- Never touch the owner's live `data/dfsorter.db`. Real-data probes copy it to `.scratch/` first and read recordings only.

## Steps
- [x] S1 Catalogue v12: the `folder_rules` table (Q6), `folder_rules(folder_id)`, and `save_folder_mapping(folder_id, rules, reassignments, new_games)` (one transaction; Q3, Q8). `_rewrite_game` covers rules; `learn_game(code=)`. v11 → v12 migration test — check: new `tests/test_core.py -k "folder_rules or v12"` cases pass; the existing `-k "v11 or merge or rename"` cases still pass.
- [x] S2 `folder_mapping.py`: `effective_game(path, root, registry, rules)` (Q7) and `game_folder_rows(found, root, registry, rules)` (Q1). `discover_paths` uses `effective_game` for manual automatic folders; `ScanCoordinator` passes the folder's rules — check: new `tests/test_folder_mapping.py` covers a Medal-like tree (`Clips\<Game>`, `Clips\temp`), a VAL-like tree (root alias, UUID subfolders → 1 row), nearest-level precedence (a rule under a matched ancestor and vice versa), a No-game rule, case-insensitive paths, and that NVIDIA folders ignore rules.
- [x] S3 `folder_mapping_table.py`: the row table and the New game sub-dialog (Q2), hosted in `FolderPreviewDialog` in automatic mode for manual folders. The composition counts and "n clips will change game." update live — check: offscreen Dark UI tests (`-k "folder_mapping and dark"`): row list and order for the Medal-like fixture; New game validation (duplicate name, bad or duplicate code); cancel restores the choice; the table is hidden in single-game and unclassified modes and for NVIDIA folders.
- [x] S4 Add flow (Q8) and edit flow (Q3) wired through `folder_controller`, with registry reload after save — check: UI tests (`-k "folder_mapping_save and dark"`):
  - add with one New game and one No game → folder, rules and game created, and clips get the right games;
  - a forced failure during add leaves no folder, rules or games;
  - edit changes a row → only matching or NULL clips change, and a clip with a hand-set game is untouched;
  - a rename on the Games page updates the rule.
- [x] S5 Home summary indicator (Q5) — check: UI test (`-k "without_a_game and dark"`): shown for a manual automatic folder with NULL games; absent at zero, for NVIDIA, and for single-game.
- [x] S6 Update spec §11.1 and §11.2 for rules, rows, choices, edit reassignment and the Home indicator — check: diff review.
- [x] S7 Real-data probe (read-only): copy `data/dfsorter.db` to `.scratch/2026-12-11-009/`. Run `discover_paths` + `game_folder_rows` on `E:\2. Library\Recordings\MEDAL` and `…\VAL`, and record the rows. Apply a scripted mapping to MEDAL against the copy (each real game → New game, `temp`/`Screen Recording`/`Edits` → No game). Record the per-game counts and the remaining no-game count, which should be 23 (14 + 8 + 1). VAL should give 1 row and 53 VALORANT clips. Capture the Add dialog for the MEDAL folder in Dark with the mapping table populated — check: recorded in Execution notes with the capture path.

## Acceptance checks
- [x] `uv run pytest -q tests/test_folder_mapping.py` → all pass.
- [x] `uv run pytest -q tests/test_core.py -k "folder_rules or v12 or v11 or merge or rename"` → all pass.
- [x] `uv run pytest -q tests/test_ui.py -k "(folder_mapping or without_a_game or nvidia or games_page) and dark"` → all pass (P7's NVIDIA and Games page tests included as neighbours).
- [x] `uv run pytest -q tests/test_folder_assignment.py tests/test_scanning.py` → all pass. These are the existing non-NVIDIA folder paths, the "test pass" from F15.
- [x] The S7 probe output is in Execution notes: MEDAL rows listed, 23 clips left without a game after the scripted mapping, VAL = 1 row / 53 VALORANT. The live DB hash is unchanged.
- [x] Add dialog for MEDAL, Dark, with the mapping table: `.scratch/2026-12-11-009/add-medal-mapping-dark.png`. It matches the dialog's existing typography and spacing per `specs/ui-layout-guide.md`, with no clipped combo boxes at the dialog's minimum width (550 px).
- [x] Edit dialog in Dark showing the "n clips will change game." line: `.scratch/2026-12-11-009/edit-mapping-change-dark.png`.

## Out of scope
- Recorder-specific detection (Medal, Xbox Game Bar, OBS) and filename parsing (F14).
- Mappings for NVIDIA folders (Q4).
- Bulk actions ("set all unmatched to New game"), and mapping clips individually rather than by folder.
- Undo for mapping saves.

## Execution notes
Baseline: e752db4, 2026-12-11. Clean worktree, with only plan and index changes since Base. Existing catalogue v11/merge/rename tests: 3 passed. Existing assignment and scanning tests: 34 passed.
- S1: e2cea11. Catalogue acceptance selection: 6 passed. Expanded migration, deletion and workspace selection: 20 passed.
- S2: 15f0dbd. Folder mapping, assignment and scanning tests: 40 passed.
- S3: 35f23f2. Dark mapping UI test: 1 passed, including row order, validation, cancel, pending choice propagation and hidden modes.
- S4: 65f461a. Dark Add and Edit save checks: 3 passed, covering successful Add, rollback after an ingestion failure, Games rename, guarded reassignment and retained undo history.
- S5: 0374c93. Dark Home indicator test: 1 passed, including zero, NVIDIA, single-game and unclassified cases.
- S6: aa4ceb5. Reviewed the spec diff for §§11.1–11.2. git diff --check passed.
- S7: ba6243c. `uv run python -X utf8 .scratch/2026-12-11-009/probe.py` passed against the copied catalogue. MEDAL had 17 rows and 96 clips. The scan found 43 initially unclassified clips, one more than the context probe. The scripted mappings left 23 unclassified clips, verified both by discovery and by querying the copy after ingestion. VAL produced one root row with 53 VALORANT clips.

| MEDAL row | Clips | Initial detection | After scripted mapping |
|---|---:|---|---|
| `Clips\007 First Light` | 1 | No game | 007 First Light |
| `Clips\Arknights` | 1 | No game | Arknights |
| `Clips\Forza Horizon 6` | 2 | No game | Forza Horizon 6 |
| `Clips\NieR Automata` | 5 | No game | NieR Automata |
| `Clips\Palworld` | 1 | No game | Palworld |
| `Clips\Phoenix Wright Ace Attorney Trilogy` | 2 | No game | Phoenix Wright Ace Attorney Trilogy |
| `Clips\PLAYERUNKNOWNS BATTLEGROUNDS` | 3 | No game | PLAYERUNKNOWNS BATTLEGROUNDS |
| `Clips\Screen Recording` | 14 | No game | No game |
| `Clips\Subnautica 2` | 1 | No game | Subnautica 2 |
| `Clips\Thank You For Your Application` | 1 | No game | Thank You For Your Application |
| `Clips\Totally Accurate Battle Simulator` | 3 | No game | Totally Accurate Battle Simulator |
| `editor\temp` | 8 | No game | No game |
| `Edits` | 1 | No game | No game |
| `Clips\Arknights Endfield` | 18 | Arknights Endfield | Arknights Endfield |
| `Clips\Counter-Strike 2` | 8 | Counter-strike 2 | Counter-strike 2 |
| `Clips\HELLDIVERS 2` | 26 | Helldivers 2 | Helldivers 2 |
| `Clips\Overwatch 2` | 1 | Overwatch | Overwatch |

**Acceptance at `ba6243c`**

- `uv run pytest -q tests/test_folder_mapping.py` → 6 passed.
- `uv run pytest -q tests/test_core.py -k "folder_rules or v12 or v11 or merge or rename"` → 6 passed, 132 deselected.
- `uv run pytest -q tests/test_ui.py -k "(folder_mapping or without_a_game or nvidia or games_page) and dark"` → 14 passed, 377 deselected.
- `uv run pytest -q tests/test_folder_assignment.py tests/test_scanning.py` → 34 passed.
- Changed-file Ruff check and `git diff --check` passed. The separate dark relink manager check at `aa4ceb5` passed both cases.
- Before the final probe, the live catalogue and the fresh copy both had SHA-256 `3ABC57C74B1AEB88F99C600045440B8EEC0769B9BFCF68C04CC59072610916E0`. The live catalogue had the same hash immediately after the probe. An earlier hash taken before preparing the script differed by the time that first probe ran while DFSorter was active. All probe database writes targeted the copy.

**Evidence**

- `.scratch/2026-12-11-009/add-medal-mapping-dark.png` and `.scratch/2026-12-11-009/edit-mapping-change-dark.png`. Both are 550 × 680 px. Each of the 17 mapping combos fits horizontally at 231 px. The captures use the shared Dark theme and existing dialog spacing. The Edit capture shows “1 clip will change game.”
- `.scratch/2026-12-11-009/probe.txt` and `.scratch/2026-12-11-009/hashes.txt` record the real-data counts and hash check.

**Follow-ups.** Update the UI Layout Guide's capture-folder entry to reflect the mapping table and live Edit composition. S6 updated the main specification.

**Blocked.** None.

**Summary.** Manual automatic folders now save per-folder game choices, including newly created games and explicit No game rules. Add saves are atomic, and Edit applies guarded clip reassignment with a live preview. Home reports how many linked clips still lack a game. The final code commit `ba6243c` formats the dialog imports.

### Response to R1 — 2026-12-11

- R1-A [should] fixed in `d1df03d`. The muted change count sits immediately left of Save and hides at zero. The Dark UI test verifies that longer text wraps and the buttons fit at 550 px. Recaptured `.scratch/2026-12-11-009/edit-mapping-change-dark.png` at 550 × 680 px.
- F20 (R1-B) fixed in `d1df03d`. **No game** appears last in the Add and Edit counts. The assignment mode and Home wording retain their existing labels. Updated §11.2 and the count assertions.
- Checks at `d1df03d`. `uv run pytest -q tests/test_ui.py -k "(folder_mapping or folder_preview or without_a_game) and dark"` → 6 passed, 385 deselected. `uv run pytest -q tests/test_ui.py -k "folder_dialogs_and_background_scan"` → 3 passed, 388 deselected. Changed-file Ruff and `git diff --check` passed.

## Review

### R1 — 2026-12-11
Verdict: pass
Reviewed: e752db4..15a7e93
Checks run:
- `uv run pytest -q tests/test_folder_mapping.py tests/test_folder_assignment.py tests/test_scanning.py` → 40 passed (reviewer, 15a7e93).
- `uv run pytest -q tests/test_core.py -k "folder_rules or v12 or v11 or merge or rename"` → 6 passed (reviewer).
- `uv run pytest -q tests/test_ui.py -k "(folder_mapping or without_a_game or nvidia or games_page) and dark"` → 14 passed (reviewer).
- `uv run pytest -q tests/test_deletion.py tests/test_project_workspace.py -k "version or migration"` → 4 passed (reviewer; v12 `user_version` edits).
- Real-data probe: accepted from Execution notes at ba6243c (`.scratch/2026-12-11-009/probe.txt`). MEDAL gave 17 rows with 23 clips left without a game after the scripted mapping. VAL gave 1 row with 53 VALORANT clips. The live hash was unchanged across the final probe.
- Diff review:
  - `folder_mapping._decision` applies Q7: at each level a rule beats a name match, and the nearest deciding level wins.
  - `save_folder_mapping` runs in one transaction and guards each reassignment with `game IS NULL OR game=old` (Q3).
  - `_rewrite_game` now also covers `folder_rules`.
  - Add creates the folder, rules and new games in the same transaction as ingest (Q8).
  - NVIDIA folders ignore rules (Q4).
- UI: `add-medal-mapping-dark.png` and `edit-mapping-change-dark.png` inspected at 550 px.
Findings:
- **R1-A** [should] Edit dialog (`edit-mapping-change-dark.png`): the "1 clip will change game." line sits directly under the game-count list, which is cut off mid-row ("NieR Automata" half-visible), with no gap. It reads as part of the list. Expected: the same spacing as the explanation below it, or placing the line in the action row beside Save, where the change takes effect. This is the owner's call.
- **R1-B** [note] Wording: the count list says "Unclassified" while the mapping rows and explanation say "No game". Pick one term across the dialog and Home ("without a game").
- **R1-C** [note] Executor follow-up: sync `specs/ui-layout-guide.md`'s capture-folder entry with the mapping table and the live Edit count list.
- **R1-D** [note] A rule naming a config game whose YAML is later deleted inherits F17's orphan problem. Extend F17 to cover rules.

### R2 — 2026-12-11
Verdict: pass
Reviewed: acd46c4..c37d14f
Checks run:
- `uv run pytest -q tests/test_ui.py -k "(folder_mapping or folder_preview or without_a_game) and dark"` → 6 passed (reviewer, c37d14f).
- Diff review of d1df03d. The change line now sits in the action row with the shared muted role, right-aligned, wrapping and ignoring its width hint so the buttons keep their place. The count list labels the no-game group **No game** and sorts it last. The spec §11.2 wording follows.
- `.scratch/2026-12-11-009/edit-mapping-change-dark.png` inspected at 550 px: "1 clip will change game." sits just left of Save, and the footer fits.
Earlier findings:
- R1-A [should] fixed (d1df03d), verified by the screenshot and the tests above.
- R1-B [note] fixed as F20 (d1df03d). The explanation's "stay unclassified" wording remains, which is acceptable.
- R1-C, R1-D [note] tracked as F19 and F17.
Findings: none.
Owner accepted on 2026-12-11 ("accept, fix R1-A F20 first").