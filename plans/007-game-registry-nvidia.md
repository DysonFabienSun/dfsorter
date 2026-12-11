# P7 — Game registry and NVIDIA recording discovery
<!-- File plans/007-game-registry-nvidia.md; ID P7. IDs: DFDesign standards/ids.md. -->

Status: done
Base: 26d8fee
Created: 2026-12-11 · Approved: 2026-12-11

> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal
DFSorter identifies games without per-game YAML configs. A game becomes known when NVIDIA records it. The NVIDIA App's recording folder is found automatically and added with one click. An existing manually added NVIDIA folder is converted in place. Games learned this way get a name and a display code, work in every page, and can be renamed and merged on the Config page, whose visible name becomes **Games**. Clips of games without fields are edited in the existing mainline-only Editing mode. The YAML layer, shown in the UI as "game fields", stays the advanced layer: it adds fields to a game but is no longer needed for a game to exist. This is the prerequisite for the planned Lite edition (F13).

## Context
Verified at Base `26d8fee`.

- **Game identity and fields share one class.** `config.Registry` (`src/dfsorter/config.py:36`, 304-line module) loads every `configs/games/*.yaml` into `Game` objects (`config.py:22`). It builds the alias table `Registry.aliases` from each YAML's `name` + `aliases`, normalised by `_game_key` (whitespace collapsed, casefolded; `config.py:17`). `Registry.resolve()` (`:207`) and `Registry.game()` (`:210`) are the lookups. `ui.Window.load_game_registry` (`src/dfsorter/ui.py:1685`) builds the registry; `reload_configs` (`ui.py:1713`) rebuilds it after config edits. `config_store.py:51-52` builds throwaway registries for validation.
- **Coupling (count at Base).** `registry.game(` has 23 call sites in 8 src files and 49 in 6 test files. `registry.games` has 9 in src and 14 in tests. `registry.resolve` has 3 in src and 10 in tests. `Registry(` is constructed in 2 src files and 7 test files. Keep this interface; change what backs it.
- **Clips store the canonical game name** in `clips.game` (`src/dfsorter/catalogue.py:38-47`). The catalogue is at `PRAGMA user_version = 10` (`catalogue.py:145`) and refuses newer versions (`:34-35`). Folders: `folders(folder_id, path, enabled, forced_game, assignment_mode)`, with modes in `src/dfsorter/folder_assignment.py` (`automatic`, `single_game`, `unclassified`).
- **Game detection.** `media.discover_paths` (`src/dfsorter/media.py:63`) walks each MP4's ancestors up to the root and takes the first `registry.resolve(parent.name)` hit. `scanning.Scanner.folder` (`src/dfsorter/scanning.py:82`) calls it on a worker. Ingest keeps existing assigned games and fills missing ones (spec §11.1).
- **Configless games already work in Editing.** `editing.py:291-294` shows `MAINLINE ONLY · No configured game` / `No game fields`. `parsing.py:92` handles `game is None or not game.fields`. `config.title()` (`config.py:244`) falls back to `["mainline"]` and adds the code prefix only when a `Game` exists. A learned game = a `Game` with empty fields, `display_order=["mainline"]`, and `field_order`/`review_fields` = `["mainline","rating","tag"]`.
- **Config page.** `config_editor.ConfigEditor` (`src/dfsorter/config_editor.py:697`; module 1,958 lines, split pending as F6) owns a sidebar game list (`GameListDelegate` `:368`, heading "Existing game configs" `:722`) and the field editor. Panel key `"Config"` (nav built at `ui.py:304`, `ui.py:461`; layout switches at `ui.py:956-970`) is referenced 21 times in src and 60 times in tests. Home's button "Game configs…" is at `folder_controller.py:542`; the folder dialog guidance at `folder_preview_dialog.py:55`; "game configs" text at `app_paths.py:36`.
- **Probe of manual folders at Base** (read-only, current detection): `Recordings\MEDAL` 96 clips, 54 matched, 42 without a game (real games with no config, plus `Screen Recording`, `temp`, `Edits`). `Recordings\VAL` 53/53 VALORANT through the root name `VAL` (alias). Manual-folder mapping is P8 territory (F15), not this plan.
- **Settings** is `settings_dialog.SettingsDialog` (`src/dfsorter/settings_dialog.py:37`), unchanged by this plan. Home's folder rows and summaries come from `folder_controller.py` (`assignment_summary` at `:482`). Folder add/edit uses `folder_preview_dialog.py`.
- **Owner's live data** (read-only check). `data/dfsorter.db` registers `E:\2. Library\Recordings\NVIDIA` as an ordinary `automatic` folder, plus `…\Recordings\VAL`. One ACE COMBAT 8 clip has `game = NULL` because no config matches it. This is the migration case of Q13.
- **NVIDIA sources** (verified on this PC; investigation in `D:\2. Library\GP\2026-12-11 ShadowPlay Folder Naming\`, with the owner's note in `output/research-note.md`):
  - `%LOCALAPPDATA%\NVIDIA Corporation\NVIDIA Overlay\GallerySettings.json` → `settings.currentDirectoryV2` is the recording root.
  - `HKCU\Software\NVIDIA Corporation\Global\ShadowPlay\NVSPCAPS` `DefaultPathW` (REG_BINARY UTF-16LE, trailing NUL) holds the same path. It's the fallback.
  - `…\NVIDIA Overlay\UGCTracker.json` (`info.version = 7`): `UGC[]` entries with `path`, `profileName` (always equal to the parent folder name), `shortName`, `cmsId` (numeric, NVIDIA's catalogue) and `drsName`.
  - `…\NVIDIA app\NvBackend\ApplicationStorage.json`: `Applications[].Application` with `CmsId`, `DisplayName`, `ShortName`. Joining on `cmsId` recovered 3 of 6 display names.
  - `shortName` = the folder label casefolded, each run of non-alphanumerics replaced by `_`, ends trimmed. This is true for all six local games (`Counter-strike 2` → `counter_strike_2`, `ACE COMBAT 8  WINGS OF THEVE` → `ace_combat_8_wings_of_theve`). Medal's `Clips\Counter-Strike 2` gives the same slug.
- **Spec sections affected:** `specs/dfsorter-specs-clean.md` §2 (codes), §6–§7 (game configs), §10 (Home), §11.1–§11.2 (classification and capture-folder UI), §9.2/§19.2 (Settings). Layout rubric: `specs/ui-layout-guide.md`.
- **No existing pattern** in DFDesign `standards/patterns.md` covers recorder discovery.

## Decisions
- Q5 Recorders in v1: NVIDIA only is auto-discovered. Every other recorder is added manually and detected from folder names as today (owner: Q5a). NVIDIA folders are a distinct folder kind (`nvidia`) from manually added ones (`manual`). An existing manual folder that is the NVIDIA root migrates automatically (Q13).
- Q6 Configless games: clips of learned games are fully usable, and Editing uses the existing mainline-only mode (owner: Q6 yes). No new Editing UI; learned games are `Game` objects with empty fields.
- Q7 Learning and merging: new NVIDIA folder labels become new games automatically. Merging near-duplicates is a manual Settings action, never automatic or fuzzy (owner: Q7a). `Arknights` and `Arknights Endfield` really are different games.
- Q8 Clip game storage: `clips.game` keeps the canonical display name. Each game also has a registry ID (slug, below) that identifies it for matching, unification and merging. Renaming or merging a game rewrites `clips.game` rows in one transaction, and the old name becomes an alias of the surviving game (owner: Q8a). `Registry.game(name)` falls back to alias resolution, so undo snapshots and any stale stored name still resolve. Avoids a clip-column migration and churn in 49 test call sites.
- Q9 Learned-game store: a new catalogue table `games(game_id TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE, code TEXT NOT NULL UNIQUE, aliases TEXT NOT NULL DEFAULT '[]', nvidia_cms_id TEXT, source TEXT NOT NULL CHECK(source IN ('nvidia','folder')), created_at TEXT NOT NULL)`, in catalogue version 11 (owner: Q9a). Config games are not stored there. As today, older DFSorter builds refuse a v11 catalogue.
- Q10 Which folders teach new games: only `nvidia` folders (owner: Q10a). For an MP4 in an `nvidia` folder with no registry match on any ancestor, the game is the folder label of the root's immediate child that contains it, creating a learned game if needed. MP4s directly in the NVIDIA root stay unclassified. Manual folders keep matching only games already known (config or learned).
- Q11 Discovery: when an NVIDIA root is detected, exists as a directory, and no registered folder equals, contains or lies inside it, Home shows one detection row, "NVIDIA recordings found" + path, with **Add** and a dismiss **×**. Nothing is scanned until Add. Add registers the folder with `kind='nvidia'` and `assignment_mode='automatic'`, then scans it like any new folder. Dismissal is stored in catalogue `state` under `nvidia_dismissed_root` = that normalised path, so a different detected root shows the row again (owner: Q11a). In the add/edit capture-folder dialog, an NVIDIA folder's game assignment is fixed at "Detect from folder names" (control disabled, note "NVIDIA folders detect games from NVIDIA's folder names"). Removal works as for any folder, and the detection row returns unless dismissed.
- Q12 Detected root changes later: the registered NVIDIA folder keeps its path. If the detected root differs from every registered `nvidia` folder's path, Home shows the detection row for the new path ("NVIDIA now saves to <path>") with Add / ×. Its clips are separate from the old folder's (owner: Q12a). No automatic relinking.
- Q13 Migration: on launch, after the catalogue opens, a `manual` folder whose normalised path equals the detected root becomes `kind='nvidia'`, `assignment_mode='automatic'`, `forced_game=NULL`, keeping its folder ID, clips, enabled (paused) state and every clip's existing game (owner: Q13a). It's silent apart from a log line. A manual folder that is a parent or subfolder of the root stays manual. The detection row is then not shown, and the Home folder summary of that parent or subfolder (still manual) gains nothing new. The converted folder itself shows `NVIDIA · Automatic` like any NVIDIA folder, with no migration announcement (clarified 2026-12-11). A manual folder that is the root but uses `single_game` or `unclassified` is converted too, and its existing clip games are kept, per spec §11.1's preserve rule.
- Q14 Learned names and codes (owner: Q14a):
  - **Name:** the folder label with whitespace runs collapsed and trimmed (`Arknights  Endfield` → `Arknights Endfield`). If `UGCTracker.json` gives a `cmsId` for that label and `ApplicationStorage.json` has a non-empty `DisplayName` for that `CmsId`, use the `DisplayName`. If the name collides case-insensitively with an existing game name, use the existing game (it's a match, not a new game).
  - **ID:** the tracker `shortName` when present, otherwise `slug(label)`. `slug` = casefold, replace each run of characters that are not Unicode letters or digits with `_`, trim `_`. If that's empty, use `game_` + the first 8 hex digits of the label's SHA-1.
  - **Code:** split the name on non-alphanumerics. With 2 or more words, take the first character of each word, but keep an all-digit word whole (`Counter-strike 2` → `CS2`, `Call of Duty Modern Warfare 4` → `CODMW4`, `Cyberpunk 2077` → `C2077`). With one word, take its first 3 characters (`Valorant` → `VAL`). Uppercase ASCII letters and digits only, truncated to 6. If the result is shorter than 2, use `GM`. If the code collides with any config or learned code, replace the last character with `2`, `3`, … `9`, then two digits, keeping 6 at most.
  - **Aliases:** the raw folder label is stored as an alias when it differs from the name.
  - Name and code are editable in Settings → Games.
- Q15 YAML config vs. learned game: config games get ID `slug(config name)`. When building the registry, a learned game whose ID equals a config's ID, or whose name or any alias resolves to a config game, is folded into that config game. The config wins name and code, the learned aliases are added, and `nvidia_cms_id` is kept (owner: Q15a). The catalogue then rewrites that learned game's clips to the config name and deletes the learned row, in the same transaction as the next registry load. The YAML format does not change. Two config games with the same ID are a config validation error, reported like duplicate names.
- Q16 Where games are managed: on the Config page, renamed **Games** in visible text, not in a Settings tab (owner: revised Q16a).
  - The sidebar lists every game (config and learned), sorted by name. Each row has a muted source marker: `Fields` (has YAML), `NVIDIA`, or `Folder`. The heading becomes "Games".
  - Selecting a game with fields opens the existing field editor, unchanged.
  - Selecting a learned game opens a new identity pane in its own module `src/dfsorter/game_identity_pane.py` (not in `config_editor.py`, F6). It shows Name and Code (editable, validated: unique name, unique code matching `[A-Z0-9]{2,6}`, inline error), aliases (read-only list), source, clip count, and two buttons:
    - **Merge into…** opens a picker of the other games, then a confirmation: "Merge <A> into <B>? <n> clips will move to <B>. <A>'s names become aliases of <B>." Cancel is the default button.
    - **Add fields…** opens the existing new-game flow (`NewGameDialog`) pre-filled with the learned name and code. Saving writes the YAML, and Q15 then folds the learned game into it.
  - A rename rewrites clips and keeps the old name as an alias. Merges and renames are not part of catalogue or config undo, and the history is not cleared. Changes apply at once and the registry reloads.
  - There is no Delete for learned games; one with 0 clips stays listed.
  - The internal panel key stays `"Config"` (60 test references).
- Q19 UI name for the YAML layer: "game fields" (owner: Q19a). Visible renames: nav and page title `Config` → `Games`; Home button "Game configs…" → "Games…"; sidebar heading "Existing game configs" → "Games"; folder dialog guidance → "Additional games can be added from Games… on Home."; `app_paths.py:36` "game configs" → "game fields". File paths (`configs/games/`, `configs/shipped/`), YAML keys, log text and validation-report wording stay unchanged.
- Q20 Manual (non-NVIDIA) folders: unchanged in this plan beyond matching learned games (Q10). A per-folder subfolder → game mapping in the capture-folder dialog is a separate plan, P8 (F15) (owner: Q20a). No pattern inference.
- Q17 NVIDIA reads (planner, from the investigation): all read-only, never written. Root: `GallerySettings.json` first, then the `NVSPCAPS` registry value, Windows only. Tracker and ApplicationStorage are optional; if either is missing or unparsable, folder labels alone are used. Any failure is logged at warning level once per launch and never shown as an error dialog. The base directory comes from the `LOCALAPPDATA` environment variable, and the reader takes injectable paths for tests. The detection runs at startup and again on Home **Rescan**.
- Q18 Game filter and lists (planner): learned games appear wherever config games do (game filters, single-game assignment list, Share/Export prefixes), through the existing `registry.games`. No new UI is needed for that.
- Q21 Extra data for games with fields (planner, answering the executor's question on 2026-12-11): aliases and NVIDIA `cmsId` gained by a game that has fields, through a Q15 fold or a Q16 merge, are stored in a second v11 catalogue table, `game_overlays(game_id TEXT PRIMARY KEY, aliases TEXT NOT NULL DEFAULT '[]', nvidia_cms_id TEXT)`, keyed by the config ID. They are written in the same transaction as the fold or merge. The registry adds overlay aliases after YAML aliases. Use a table rather than `state` blobs. YAML files are still never written by this.
- Q22 Baseline test failures (planner, 2026-12-11): at Base, the Config editor check had 79 passed and 6 failed (3 long-code draft-field cases; 3 saves hitting Windows access denied during atomic replace). Record them in Execution notes as baseline and as follow-ups. Don't fix them in P7. Judge regressions against that baseline: the same 6 may fail, and nothing else may newly fail.

## Constraints
- Do not modify `configs/games/*.yaml`, `configs/shipped/*.yaml` or the YAML schema. The owner's personal configs (for example Tarkov `mp5sd`) must load unchanged with identical validation output.
- Keep the `Registry` interface (`games`, `aliases`, `errors`, `resolve`, `game`, constructor `Registry(directory, replacements=None)` still valid) so existing tests pass without edits, except where a test asserts the absence of a learned game.
- Never write to NVIDIA files or the registry. Never move, rename or delete recordings.
- Executor checks never use the owner's `data/dfsorter.db`. Use temp catalogues in tests. Read-only real-data probes copy the DB into `.scratch/2026-12-11-007/` first.
- Existing clip games are never cleared or overwritten by learning, migration or unification, except the explicit rewrites of Q8, Q15 and Q16.
- UI changes follow `specs/ui-layout-guide.md` and shared `theme.py` / `widgets.py` helpers; no local stylesheets. UI text is impersonal (AGENTS.md → Application Language).

## Steps
- [x] S1 Add `src/dfsorter/game_identity.py`: `normalize_label`, `slug`, `generate_code(name, taken)` per Q14, with unit tests in new `tests/test_game_identity.py` covering every Q14 example, collisions, CJK and empty-slug cases — check: `uv run pytest tests/test_game_identity.py -q` → all pass.
- [x] S2 Catalogue v11: create the `games` table (Q9) and `folders.kind TEXT NOT NULL DEFAULT 'manual' CHECK(kind IN ('manual','nvidia'))`. Add `Catalogue` methods `games()`, `learn_game(...)` (insert-or-match), `rename_game(old, name, code)`, `merge_game(source, target)` and `fold_into_config(learned_id, config_name)`, each rewriting `clips.game` and aliases in one transaction (Q8, Q15, Q16). Migration test from a v10 catalogue built by the existing fixtures — check: new tests in `tests/test_core.py` selected with `-k "games_table or merge_game or rename_game or v11"` → pass; v10 → v11 keeps clips, folders and projects.
- [x] S3 Two-layer `Registry`: an optional `learned=` argument (rows from `Catalogue.games()`) adds bare `Game` objects and their aliases after the configs. Config IDs come from `slug(name)`, with duplicate-ID validation. Implement Q15 unification (the registry reports the folds; `Window.load_game_registry` applies them with `fold_into_config`, then rebuilds), and `game()` alias fallback (Q8). Pass catalogue games in `ui.Window.load_game_registry` and `reload_configs`. Add `Game.source` (`config`/`nvidia`/`folder`) and `Game.game_id`. — check: `uv run pytest tests/test_game_identity.py tests/test_config_report.py -q` plus new registry tests → pass; `configs/validation-report.txt` regenerated from the owner's configs is byte-identical to Base.
- [x] S4 Add `src/dfsorter/nvidia.py`: `detect_root()`, `tracker_index(root)` mapping normalised label → (`shortName`, `cmsId`), and `display_names()` mapping `cmsId` → `DisplayName`, per Q17, with injectable paths. Tests in new `tests/test_nvidia.py` use JSON fixtures copied in shape from the investigation (no owner paths): missing files, malformed JSON, schema without `UGC`, registry fallback (monkeypatched reader) — check: `uv run pytest tests/test_nvidia.py -q` → pass.
- [x] S5 Learning during scans (Q10, Q14): `discover_paths` gets the folder kind. For `nvidia` folders with no ancestor match, it reports the immediate-child label as the game and collects labels needing new games. `Scanner.folder` passes those, with tracker data, to ingest, which calls `learn_game` in the ingest transaction before assigning clips. After a scan that learned games, the window reloads the registry. Manual folders are unchanged. — check: new cases in `tests/test_scanning.py` (`-k learn`): an `nvidia` temp folder with `ACE COMBAT 8  WINGS OF THEVE/x.mp4` and `Valorant/y.mp4` → learned game `ACE COMBAT 8 WINGS OF THEVE`, code `AC8WOT`, ID `ace_combat_8_wings_of_theve`; `y.mp4` → `VALORANT` (config alias), with no learned row for it; same tree as a `manual` folder → `x.mp4` game `None`.
- [x] S6 NVIDIA folder kind, add path and migration (Q11 dialog rules, Q13): `Catalogue.add_folder(..., kind=)`, the startup conversion, the overlap test for the detection row, and the disabled assignment control for NVIDIA folders in `folder_preview_dialog.py` — check: new tests in `tests/test_folder_assignment.py` (`-k nvidia`) → exact-match conversion keeps folder ID, enabled flag and clip games; subfolder and parent stay manual; single-game root converts with games kept.
- [x] S7 Home: detection row with Add / × (Q11), moved-root wording (Q12), `NVIDIA` source shown in the folder summary (`assignment_summary` → `NVIDIA · Automatic`). Detection reruns on Rescan. — check: offscreen Dark UI tests in `tests/test_ui.py` (`-k "nvidia and dark"`): row visible with a fake detected root; Add registers `kind='nvidia'`; × hides it and persists across a window rebuild; no row when a registered folder overlaps.
- [x] S8 Games page (Q16, Q19): visible renames, every game in the sidebar with source markers, the learned-game identity pane in `game_identity_pane.py` with rename, code edit, Merge into… and Add fields… — check: offscreen Dark UI tests (`-k "games_page and dark"`): learned rows show the identity pane and field-config rows the existing editor; an invalid or duplicate code is rejected with an inline error; merge moves clip counts and the source row disappears; cancelling the confirmation changes nothing; Add fields… then save turns the row into `Fields` with clips kept. Existing Config editor tests pass with only the visible-text assertions updated to the Q19 strings.
- [x] S9 Update `specs/dfsorter-specs-clean.md` §2, §6–§7, §10, §11.1–§11.2 and §17 (Config panel → Games page, "game fields") to describe the registry, learned games, NVIDIA folders and the Games page, matching Decisions Q5–Q20 — check: diff review only.

## Acceptance checks
- [x] `uv run pytest tests/test_game_identity.py tests/test_nvidia.py -q` → all pass.
- [x] `uv run pytest tests/test_core.py tests/test_scanning.py tests/test_folder_assignment.py -q -k "games or learn or nvidia or v11 or merge or rename"` → all pass, and at least one test is selected from each file.
- [x] `uv run pytest tests/test_ui.py -q -k "(nvidia or games_page) and dark"` → all pass.
- [x] `uv run pytest tests/test_config_report.py tests/test_config_editor.py -q -k "not light"` → pass. The diff to existing tests changes only visible strings listed in Q19.
- [x] Real-data probe, read-only: copy `data/dfsorter.db` to `.scratch/2026-12-11-007/`, open it with `Catalogue` + `Registry`, run the Q13 migration and a discovery of `E:\2. Library\Recordings\NVIDIA` against the copy → the NVIDIA folder becomes `kind='nvidia'` with the same folder ID; the ACE COMBAT 8 clip gets a learned game; the VALORANT, Call of Duty, Escape from Tarkov, Counter-strike 2 and Arknights Endfield clip counts equal those at Base (128/86/25/1/3); no new learned rows for those five. Record the output in Execution notes.
- [x] Home in Dark, with a fake detected root and no overlapping folder, shows the detection row aligned with the folder list per `specs/ui-layout-guide.md`. Capture `.scratch/2026-12-11-007/home-detect-dark.png`.
- [x] Home in Dark with a registered NVIDIA folder shows `NVIDIA · Automatic` in its summary. Capture `home-nvidia-folder-dark.png`.
- [x] Games page in Dark: the sidebar with `Fields` and `NVIDIA` rows, a learned game's identity pane, and the Merge confirmation. The pane matches the field editor's typography and spacing per `specs/ui-layout-guide.md`. Capture `games-page-learned-dark.png`, `games-page-fields-dark.png` and `games-merge-dark.png`.

## Out of scope
- Auto-discovery for Medal, Xbox Game Bar, AMD or OBS (F14). Their folders keep working through manual add.
- The Lite edition, plain title field and localization (F13).
- NVAPI/DRS profile enumeration and `fingerprint.db`.
- Learning games from manual folders, subfolder → game mapping (P8, F15), pattern inference, or fuzzy/automatic merging.
- Splitting `config_editor.py` (F6) and renaming the internal `"Config"` panel key.
- Deleting learned games, and making merges undoable.
- Building, tagging or syncing `configs/shipped/`.

## Execution notes

Baseline: `66c3c9fd7c4545af67e28445e940fd0fe8992536`, 2026-12-11. Clean worktree. The changes since `26d8fee` are confined to the plan and index. `uv run pytest tests/test_config_report.py -q` → 3 passed.

- `uv run pytest tests/test_config_report.py tests/test_config_editor.py -q -k "not light"` → 79 passed, 6 failed, 1 deselected. Three `test_long_game_code_survives_creation_editing_and_reload` cases expect one field in a new draft, which currently contains zero. Three other cases hit Windows access denied at the existing atomic YAML replacement (`test_external_edit_resets_only_changed_game_undo_history[manual]`, `[hidden]`, and `test_legacy_comma_aliases_split_on_structured_save`).

- S1: `421a901`. Identity tests: 13 passed.
- S2: `421c2fe`. Catalogue and applicable migration tests: 8 passed, plus v8 migration test: 1 passed.
- S3: `ce7cd54`. Identity and validation-report tests: 18 passed. Baseline and P7 reports regenerated from the owner's configs with a fixed timestamp and identical SHA-256 `6EA5DDA4F78196F5F7AC039FFCEC58737E4F0293AAB0F5185C27ED040FDE4F74`.
- S4: `5347526`. NVIDIA reader tests: 6 passed.
- S5: `05d8fe1`. Learning tests: 4 passed. Existing ingest backfill and nearest-ancestor discovery: 2 passed.
- S6: `0513081`. NVIDIA folder and related assignment tests: 9 passed. Learning tests after kind-aware registration: 4 passed.
- S7: `91b9241`. Dark Home and NVIDIA folder dialog tests: 4 passed. The clarified Q13 applies the ordinary NVIDIA summary to the migrated row, with no migration announcement.
- S8: `d6ed873`. Dark Home and Games tests: 9 passed. Add fields uses a filesystem-safe YAML filename when NVIDIA's display name contains characters such as a colon. Rename and merge retain Editing undo/redo, resolving old names through the registry when applying history.
- S9: `8aa07b9`. Reviewed the functional spec and the affected text and layout guidance for consistency with the approved decisions. `git diff --check` passed.

Acceptance at `6b361b8812326ddd5c1c8b9d1c3114ac8ccfd8cd`, including the final Q14 name-match precedence check:

- `uv run pytest tests/test_game_identity.py tests/test_nvidia.py -q` → 21 passed.
- `uv run pytest tests/test_core.py tests/test_scanning.py tests/test_folder_assignment.py -q -k "games or learn or nvidia or v11 or merge or rename"` → 16 passed, 153 deselected. Selected 5 core, 4 scanning and 7 folder assignment cases.
- `uv run pytest tests/test_ui.py -q -k "(nvidia or games_page) and dark"` → 9 passed, 377 deselected.
- `uv run pytest tests/test_config_report.py tests/test_config_editor.py -q -k "not light"` → 82 passed, 3 failed, 1 deselected. The failures were the three long-code draft expectations already seen on the clean baseline. The three Windows replacement failures did not recur. Q22 acceptance met. Full output is in `.scratch/2026-12-11-007/config-acceptance-final.txt`.
- The probe discovered 190 MP4s on a fresh copy of the catalogue without probing media. Folder ID `a0980c0f681b45f4b95a5549c1a14b97` was preserved when changing `manual` to `nvidia`. The ACE clip became `ACE COMBAT 8: WINGS OF THEVE` (`AC8WOT`, `ace_combat_8_wings_of_theve`), the only learned row. VALORANT, Call of Duty Modern Warfare 4, Escape from Tarkov, Counter-strike 2 and Arknights Endfield retained 128, 86, 25, 1 and 3 clips respectively. The ACE clip accepted a mainline, met export eligibility and used its code in the export title. The live catalogue's SHA-256 did not change. See `.scratch/2026-12-11-007/real-probe.txt`.
- `git diff --check 66c3c9f HEAD` passed. `git diff --exit-code 66c3c9f HEAD -- configs` confirmed no tracked config changes.
- Final guard `08ba296` restricts explicit Add fields folds to targets actually loaded from YAML. `uv run pytest tests/test_ui.py -q -k "games_page_add_fields and dark"` → 1 passed, 385 deselected. This guard affects only Add fields promotion.

Evidence: Dark-mode captures under `.scratch/2026-12-11-007/`: `home-detect-dark.png`, `home-nvidia-folder-dark.png`, `games-page-learned-dark.png`, `games-page-fields-dark.png` and `games-merge-dark.png`. Captured with Qt offscreen and the Windows Segoe UI fonts loaded explicitly.

Follow-ups: The six baseline Config editor failures listed above remain outside P7 per Q22. The existing `test_legacy_path_case_migration` also fails at Base: ingestion removes the missing empty clip. Reproduced with Base code and tests under `.scratch/2026-12-11-007/baseline/`.

Blocked: None. Q21, Q22 and the Q13 clarification resolved the questions raised during execution.

Summary: P7 adds catalogue v11 with learned identities and YAML-backed overlays, NVIDIA discovery and conversion on Home, and the Games page with identity editing, merging and promotion to game fields. The copied real catalogue retained its folder and clip identities and learned the previously unclassified ACE COMBAT 8 game. All feature checks passed, and the Config editor check met Q22 without changes to its existing tests.

### Response to R1 — 2026-12-11

- R1-A [should] fixed in `e3a8e9c`. The Home NVIDIA notice uses the folder list's shared secondary surface. Both text edges align, and the gap between surfaces is 12 px. `uv run pytest tests/test_ui.py -q -k "nvidia and dark"` passed with 4 passed and 382 deselected. Refreshed and inspected `.scratch/2026-12-11-007/home-detect-dark.png`.

## Review

### R1 — 2026-12-11
Verdict: pass
Reviewed: 26d8fee..c1d1f86
Checks run:
- `uv run pytest tests/test_game_identity.py tests/test_nvidia.py -q` → 21 passed. Run by the reviewer at c1d1f86, because the diff touches tests.
- `uv run pytest tests/test_core.py tests/test_scanning.py tests/test_folder_assignment.py -q -k "games or learn or nvidia or v11 or merge or rename"` → 16 passed, 153 deselected (reviewer, c1d1f86).
- `uv run pytest tests/test_ui.py -q -k "(nvidia or games_page) and dark"` → 9 passed, 377 deselected (reviewer, c1d1f86).
- `uv run pytest tests/test_config_report.py tests/test_config_editor.py -q -k "not light"` → 82 passed, 3 failed, 1 deselected (reviewer, c1d1f86; 08ba296 changed `ui.load_game_registry` after the executor's run). The 3 failures are the baseline `test_long_game_code_survives_creation_editing_and_reload[END|ENDF|ABC123]`, so Q22 is met. No new failures.
- Reviewer probe `.scratch/2026-12-11-007-review/probe_rename_merge.py` (temp catalogue, temp NVIDIA tree, real configs read-only). It learns 3 games, renames one, merges one, and rescans after each change. Neither rescan re-learned a renamed or merged game, and clip games followed the rewrites (`Ace Combat 8`, `Palworld`).
- Real-data probe on a copied catalogue: accepted from Execution notes at 6b361b8 (`.scratch/2026-12-11-007/real-probe.txt`). The folder ID was preserved, ACE COMBAT 8 was the only learned row, the five configured clip counts were unchanged, and the live DB hash was unchanged.
- Validation report byte-identity (SHA-256 `6EA5DDA4…`): accepted from Execution notes at ce7cd54. `git diff 26d8fee..HEAD -- configs` is empty.
- Edits to existing tests were reviewed in the diff. They are limited to the v11 `user_version` assertions, the Q19 guidance string, and an autouse fixture that stubs NVIDIA detection. None weakens a test.
- UI: the executor's Dark captures `home-detect-dark.png`, `games-page-learned-dark.png` and `games-merge-dark.png` were inspected against `specs/ui-layout-guide.md`. The app was not relaunched.
Findings:
- **R1-A** [should] `folder_controller.py` `build_nvidia_detection`: the Home detection row has no surface or border. In `home-detect-dark.png` it reads as loose text between the toolbar and the folder list, which use a secondary content surface. Expected: the row reads as one unit, either with the list's secondary surface or as a notice strip. This is the owner's call.
- **R1-B** [note] `config_editor.py` grew from 1,958 to 2,118 lines with the learned-row, promotion and identity-validation plumbing. The pane itself is correctly separate. Add this to F6.
- **R1-C** [note] Edge case: a learned game folded into a YAML config (Q15) whose YAML is later deleted leaves its clips under the config name with no registry game. The next NVIDIA scan re-learns the folder label without reattaching those clips. The overlay is kept, so a later plan could restore it.
- **R1-D** [note] Pre-existing at Base: `test_legacy_path_case_migration` fails (ingestion removes the missing empty clip). This comes from Execution notes and is not caused by P7.
- **R1-E** [note] Patterns: suggest a DFDesign `standards/patterns.md` row, "Find NVIDIA App recordings and game labels offline", pointing to dfsorter `src/dfsorter/nvidia.py` and the GP note `2026-12-11 ShadowPlay Folder Naming` (GallerySettings root, UGCTracker labels, shortName slug).
- No Proposed AGENTS.md rules were recorded.
- Index: R1-B is added to F6; R1-C → F17; R1-D plus the Q22 baseline failures → F16; R1-E → F18.

### R2 — 2026-12-11
Verdict: pass
Reviewed: c1d1f86..72bbd62
Checks run:
- Diff review of e3a8e9c. The row is now a `QFrame` with `contentSurface="secondary"`. The theme rule was widened to `QFrame[contentSurface="secondary"]`. The only other `contentSurface` user is the identity pane's aliases `QListWidget`, so no other widget changes. The row and the folder list share one layout with 12 px spacing, and the margins match the list padding plus the delegate's text inset (run by the reviewer).
- `uv run pytest tests/test_ui.py -q -k "nvidia and dark"` → 4 passed, 382 deselected, accepted from Execution notes at e3a8e9c. Only plan files changed afterwards.
- `.scratch/2026-12-11-007/home-detect-dark.png` inspected: the notice uses the list's subtle surface, its text left edge aligns with the list, and the gap to the list is 12 px (reviewer).
Earlier findings:
- R1-A [should] fixed (e3a8e9c), verified by the diff review and the screenshot above.
- R1-B..E [note] tracked in the index as F6, F16, F17 and F18.
Findings: none.
Owner accepted on 2026-12-11 ("accept, fix R1-A first").
