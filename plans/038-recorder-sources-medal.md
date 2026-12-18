# P38 — Recorder sources: Medal folder discovery on a shared NVIDIA/Medal registry
<!-- File plans/038-recorder-sources-medal.md; ID P38. IDs: DFDesign standards/ids.md. -->

Status: done
Base: 117c9c6
Created: 2026-12-18 · Approved: 2026-12-18

> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal
DFSorter finds the Medal clip folder automatically, the same way it finds the NVIDIA App folder: Home suggests it, one click adds it, games come from Medal's per-game subfolders, and an existing manual folder at that path is converted quietly. On the code side, NVIDIA and Medal become two entries in one internal recorder-source registry, so a later source (Xbox Game Bar, AMD, OBS) is a registry entry plus a reader rather than another round of `== "nvidia"` branches. The registry is code only, not a user-editable config. Separately, the capture-folder action **Edit capture folder…** becomes **Edit or remove folder…**.

## Context
Verified at Base `117c9c6`.

- **Medal's settings (probed on the owner's machine 2026-12-18).** `%APPDATA%\Medal\store\settings.json` is plain JSON with a top-level `"clipFolder"` string, here `E:\2. Library\Recordings\MEDAL\` (trailing backslash). Under it: `Clips\<Game name>\MedalTV<Game><yyyymmddHHMMSSfff>.mp4` (87 mp4 in 20+ game folders), plus `Edits`, `editor` (working mp4 + json), `Reels`, `Screenshots`, `Temp`, `Thumbnails`, `.Thumbnails`. `store\clips.json` (2.8 MB, 296 entries for 87 files, includes stale and `.mkv` screen recordings under `Clips\Screen Recording`) is not used (Q2). Owner screenshot of the current folder card and context menu: `.scratch/2026-12-18-038-medal-folders/owner-folder-context-menu.png`.
- **Owner's dev catalog** (`data/dfsorter.db`, read-only probe): folders `NVIDIA` (kind `nvidia`), `VAL` (manual) and `E:\2. Library\Recordings\MEDAL\Clips` (manual, automatic, no folder rules; card shows "87 clips · 18 without a game"). Games by source: `nvidia` 8.
- **NVIDIA reader** `src/dfsorter/nvidia.py`: `detect_root(*, gallery_path=None, registry_reader=None)` (line 50), `_json`, `_root` (absolute, resolved), `_warn_once`; metadata `tracker_index(root)` (84) and `display_names()` (100). Driver profiles: `src/dfsorter/nvidia_profiles.py` (`driver_profile_index`, `profile_key`).
- **Kind/source hard-coding** (≈50 sites in `src`):
  - `ui.py:85` imports `detect_root as detect_nvidia_root`; `ui.py:250-251` sets `self.nvidia_root` and calls `catalogue.convert_nvidia_root`; `ui.py:2068` `refresh_nvidia_root()`.
  - `folder_controller.py`: `rescan` (448, refreshes root and row when not quiet), `suggested_nvidia_root` (461), `refresh_nvidia_detection` (472), `dismiss_nvidia_folder` (491, state key `nvidia_dismissed_root`), `add_nvidia_folder` (497), `refresh_folders` sorts NVIDIA first (597) and passes `{"nvidia": True}` to the card data (690), `build_nvidia_detection` (845) builds one `QFrame#nvidiaDetection` with `window.nvidia_detection_{row,title,path,add,dismiss}`. Context menu/More menu share `window.folder_edit_action` "Edit capture folder…" (789).
  - `catalogue.py`: `games.source CHECK(source IN ('nvidia','folder'))` (96); `folders.kind` added by `ALTER … CHECK(kind IN ('manual','nvidia'))` (180-186); `PRAGMA user_version = 12` (187), newer-version guard at 50; connections run `PRAGMA foreign_keys = ON` (448); `learn_game(…, source="nvidia")` (208; scan candidates at 649 use the default); `add_folder` NVIDIA lock (583); `convert_nvidia_root` (602); `update_folder` lock (925); `backup()` (715) writes `data/backups/catalogue-<timestamp>.db`.
  - `folder_mapping.py:16` `folder_decision(…, nvidia=False)`: NVIDIA root-level files get no game unless the root name is a driver profile. `media.py:72` `discover_paths(…, kind=…)` passes `nvidia=kind == "nvidia"` (107) and learns the first relative path part as the game for unresolved NVIDIA subfolders (112).
  - `scanning.py:18` `game_candidates(…, kind)` reads NVIDIA tracker/display names only for kind `nvidia`; `ScanCoordinator.folder` (132) uses rules only for manual folders.
  - `folder_assignment.py:38` `assignment_summary`; `folder_preview_dialog.py:66-79` locked selector and note for NVIDIA; `game_identity_pane.py:24` `GAME_SOURCES`; `widgets.py:1679` `CaptureFolderDelegate._marker_text = "NVIDIA"`, `show_marker = data.get("nvidia")` (1821), tooltip (1844).
  - `onboarding.py:85` `WelcomeOverlay`: one suggestion from `suggested_nvidia_root`, one folder row (`path`, `badge`, `folder_prompt`, `folder_hint`, `add`), `add_detected` → `add_nvidia_folder`, `folder_added` (210).
- **Tests coupled to these names** (case-insensitive match counts): `test_ui.py` 70, `test_scanning.py` 21, `test_nvidia_profiles.py` 20, `test_onboarding.py` 16, `test_color.py` 13, `test_folder_assignment.py` 12, `test_game_identity.py` 9, `test_nvidia.py` 8, `test_folder_mapping.py` 7, `test_core.py` 6, `conftest.py` 3. `conftest.py:36` autouse fixture patches `dfsorter.ui.detect_nvidia_root` → `None`. UI tests patch `dfsorter.ui.detect_nvidia_root` and read `window.nvidia_detection_*`, `data["nvidia"]` (`test_ui.py:172-330`, `3461` for the menu). Onboarding tests build a `SimpleNamespace` folder controller with `suggested_nvidia_root`/`add_nvidia_folder` (`test_onboarding.py:218-266`). `test_color.py` and the HDR override are about NVIDIA filenames and are **not** part of this plan.
- **Spec**: `specs/dfsorter-specs-clean.md` lines 31 (registry ID rule), 79 (catalog version text, stale at 11), 91 (folder context menu), 488 (welcome), 498 (Lite Home), 528-530 (Home marker and suggestion), 617-633 (§11.1), 651 and 664 (§11.2), 1198 (Games source marker). `specs/ui-layout-guide.md` 297 and 587. `README.md` 20, 47, 94 and `README.zh-CN.md` counterparts.
- **Translations**: `i18n/dfsorter_zh_CN.ts`; compile check with `uv run pyside6-lrelease` (as in P20). Existing: "NVIDIA recordings found" 发现 NVIDIA 录像, "NVIDIA now saves to" NVIDIA 现在保存到, "Dismiss NVIDIA recording folder" 忽略 NVIDIA 录制文件夹, "Found automatically from NVIDIA App settings" 已根据 NVIDIA App 设置自动找到, "NVIDIA folders detect games from NVIDIA's folder names" NVIDIA 文件夹会根据 NVIDIA 的文件夹名称识别游戏, "Edit capture folder…" 编辑录制文件夹…, "Remove folder…" 移除文件夹….
- **Pattern**: DFDesign `standards/patterns.md` F18 row (NVIDIA offline discovery) is the precedent for reading recorder settings read-only with warn-once logging.

## Decisions
- Q1 Medal root: the watched folder is `<clipFolder>\Clips`, resolved, and only if that directory exists (owner: Q1a). `Edits`, `editor`, `Temp` and the image folders stay out, since `editor` holds working mp4s.
- Q2 Medal games: the first path part under the root (the Medal game folder) is the game, exactly like NVIDIA's fallback, through the same order as today: registry name → driver profile at the clip's immediate parent → learned label. A first part of `Screen Recording` (casefold match) means no game and is never learned. Mp4 directly in the root get no game. `clips.json` is not read (owner: Q2a). Medal folder names are already Medal's game names; the JSON is undocumented and stale.
- Q3 Home suggestions: one suggestion row per eligible source, stacked above the folder list in registry order (NVIDIA, Medal), each with its own **Add** and **×** (owner: Q3a). Eligibility per source is unchanged from NVIDIA today: root detected, exists, not dismissed for that exact path, overlaps no registered folder. Title "<Source> recordings found", or "<Source> now saves to" when a folder of that kind is already registered.
- Q4 Folder kind `medal`: behaves like `nvidia`. Assignment locked to **Detect from folder names**, folder rules stored but ignored, summary starts with **Automatic**, games learned from unmatched Medal folder labels get games source `medal` shown as **Medal** on Games (owner: Q4a). Games matched through a driver profile keep source `nvidia`, as they do in manual folders today.
- Q5 Folder-card marker: every source folder gets the marker, with its display name as the label (`NVIDIA`, `Medal`, not translated, same radar icon and style) and its own tooltip (owner: Q5a, re-asked after correcting that the marker flags an auto-detected folder, not NVIDIA metadata).
- Q6 Out of scope: `.mkv` discovery and Medal's `clips.json` (owner: Q6a). The welcome window changes only as Q9 says.
- Q7 Startup conversion: for each source with a detected root, convert a manual folder whose normalized path equals that root to the source's kind with automatic assignment, keeping folder ID, path, clips, clip games, enabled/paused state and any stored folder rules (owner: Q7a). On the owner's catalog this converts `MEDAL\Clips`; the next scan can fill the 18 clips without a game from Medal folder names while preserving existing assignments (§11.1 rule).
- Q8 Schema: catalog version 13 rebuilds `folders` and `games` once without the `kind`/`source` CHECK lists; valid values are checked in Python against the registry (owner: Q8a). Future sources then need no migration.
  - Migration runs in `Catalogue.__init__` only when `0 < user_version < 13`: first `self.backup()`, then on a separate connection with `PRAGMA foreign_keys = OFF`, in one `BEGIN IMMEDIATE` transaction, create `folders_new`/`games_new` with the same columns, types, defaults and constraints except those two CHECKs, copy rows, drop the old tables, rename, run `PRAGMA foreign_key_check` (must be empty, otherwise roll back and raise `ValueError`), commit. The existing code then re-creates `folder_path_identity` and sets `user_version = 13`; the newer-version guard becomes `> 13`.
  - New catalogs: `games` is created without the CHECK and `kind` is added without it.
  - Python checks: `add_folder`, `update_folder` and conversion accept only `manual` or a registry kind; `learn_game` accepts only `folder` or a registry kind; otherwise `ValueError`. Older builds refuse a v13 catalog with the existing "requires a newer DFSorter version" message.
- Q9 Welcome window: one folder row per eligible source (same eligibility as Q3) in registry order, each with path, source badge, the source's "Found automatically from …" hint and its own primary **Add folder** button that turns into disabled **Added**. With no eligible source, the single **Choose folder…** row stays as today. **Add another folder…** and the rest of the card are unchanged (owner: Q9a, amended: "suggest all detected sources").
- Q10 Registry shape: new `src/dfsorter/recorder_sources.py` with a frozen dataclass `RecorderSource` and a tuple `SOURCES = (NVIDIA, MEDAL)`; registry order is display order everywhere. Fields:
  - `kind` (`"nvidia"`, `"medal"`, also the games source value), `display_name` (`"NVIDIA"`, `"Medal"`)
  - `detect: Callable[[], Path | None]` (NVIDIA: `nvidia.detect_root`; Medal: `medal.detect_root`)
  - `no_game_folders: frozenset[str]` of casefolded names (Medal: `{"screen recording"}`)
  - `game_metadata: Callable[[Path], tuple[dict, dict]] | None`, returning `(tracker, names)`; NVIDIA wraps `tracker_index`/`display_names`, Medal is `None`
  - translatable strings stored with `QT_TRANSLATE_NOOP` under the context of the call site that shows them, so existing NVIDIA translations keep their contexts: `found_title`, `moved_title`, `dismiss_label` (`folder_controller`); `found_hint` (`widgets`); `locked_note` (`folder_preview_dialog` and `catalogue`, two NOOPs)
  - property `dismissed_state_key` = `f"{kind}_dismissed_root"`, so the existing `nvidia_dismissed_root` keeps working.
  - Helpers: `source(kind) -> RecorderSource | None`, `kinds() -> tuple[str, ...]`, `detect_roots() -> dict[str, Path]` (only detected kinds).
  No config file, no settings, no YAML.
- Q11 Medal reader: new `src/dfsorter/medal.py`, modeled on `nvidia.py`: `detect_root(*, settings_path=None)`. On non-Windows without `settings_path`, return `None`. Path default `%APPDATA%\Medal\store\settings.json`, read with `utf-8-sig`, take `recorder.clipFolder`, falling back to a top-level `clipFolder` only when the nested value is absent or not a string (amended 2026-12-18 during execution, 83437f5: the installed settings nest the key under `recorder`, which the planner's flat probe missed), validate with the same rules as `nvidia._root` (non-empty string, no NUL, absolute), resolve, append `Clips`, return it only if it is a directory. Missing file, bad JSON, missing key, invalid value → `None` with one warning per source per launch (`_warn_once`); no default-path guessing.
- Q12 Window and controller API (replaces the NVIDIA-only names; tests migrate, no compatibility aliases):
  - `ui.py` imports `detect_roots as detect_source_roots`; `window.source_roots: dict[str, Path]` (replaces `nvidia_root`); `refresh_source_roots()` (replaces `refresh_nvidia_root`); startup calls `catalogue.convert_source_root(kind, root)` for each detected root.
  - `FolderController`: `suggested_root(kind, folders)`, `suggested_roots(folders) -> list[tuple[RecorderSource, Path]]`, `refresh_source_detection(folders)`, `dismiss_source_folder(kind)`, `add_source_folder(kind)` (returns the added path like today), `build_source_detection(folder_surfaces)`.
  - `window.source_detections: dict[str, SourceDetectionRow]`, where `SourceDetectionRow(QFrame)` has attributes `title`, `path`, `add`, `dismiss`, object name `sourceDetection`, property `recorderSource=<kind>`. Rows keep today's geometry and styling exactly (margins 15/6/15/6, spacing 8, `contentSurface=secondary`, title `md semibold`, path `sm` secondary).
  - `Catalogue.convert_source_root(kind, root)` replaces `convert_nvidia_root` (same logging text with the display name).
  - Folder card data carries `"source": kind` instead of `"nvidia": True`; the delegate takes marker text and tooltip from the registry.
  - `folder_decision(…, source=None)` replaces `nvidia=`; `discover_paths` and `game_candidates` look up the source by kind. `game_candidates` adds `"source"` to each candidate: `"nvidia"` when a driver profile or CMS ID decided it, otherwise the folder's kind; `catalogue.py:649` passes it to `learn_game`.
  - `conftest.py` autouse fixture patches `dfsorter.ui.detect_source_roots` → `lambda: {}`; tests that need a source patch it with `lambda: {"nvidia": root}` or `{"medal": root}`.
- Q13 Folder order on Home: source folders first in registry order (NVIDIA, then Medal), then manual folders; by path within each group (extends spec 528).
- Q14 Context menu rename: `window.folder_edit_action` reads **Edit or remove folder…**. It is the one shared action, so the More… menu entry changes too (owner request, 2026-12-18; the dialog already holds **Remove folder…**). Menu order and enablement are unchanged.
- Q15 Detection refresh timing: unchanged from NVIDIA. All sources are re-read at startup and on non-quiet Rescan; quiet auto-scans don't re-read.
- Q16 Wording, American English, impersonal. zh-CN written here by the planner (Claude) per AGENTS.md; the executor enters them verbatim and marks them finished:
  - "Medal recordings found" → 发现 Medal 录像
  - "Medal now saves to" → Medal 现在保存到
  - "Dismiss Medal recording folder" → 忽略 Medal 录制文件夹
  - "Found automatically from Medal settings" → 已根据 Medal 设置自动找到
  - "Medal folders detect games from Medal's folder names" → Medal 文件夹会根据 Medal 的文件夹名称识别游戏 (both contexts)
  - "Edit or remove folder…" → 编辑或移除文件夹…
  - "Converted existing capture folder to {source}: {root}" is a log line, not translated.
  - `Medal` and `NVIDIA` are brand names and stay untranslated (badge, marker, Games source).
  - Any other new user-visible string is a stop-and-ask, not an executor translation.

## Constraints
- Recorder settings files are read-only; never write to `%APPDATA%\Medal` or NVIDIA files.
- Existing NVIDIA behavior, strings, translations, dismissal key and marker look stay identical; the HDR override (`color.py`, Settings → Video) is untouched.
- The migration preserves every row and ID in `folders` and `games`; clips, sources and folder_rules are untouched. A backup is taken first.
- No new dependency; no change to `configs/`, `configs/shipped/` or personal game configs.
- UI styling reuses the existing detection row, marker and welcome row styles (AGENTS.md style consistency); no new colors or sizes.
- Tests run offscreen and Dark only, narrowest selection (AGENTS.md).

## Steps
- [x] S1 Add `recorder_sources.py` (Q10) and `medal.py` (Q11) with NVIDIA and Medal entries; nothing uses them yet. New `tests/test_medal.py`: valid `clipFolder` with and without trailing backslash → `<root>\Clips`; missing `Clips` dir, missing file, bad JSON, missing key, relative path → `None` with one warning. New `tests/test_recorder_sources.py`: order, `kinds()`, `dismissed_state_key` for NVIDIA is `nvidia_dismissed_root`, `detect_roots()` omits `None`. — check: `uv run pytest tests/test_medal.py tests/test_recorder_sources.py -q` passes.
- [x] S2 Catalog v13 (Q8): rebuild migration, CHECK-free DDL for new catalogs, Python kind/source checks, guard `> 13`; rename `convert_nvidia_root` → `convert_source_root(kind, root)` (Q7, Q12) and update its callers and tests. Add a test that builds a v12 catalog with the old CHECKs (one NVIDIA folder with rules and clips, one learned NVIDIA game), opens it, and asserts: version 13, a backup file in `backups/`, rows and IDs unchanged, `add_folder(kind="medal")` and `learn_game(source="medal")` succeed, `kind="bogus"` raises `ValueError`, `PRAGMA foreign_key_check` empty. — check: that test plus `tests/test_folder_assignment.py -k "conversion or nvidia_kind or overlapping"` pass.
- [x] S3 Classification and scanning on the registry (Q2, Q4, Q12): `folder_decision(source=…)`, `discover_paths`, `game_candidates` source key, `learn_game` source from candidates, `assignment_summary`, `add_folder`/`update_folder` lock for every source kind, `Screen Recording` exclusion. Tests: a `medal` folder with `Clips\Apex Legends\a.mp4`, `Clips\Screen Recording\b.mp4`, `Clips\c.mp4` → Apex Legends learned with source `medal`, b and c with no game and nothing learned; a profile-matched Medal subfolder still learns with source `nvidia`; existing NVIDIA scanning cases unchanged. — check: `uv run pytest tests/test_scanning.py tests/test_folder_mapping.py tests/test_folder_assignment.py -q` passes.
- [x] S4 Home UI on the registry (Q3, Q5, Q7, Q12, Q13, Q15): `source_roots`, startup conversion loop, `SourceDetectionRow` per source, sort order, card `"source"` data and per-source marker/tooltip, locked note in `FolderPreviewDialog` per kind, `GAME_SOURCES["medal"] = "Medal"`. Migrate `conftest.py` and the `test_ui.py` NVIDIA cases (172-330) to the new names; add Dark cases: Medal suggestion → Add → folder kind `medal`, marker text `Medal`, tooltip "Found automatically from Medal settings"; both sources detected → two rows in NVIDIA, Medal order, dismissing Medal leaves NVIDIA visible and stores `medal_dismissed_root`. — check: `uv run pytest tests/test_ui.py -k "nvidia or medal or source_detection" -q` passes.
- [x] S5 Welcome window rows per eligible source (Q9). Migrate `test_onboarding.py:218-266` to the new controller API; add a case with NVIDIA and Medal both suggested: two rows, each Add calls `add_source_folder(kind)` for its own kind and only that row turns into **Added**; zero suggestions keeps **Choose folder…**; the one-line path and badge alignment assertions hold for each row. — check: `uv run pytest tests/test_onboarding.py -k "welcome" -q` passes.
- [x] S6 Rename the folder action to **Edit or remove folder…** (Q14); update `test_ui.py:3461`. — check: `uv run pytest tests/test_ui.py -k "folder_context_menu or folder_menu" -q` passes (record the exact selection used).
- [x] S7 Translations (Q16): `pyside6-lupdate` over `src/dfsorter/*.py` into `i18n/dfsorter_zh_CN.ts` with the merge heuristics disabled (as in P20), enter the Q16 strings, mark finished, drop the obsolete "Edit capture folder…" entry. — check: `uv run pyside6-lrelease i18n/dfsorter_zh_CN.ts -qm .scratch/2026-12-18-038-medal-folders/check.qm` → 0 unfinished; `uv run pytest tests/test_i18n.py -q` passes.
- [x] S8 Docs: update the spec lines listed in Context so every NVIDIA-only rule that now applies to recorder sources says so (§4 catalog version 13 and the CHECK-free kind/source, §9.6 welcome rows per source, §10 marker/suggestions/order, §11.1 Medal reader and `Screen Recording`, §11.2 locked selector and the renamed action, §17 Medal source marker); `specs/ui-layout-guide.md` 297 and 587; `README.md` and `README.zh-CN.md` lines about automatic discovery and the welcome window. — check: diff review only; `git grep -n "Edit capture folder" -- specs README.md README.zh-CN.md src tests` returns nothing.

## Acceptance checks
- [x] `uv run pytest tests/test_medal.py tests/test_recorder_sources.py tests/test_scanning.py tests/test_folder_mapping.py tests/test_folder_assignment.py -q` → all pass.
- [x] `uv run pytest tests/test_ui.py -k "nvidia or medal or source_detection or folder_context_menu" tests/test_onboarding.py -k "welcome" -q` (Dark) → all pass.
- [x] `uv run pyside6-lrelease i18n/dfsorter_zh_CN.ts -qm .scratch/2026-12-18-038-medal-folders/check.qm` → 0 unfinished.
- [x] `git grep -n -i -E "(==|!=) \"nvidia\"|kind=\"nvidia\"|nvidia=" -- src/dfsorter ":!src/dfsorter/nvidia*.py" ":!src/dfsorter/recorder_sources.py"` → no kind/source branching left outside the registry and readers (HDR override and `nvidia_cms_id` excepted; list any remaining hits with a reason).
- [x] Migration on a copy of the owner's catalog: copy `data/dfsorter.db` to `.scratch/2026-12-18-038-medal-folders/catalog/data/` and open it with `Catalogue` → version 13, three folders with the same IDs, 8 games unchanged, a backup beside it, `foreign_key_check` empty. Never open the real `data/dfsorter.db` with the new code in this check.
- [x] Home, Full, Dark, 1400×950, using the scratch catalog copy with `detect_source_roots` patched to `{"nvidia": <tmp>, "medal": <tmp>}` and empty folders: two suggestion rows stacked in NVIDIA, Medal order, matching the existing NVIDIA row (reference: `specs/ui-layout-guide.md` line 587). Folder cards show `NVIDIA` and `Medal` markers. Right-click menu reads **Edit or remove folder…** / **Pause scanning**. Capture with `widget.grab()` only (no screen grabs) to `.scratch/2026-12-18-038-medal-folders/home-dark.png`, plus the same in zh_CN (`home-dark-zh.png`, msyh.ttc registered for offscreen CJK).
- [x] Welcome card, Lite, Dark, with both sources suggested: two folder rows with `NVIDIA` and `Medal` badges and their hints, path on one line, card centred. `widget.grab()` to `.scratch/2026-12-18-038-medal-folders/welcome-dark.png`.

## Out of scope
- `.mkv` discovery (Medal screen recordings), Medal `clips.json` metadata, `Edits`/`editor` folders.
- Other recorders (Xbox Game Bar, AMD, OBS): F14 stays open for them; this plan only makes them a registry entry later.
- Renaming the `nvidia_cms_id` columns or the NVIDIA HDR override.
- Any user-facing setting to add, remove or edit recorder sources.

## Execution notes
Baseline: c248038, 2026-12-18. Clean worktree at plan commit on top of Base 117c9c6. `uv run pytest tests/test_nvidia.py -q` → 6 passed.

- S1: fdbe8ce, `uv run pytest tests/test_medal.py tests/test_recorder_sources.py -q` → 9 passed.

- S2: 26e82d8, v12, v9, conversion, assignment and overlap selection → 8 passed. Selected legacy migration tests → 7 passed.

- S3: 52b1770, `uv run pytest tests/test_scanning.py tests/test_folder_mapping.py tests/test_folder_assignment.py -q` → 48 passed. The registry records NVIDIA's existing root-profile exception separately from Medal's root behavior.

- S4: 41cad60, `uv run pytest tests/test_ui.py -k 'nvidia or medal or source_detection' -q` → 10 passed, 401 deselected.

- S5: 5bb74ab, with follow-up ea66009 for tab navigation and the Home path-order preservation. `uv run pytest tests/test_onboarding.py -k welcome -q` → 8 passed, 24 deselected with the offscreen host activated for focus assertions.

- S6: 1eeb242, `uv run pytest tests/test_ui.py -k 'home_folder_context or folder_menu' -q` → 3 passed, 408 deselected. The actual test names use `home_folder_context`.

- S7: 5517e36, extraction found 7 new entries and 1 obsolete entry; `uv run pyside6-lrelease i18n/dfsorter_zh_CN.ts -qm .scratch/2026-12-18-038-medal-folders/check.qm` → 1,255 finished, 0 unfinished. `uv run pytest tests/test_i18n.py -q` → 10 passed.

- S8: 9d41dca, rendered source diff reviewed and `git diff --check 117c9c6..HEAD` passed. `git grep -n 'Edit capture folder' -- specs README.md README.zh-CN.md src tests` returned no matches (exit 1).
- Acceptance at 9d41dca: `uv run pytest tests/test_medal.py tests/test_recorder_sources.py tests/test_scanning.py tests/test_folder_mapping.py tests/test_folder_assignment.py -q` → 57 passed.
- Acceptance at 9d41dca: `uv run pytest tests/test_ui.py -k 'nvidia or medal or source_detection or home_folder_context or folder_context_menu or folder_menu' -q` → 13 passed, 398 deselected. The UI and Welcome selections ran as separate commands because one pytest invocation uses only the last `-k` expression.
- Acceptance after 951eeaf's Welcome-only style correction: `uv run pytest tests/test_onboarding.py -k welcome -q` → 8 passed, 24 deselected. The offscreen capture verified both recessed rows.
- Acceptance at 9d41dca: `uv run pyside6-lrelease i18n/dfsorter_zh_CN.ts -qm .scratch/2026-12-18-038-medal-folders/check.qm` → 1,255 finished and 0 unfinished. The exact source-branch grep from Acceptance returned no matches (exit 1).
- Acceptance at 9d41dca: `uv run python .scratch/2026-12-18-038-medal-folders/check-migration.py` migrated the scratch copy from v12 to v13. All 3 folders, 8 games, 331 clips, 331 links and 0 rules compared row for row before and after. The backup was v12 and matched the pre-migration snapshot, and `foreign_key_check` was empty.
- Evidence: `.scratch/2026-12-18-038-medal-folders/{home-dark.png,home-dark-zh.png,home-menu-dark.png,welcome-dark.png}` from `uv run python .scratch/2026-12-18-038-medal-folders/capture.py <en|zh|welcome>` (Home at 9d41dca, Welcome corrected in 951eeaf). Used widget grabs with two empty registered recorder folders and two separately detected roots on isolated copies of the scratch catalog.
- Follow-ups: The pre-existing "No detected games" folder-card text remains English in zh-CN. It was visible in the Home capture.
- Q11 deviation (coordinator-approved, 83437f5): The installed Medal settings store `recorder.clipFolder` and omit the top-level key. Read the nested string first, using the top-level `clipFolder` only when the nested value is absent or is not a string. Retain the read-only file path, validation, Clips suffix and warn-once behavior. The reviewer will amend Q11 under Decisions.
- At 83437f5, the classification and recorder acceptance command above → 61 passed with the nested precedence and fallback regressions. A direct live `medal.detect_root()` returned `E:\2. Library\Recordings\MEDAL\Clips`. `uv run python .scratch/2026-12-18-038-medal-folders/check-conversion.py` used that live root to convert the matching manual folder on a separate scratch copy, preserving folder identity, clips, links and rules.
- Blocked: None.

The shared registry drives recorder discovery, startup conversion, classification, and the Home and Welcome rows. Catalog v13 migration was verified on a copy of the owner's catalog. The folder action and new source text compile in zh-CN. The remaining documentation reconciliation is the reviewer's Q11 amendment.

## Review

### R1 — 2026-12-18
Verdict: pass
Reviewed: 117c9c6..6f726e4
Checks run:
- `uv run python .scratch/2026-12-18-038-review/fk_probe.py data/dfsorter.db .scratch/2026-12-18-038-review/catalog` (copy of the owner's catalog) → version 13; `sources` and `folder_rules` still reference `folders`; inserting a source with a missing folder fails (FK enforced); deleting a folder cascades 53 of 53 sources; `folder_path_identity` index present; 1 backup written (run by the reviewer)
- Acceptance branch grep `git grep -n -i -E "(==|!=) \"nvidia\"|kind=\"nvidia\"|nvidia=" -- src/dfsorter ":!src/dfsorter/nvidia*.py" ":!src/dfsorter/recorder_sources.py"` → no matches (run by the reviewer)
- zh-CN entries for the seven Q16 strings present and finished in `i18n/dfsorter_zh_CN.ts` (run by the reviewer)
- Classification and recorder tests → 61 passed, accepted from Execution notes at 83437f5 (only plan commits after it)
- Home/source UI selection → 13 passed, accepted from Execution notes at 9d41dca (later code commits touch only `medal.py`, `onboarding.py` and their tests)
- Welcome selection → 8 passed, accepted from Execution notes at 951eeaf
- `pyside6-lrelease` → 1,255 finished, 0 unfinished, accepted from Execution notes at 9d41dca
- Catalog-copy migration and live `medal.detect_root()` → `E:\2. Library\Recordings\MEDAL\Clips`, accepted from Execution notes at 83437f5
- Captures inspected (`home-dark`, `home-dark-zh`, `home-menu-dark`, `welcome-dark`); review sheet `.scratch/2026-12-18-038-review/sheet.html`
Findings:
- **R1-A** [note] Folder-card "No detected games" (`folder_controller.py`, `"details": games or "No detected games"`) is untranslated in zh-CN; it predates P38 (executor follow-up). → F43
- **R1-B** [note] Welcome rows place each source badge right after its elided path, so the NVIDIA and Medal badges don't line up across rows (welcome-dark.png). Consistent with the single-row design; align them only if the owner wants. → F44
- **R1-C** [note] The Q11 deviation (nested `recorder.clipFolder`) is correct for the installed Medal; Q11 amended above.
- **R1-D** [note] Suggest a DFDesign `standards/patterns.md` row "Recorder-source registry for auto-detected capture folders": dfsorter `src/dfsorter/recorder_sources.py` plus `medal.py` (settings at `%APPDATA%\Medal\store\settings.json` → `recorder.clipFolder`, clips in `Clips\<Game>`).

Accepted under the owner's pre-approved order (2026-12-18: release as v2.0.2 after this plan).