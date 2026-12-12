# P12 — Lite interface mode: Home, Browse and a reduced Games page

Status: review
Base: 9f1c1eb
Created: 2026-12-12 · Approved: 2026-12-12

> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal
DFSorter gets a second interface mode, **Lite**, chosen in Settings, in the same install and with the same data:
- **Lite shows** Home, Browse and a reduced Games page.
- **Lite hides** Session, Editing, Export, the command bar and YAML editing.
- **Switching back** to Full restores everything, and no data is lost either way.

This is the first of three plans for F13:
- **P12 (this plan):** the mode itself.
- **P13:** editing titles and clips inside Browse, plus the Discard/delete redesign.
- **P14:** wrapping strings and the zh-CN translation.

Lite is not released until P13 lands.

## Context
Verified at 9f1c1eb.

### Pages and navigation
- Navigation and pages come from one list, `["Home", "Browse", "Session", "Editing", "Export", "Config"]`:
  - nav buttons at `src/dfsorter/ui.py:307-313`, where "Config" is labelled **Games**;
  - pages at `ui.py:464-486` (`build_pages`).
- `navigate_panel` (`ui.py:804`) and `panel` (`ui.py:863`) switch pages.

### Window title, settings and Settings dialog
- **Window title** comes from `app_paths.app_identity()` (`src/dfsorter/app_paths.py:79-84`): "DFSorter" frozen, "DFSorter dev source" from source. It is applied at `ui.py:291-292`.
- **Settings** live in `data/settings.yaml` (`ui.py:217`) as `window.settings`. They are validated in `Window.__init__`, for example the theme at `ui.py:233-235`.
- **The Settings dialog** (`src/dfsorter/settings_dialog.py`) has General, Appearance and Video tabs (`:206`, `:247`, `:300`). Command-related preferences:
  - "Type to enter commands while video is paused" (`:111`);
  - "Show ghost expansions for command aliases" (`:115`);
  - "Show rotating Editing tips" (`:119`);
  - "Use separate start positions for Browse, Editing, and Export" (`:71`).

### Settings menu
`build_settings_menu`, `ui.py:494-510`, contains:
- Settings…, Check for updates… and Capture folders…;
- Reset clip metadata… and Edit tag…;
- Delete rejected originals… and Manage unavailable clips…;
- Reset window and panes, and Exit.

### Home and Browse
- **Home** is built by `FolderController.build_home` (`src/dfsorter/folder_controller.py:619-`): capture folders, with Games… at `:640` opening the Config page. The Session overview helpers live in `session_page.py` (`ui.py:1017-1024`).
- **Browse** (`src/dfsorter/browse.py`) is read-only by spec (§10.1, `specs/dfsorter-specs-clean.md:486`): Edit clip… (`browse.py:87`, `edit_clip` → `start_atomic_edit`), inline Share, and Delete source….

### Games page
- The Games page is `config_editor.ConfigEditor` (2,115 lines):
  - the learned-game pane is `game_identity_pane.GameIdentityPane`;
  - YAML games use the fields editor with Identity, Fields, Title & review tabs, plus Save/Revert and the Open YAML folder menu.
- Q4b keeps YAML games loaded in Lite. The registry is unchanged (`config.Registry`, `ui.Window.load_game_registry`).

### Patterns and specs
- No DF project has an interface-mode pattern (`DFDesign/standards/patterns.md`).
- Specs: §9.2 Settings (`:380`), §9.3 Panel Navigation (`:394`), §10 Home (`:458`), §10.1 Browse (`:472`), §17 Games Page (`:1100`).

## Decisions
F13 decisions from the owner, 2026-12-12:
- Q1 Split: three plans, P12 mode, P13 Browse editing, P14 localization (owner: Q1a).
- Q2 Mode switch: a Settings option in the one shared install and ZIP, not a separate build (owner: Q2b). Consequences:
  - there is one ZIP, one updater asset and one data folder;
  - F13's separate CI ZIP is dropped, and Q8 does not apply.
- Q3 Games in Lite: a reduced Games page behind Home's Games… button (owner: Q3a). Scope is Q14.
- Q4 YAML configs in Lite: the shipped and personal configs keep loading. Their games and codes, such as VAL, work in Lite, but fields can't be edited there (owner: Q4b).
- Q7 Lite edits title, game and verdict only. Rating, tag and description stay hidden (owner: Q7a). The editing itself is P13.
- Q9 Identity: in Lite the window title is **DFSorter Lite**, or "DFSorter Lite dev source" from source. Same icon (owner: Q9a, with a shared install per Q2b).
- Q11 Lite Home: capture folders, the NVIDIA suggestion and the clip list stay. The Session overview and Start/Resume session are hidden, and opening a clip goes to Browse (owner: Q11a).

New for this plan, answered by the owner on 2026-12-12 (`ok` = the `*` options):
- Q12 When a mode change applies: a) saved immediately, then a prompt "Restart now / Later", applied on the next start (owner: Q12a). b) the window rebuilds live was not chosen. A restart avoids tearing down an active Session, atomic Editing or Share state mid-flight, and the switch is rare.
- Q13 Default mode: a) the first launch with an empty catalogue asks once, "Lite (recommended for new users)" or "Full"; existing catalogues default to Full (owner: Q13a).
- Q14 Lite Games page:
  - **Learned games** show the Identity tab with code editing and Merge into….
  - **YAML games** are listed read-only: name, code and aliases, with the note "Game fields are edited in Full mode." There are no Fields or Title & review tabs, no Save/Revert and no YAML menu.
  - The "+" New game button is hidden.

  The canonical name is read-only in Lite, while the code is editable (owner: Q14a, following P13-Q22a).
- Q15 Hidden in Lite:
  - the nav buttons Session, Editing and Export, plus their pages, shortcuts and entry points;
  - the command bar;
  - Settings menu → Reset clip metadata… and Edit tag…;
  - Settings → General → the three command preferences and the separate-start-positions option, so only the Browse start position remains.

  Pending P13: Delete rejected originals… and Manage unavailable clips… stay as they are. `navigate_panel` refuses hidden pages, and code paths that would open them, such as `start_atomic_edit` from Browse, are unreachable because their controls are hidden. Browse's Edit clip… button is hidden in Lite until P13 replaces it.
- Q16 Storage: `settings.yaml` key `interface_mode: full | lite`. An invalid or missing value is treated as unset, with Q13 deciding the default. Module `src/dfsorter/interface_mode.py` holds `LITE_PAGES = ("Home", "Browse", "Config")` and `is_lite(settings)`. Source runs may override it with `DFSORTER_INTERFACE=lite|full`, for tests and dev only; the override is not saved.

## Constraints
- **Data.** No catalogue, settings-format or YAML change beyond the one new settings key. Lite never writes YAML and never runs the config editor's save path.
- **Full mode** stays pixel- and behaviour-identical to Base. Existing tests pass unchanged.
- **Release.** No packaging, CI or updater changes; Q2b keeps one ZIP.
- **UI.** Theme tokens and shared widgets only. UI tests run in Dark only.
- **Live data.** Never touch the owner's live `data/dfsorter.db` or `data/settings.yaml`.

## Steps
- [x] S1 `interface_mode.py` (Q16). Settings → General gains an **Interface** row with the selector Full / Lite, placed above the playback group. Changing it saves the setting and applies Q12. The first-run chooser applies Q13. Add the impersonal tooltip "Lite shows Home, Browse and Games only." — check: new `tests/test_interface_mode.py`, covering:
  - settings round-trip and invalid-value handling;
  - the env override;
  - the first-run chooser on an empty catalogue, but not on a populated one.
- [x] S2 Navigation gating in Lite (Q15): hidden nav buttons and pages, `navigate_panel` refusals, the command bar hidden, the Settings menu items hidden, the Settings dialog preferences hidden, and the window title (Q9) via `app_identity` plus the mode. — check: tests for the visible nav set `{Home, Browse, Games}`, that `navigate_panel("Editing")` is a no-op, the hidden menu actions, the title, and that Full has the full nav set.
- [x] S3 Lite Home (Q11): the Session overview and Start/Resume are hidden, and opening a clip from Home's list goes to Browse with that clip selected. — check: a Dark UI test opens a Home clip in Lite and lands on Browse with it selected; the same action in Full is unchanged.
- [x] S4 Lite Games page (Q14): learned games editable per Q14 (a), YAML games read-only with the note, no fields tabs, no Save/Revert, no YAML menu, no "+". — check: a Dark UI test that selects a learned game (the code saves, the name is read-only) and a YAML game (read-only, note shown, no Save). Capture `.scratch/2026-12-12-012-lite-mode/games-{learned,yaml}-lite-dark.png`.
- [x] S5 Spec: add a new §9.6 "Lite interface mode" describing Q2/Q9/Q11–Q16, with one-line cross-references from §9.3, §10 and §17. Add a UI layout guide entry for the Interface row and the read-only YAML game state. — check: diff review. Run `uv run pytest -q tests/test_interface_mode.py` → pass.

## Acceptance checks
- [x] `uv run pytest -q tests/test_interface_mode.py` → pass.
- [x] `uv run pytest -q tests/test_ui.py -k "home_folder_hierarchy_and_summary or history_controls_availability"` → pass, so Full is unchanged.
- [x] `uv run pytest -q tests/test_config_editor.py -k "identity and dark"` → pass.
- [x] Lite, Dark, Home and Browse: the nav shows only Home, Browse and Games, and the window title is "DFSorter Lite dev source". Capture `.scratch/2026-12-12-012-lite-mode/home-lite-dark.png` and `browse-lite-dark.png`, compared against the layout guide's navigation strip and the Home and Browse entries.
- [x] Switching Lite → Full after a restart shows all six pages, and the catalogue is byte-identical before and after the switch on a scratch copy.

## Out of scope
- Editing in Browse, verdict and delete UX, and the per-clip game choice (P13).
- String wrapping, the language setting and zh-CN (P14).
- A separate Lite build, ZIP, icon or data folder (dropped by Q2b).

## Execution notes
Baseline: `71d9d8a`, 2026-12-12. The only changes since Base were the F13 plans and index. The worktree was clean. The specified `test_ui.py` selection passed (2 passed, 391 deselected) and the `test_config_editor.py` selection passed (1 passed, 83 deselected). No interface-mode tests or Lite views existed.
- S1: `40da2ff`. `uv run pytest -q tests/test_interface_mode.py` → 5 passed.
- S2: `de38272`. `uv run pytest -q tests/test_interface_mode.py` → 7 passed.
- S3: `a072eb9`. `uv run pytest -q tests/test_interface_mode.py -k home_opens` → 2 passed, 7 deselected. Home already opened clips in Browse. The same double-click path is shared, with the existing Browse filters in effect. The overview and Session setup already lived on Session, which Lite omits.
- S4: `c2bf672`. `uv run pytest -q tests/test_interface_mode.py -k lite_game_identities` → 1 passed, 9 deselected. The existing Dark Games identity alignment check passed (1 passed, 83 deselected). Captured both Games views with Dark native Windows UI using a scratch catalogue.
- S5: `0734108`. Reviewed the specification and layout guide diff. `uv run pytest -q tests/test_interface_mode.py` → 10 passed.
- Acceptance at `0734108`: `uv run pytest -q tests/test_interface_mode.py` → 10 passed (application code unchanged from `c2bf672`). `uv run pytest -q tests/test_ui.py -k "home_folder_hierarchy_and_summary or history_controls_availability"` → 2 passed, 391 deselected. `uv run pytest -q tests/test_config_editor.py -k "identity and dark"` → 1 passed, 83 deselected. Ruff passed on the changed Python files.
- Evidence: `.scratch/2026-12-12-012-lite-mode/{home,browse,games-learned,games-yaml}-lite-dark.png`. Compared the three-tab navigation strip, capture folder controls, Browse form and identity rows against the layout guide. The native video surface is blank in the Browse widget grab, while the thumbnail and player duration are visible. The capture script confirmed the window title on all four views.
- Restart at `0734108`: `uv run python .scratch/2026-12-12-012-lite-mode/check_restart.py` used **Restart now** on an isolated source copy. The Full process had a new PID and showed all six pages. The catalogue bytes differed at zero-based offsets 27 and 95, as did a standalone reopen of an unchanged scratch catalogue. The hashes were `73d080e67136ff256d91a9f9a694d314f63d47f9008a6eb26fcd600c65e8d20c` in Lite and `c4f9569a8d5a88751d4fa57d8696c1474fcd9383194e59b815eec96d012278d8` in Full.
- Accepted deviation: The coordinator approved identical logical catalogue content in place of file-byte identity. Existing catalogue initialization still writes `PRAGMA user_version = 12` on reopen. SQLite updates the header counters at offsets 27 and 95.
- Restart rerun at `51a3b4c` (same application code): `uv run python .scratch/2026-12-12-012-lite-mode/check_restart.py` → pass. The Lite process (PID 8168) opened a new Full process (PID 36360) with all six pages. Read-only `sqlite3.Connection.iterdump()` comparisons produced identical 63-line dumps (SHA-256 `cb45e759f12aa11a142517232add93ccd850ae9bb0151de182a5a31eafea7bf1`) and `PRAGMA user_version` was 12 in both snapshots. Only bytes at offsets 27 and 95 differed. The SQL dumps are in `.scratch/2026-12-12-012-lite-mode/restart-a862c1bc/{lite,full}.sql`.
- Follow-ups: Opening a Home clip in either mode still honors Browse's independent filters. If the clicked clip is excluded, Browse selects a matching clip instead. The existing filter behavior is preserved pending a separate UX decision.
- Blocked: None.
- Summary: P12 adds the restart-applied mode preference, first-run choice, Lite navigation and read-only YAML identities. Full navigation returns after restart. All acceptance checks passed with the approved logical catalogue comparison. Verification used scratch or pytest temporary data throughout.

## Review

### R1 — 2026-12-12
Verdict: pass
Reviewed: 9f1c1eb..de7cee3
Checks run:
- `uv run pytest -q tests/test_interface_mode.py` → 10 passed (reviewer, at de7cee3). The tests are new, so this re-run adds information.
- Diff reviewed against Q12–Q16 (reviewer). Matches:
  - the setting is saved immediately, with a Restart now / Later prompt; Restart relaunches after the lock is released;
  - the first-run chooser only appears on an empty catalogue without a saved mode;
  - the override applies to source runs only and is not saved;
  - the nav and `navigate_panel`/`panel`/`start_atomic_edit` guards;
  - the Settings menu and Settings dialog items hidden;
  - the title is "DFSorter Lite" / "… dev source".

  On the Lite Games page, learned games have a read-only name, an editable code and Merge into…, with no Fields tab. YAML games are read-only with the "Game fields are edited in Full mode." note, and there is no "+", Save or YAML menu. Full code paths are unchanged apart from the guards.
- `.scratch/2026-12-12-012-lite-mode/overview.png`, inspected (reviewer): the Home, Browse and Games (learned and YAML) Lite views in Dark, with a three-tab nav and the titles as specified. The libmpv error on the Browse capture is a widget-grab artifact.
- Full-mode selections (2 passed) and the identity Dark check (1 passed): accepted from Execution notes at 0734108. Only plan-file commits follow.
- Lite → Full restart with identical 63-line iterdump: accepted from Execution notes at 51a3b4c. Header-only byte differences are allowed under the coordinator's approved deviation.
Findings:
- **R1-A** [should] `clip_library.py:695`: the library search placeholder in Lite still reads "Search or game:VAL agent:Jett kill:>=4", which advertises the command query language that Lite hides. Lite should show a plain placeholder such as "Search clips". This can fold into P13.
- **R1-B** [note] Lite adds about 15 `window.lite` branches inside `ConfigEditor` (now about 2,160 lines). When F6 splits the file, consider a separate Lite games page instead of branches.
- **R1-C** [note] A source-run restart relaunches with `sys.executable -m dfsorter.ui`. When launched with `python.exe` rather than `pythonw.exe`, this may open a console window. Dev only.
- **R1-D** [note] Executor follow-up: a Home clip opened in Browse is replaced by another clip when Browse's independent filters exclude it. This predates P12; decide the UX in P13.
- **R1-E** [note] The Lite Games list still shows "5 fields · 1.4 KB" and the "Fields" source on YAML rows. Consider simpler row text in Lite during P13/P14.
