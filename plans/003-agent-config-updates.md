# P3 — Let agents update game configs alongside the in-app editor
<!-- File plans/003-agent-config-updates.md; ID P3. IDs: DFDesign standards/ids.md. -->

Status: done
Base: 74867e2
Created: 2026-12-06 · Approved: 2026-12-06
> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal
A DFSorter user can hand game-config changes to their own coding agent (Claude Code, Codex or similar) as easily as editing them in the Config page. DFSorter ships a guide that works as an agent skill. Config offers a ready-made agent prompt. A running DFSorter picks up edits made on disk without a manual Reload. After every reload it writes a plain-text validation report, so the agent can check its own work. The in-app editor stays the main, user-friendly way to edit.

## Context
Verified at Base `74867e2`.

- "Open YAML folder" is a plain `action(...)` button in `ConfigEditor.__init__` (`src/dfsorter/config_editor.py:638`) calling `Window.open_configs` (`src/dfsorter/ui.py:1670`), which opens `root/configs/games` with `QDesktopServices`.
- No document describes the YAML format to a user or an agent. `configs/games/README.txt` is repo-only (tracked; not packaged). The format is specified in `specs/dfsorter-specs-clean.md` §7 (around lines 159–305) and enforced by `Registry._load` (`src/dfsorter/config.py:63`) and `config_store.validate_candidate`.
- Loading: `Registry(directory)` (`config.py:36`) collects one error per invalid file into `registry.errors` as `"<file>.yaml: <message>"`, or `"No game YAML files found in <dir>"`. The window builds it at `ui.py:201`; `ClipActions.reload_configs` (`src/dfsorter/clip_actions.py:275`) rebuilds it and refreshes views. `ConfigEditor.reload` (`config_editor.py:1687`) asks `confirm_discard`, then calls `window.reload_configs()` and `refresh_files(select=…)`.
- External changes today: only noticed on manual Reload. `GameFile.save` refuses to overwrite a file whose digest changed on disk (`config_store.py:105`). That guard stays.
- Writers that are DFSorter itself: Config Save (`ConfigEditor.save`, line 1602, then `window.reload_configs()` at line 1639) and Editing's "Tab to add value" registration (`editing.py:449–459`, also ends in `reload_configs`).
- Packaging: `packaging/build-release.ps1` copies `configs/shipped/*.yaml` → `defaults/games` and `configs/tips/*.yaml` → `defaults/tips` (lines 49–50). At startup the frozen app runs `prepare_game_configs` / `prepare_tip_configs` (`src/dfsorter/app_paths.py:35`, `:113`; called at `ui.py:1793–1794`); both return early when not frozen. `ROOT` is the exe folder when frozen, the repo root otherwise (`app_paths.root`). The exe is `--windowed`, so it has no console output.
- Existing menu-button precedent: `folder_controller.py:553` (`QToolButton` with `objectName captureFolderMenuButton`, styled in `theme.py:380–393`). Shared help/action helpers: `widgets.tool`, `config_editor.action`.
- Shipped defaults vs personal configs: AGENTS.md "Portable ZIP Builds"; DFDesign `standards/patterns.md` row "Shipped defaults separate from the user's editable configs".
- Depends on nothing in P2; can run before or after it. If P2 has landed, keep its Config status/help layout.

## Decisions
- Q6 guide: one Markdown file that is also a valid agent skill (owner: Q6a).
  - Source of truth: `resources/agent-skill/dfsorter-game-config/SKILL.md` (tracked). Frontmatter: `name: dfsorter-game-config`, `description: Read and edit DFSorter game configuration YAML files (games, fields, values, aliases, prefixes, inference links, title order). Use when asked to add or change a game, weapon, agent, map or other field value in DFSorter.`
  - Body sections, in order: Where files live (`configs/games/*.yaml`, one file per game; filename normally equals the canonical name; never edit `defaults/` or `configs/default-updates/`); File format (every key from spec §7: `name`, `code`, `aliases`, `command_example`, `fields` with `type` enum/freeform, `multiple`, `prefixes`, `values`, `aliases`, `links`; built-ins `kill: {}` and `clutch: {}`; `display_order` ending with `mainline`; `suggested_fields`); Rules (case-insensitive matching and collisions, stored spelling, code 2–6 uppercase letters or digits, R1–R6 reserved, canonical name and field keys of existing games must not change, aliases target existing values, links use canonical values and no cycles, removing a field keeps clip data); Workflow (edit → save the file → DFSorter reloads within about a second if running → read `configs/validation-report.txt` → fix every listed problem; if DFSorter is closed, the report is written at next start); Updates (DFSorter merges new release defaults into these files; when both sides changed the same setting the local value wins and the conflict is listed in `configs/default-updates/merge-conflicts.txt`); Examples (add a value with aliases to an existing enum field; add an inference link; a complete minimal new game).
  - Every complete game example is in a fenced ```` ```yaml ```` block whose first line is `# example: complete game`; a test loads each one with `Registry` so the guide cannot drift from the loader.
  - Written for an agent reader, imperative and impersonal (no "you").
  - The first line after the frontmatter states: "This file is replaced each time DFSorter starts. Copy it elsewhere before changing it."
  - Packaging copies `resources/agent-skill` → `defaults/agent-skill`. At frozen startup, `prepare_agent_guide()` copies the whole `defaults/agent-skill` tree into `configs/agent-skill`, always overwriting (app-owned). Implement the copy as a pure function `install_agent_guide(source: Path, target: Path)` so it can be tested without freezing. `agent_guide_path()` in `app_paths.py` returns `ROOT/configs/agent-skill/dfsorter-game-config/SKILL.md` when frozen, else `ROOT/resources/agent-skill/dfsorter-game-config/SKILL.md`. Copy failure logs a warning and does not block startup.
- Q7 feedback: file watching with auto-reload, plus a validation report (owner: Q7b).
  - Report path: `<root>/configs/validation-report.txt` (outside `configs/games`, so it never triggers the watcher). Written by a pure function `write_validation_report(registry, directory, path)` in a new module `src/dfsorter/config_report.py`, after the startup `Registry` load (`ui.py:201`) and after every `reload_configs`. Atomic write (temp file + replace), UTF-8. A write failure logs a warning and is otherwise ignored.
  - Format (stable; agents parse it):
    ```
    DFSorter game configuration check
    Checked: 2026-12-06 14:03:12
    Folder: E:\…\configs\games
    Result: 1 problem

    OK       Apex Legends.yaml
    INVALID  VALORANT.yaml: <loader message>
    ```
    One line per `*.yaml` file in sorted name order. Errors not tied to a file go after the file lines as `ERROR    <message>`. `Result: no problems` when clean.
  - Watcher: new module `src/dfsorter/config_watch.py` with a `QObject` owning a `QFileSystemWatcher` on `configs/games` and each `*.yaml` in it. Re-add paths after every event, because editors that save by replacing the file drop the watch. A 400 ms single-shot debounce timer fires at most one check per burst.
  - The check computes `{filename: sha256}` for `*.yaml` and compares it with a snapshot stored on the window. `reload_configs` and the startup load refresh the snapshot, so DFSorter's own Save and Editing registrations never count as external changes.
  - If the snapshot differs and Config has **no dirty draft**: call `window.reload_configs()`. If Config is the current panel, also do what `ConfigEditor.reload` does after its confirmation, keeping the selected game and tab (`refresh_files(select=…)`). The current Editing command text is untouched.
  - If Config **has a dirty draft** (including an unsaved new game): reload nothing and keep the draft. Show in the Config status line (`ConfigEditor.message`, secondary role): "Game configuration files changed on disk. Reload applies them; unsaved edits must be saved or discarded first." If the changed file is the one being edited, Save is blocked by the existing stale-digest guard, as today. After that draft is saved or discarded, run the pending check once.
  - Deleted or newly added files count as changes. An invalid file after reload shows as an "Invalid configuration" row, as it does today.
- Q8 Open YAML folder becomes a split button (owner: Q8a).
  - `QToolButton`, `objectName configYamlButton`, text **Open YAML folder**, `popupMode MenuButtonPopup`; the main part opens the folder as today. Style it as the neutral `action()` button, using theme tokens in `theme.py` (add a rule for the object name, including the menu-arrow section). No local stylesheet.
  - Menu items:
    - **Show game file in Explorer**: runs `explorer.exe /select,"<path>"`. Disabled when no saved file is selected (new unsaved game, or nothing selected).
    - **Open agent guide**: opens `agent_guide_path()` with `QDesktopServices`. Disabled with tooltip "Agent guide not found" if the file is missing.
    - **Copy agent prompt**: copies the prompt below to the clipboard. The Config status line then reads "Agent prompt copied." until the next edit, game switch or tab switch.
  - Prompt text (absolute paths filled in, impersonal, ends ready for the request):
    ```
    Update DFSorter game configurations.
    Guide: <agent_guide_path()>
    Config folder: <root>\configs\games
    Read the guide first. Edit only the YAML files in the config folder. After each change, read <root>\configs\validation-report.txt and fix every problem it lists.
    Requested change: 
    ```
- Q9 defaults: agents and users edit only `configs/games`; the existing three-way merge with release defaults is unchanged and described in the guide (owner: Q9a).
- Headless `--check-configs` CLI: not built (Q7c not chosen).

## Constraints
- YAML schema, `Registry` rules, `config_merge` behavior, `GameFile` save guards and Config history are unchanged.
- Never write inside `configs/games/` except through existing save paths. The report and guide live outside it.
- Do not modify personal `configs/games/*.yaml` or `configs/shipped/*.yaml` content.
- Application text stays impersonal; theme tokens only; Dark-mode UI tests only.
- Do not generate the release ZIP locally (AGENTS.md); verify packaging by reading the script diff.

## Steps
- [x] S1 Write `resources/agent-skill/dfsorter-game-config/SKILL.md` per Q6, plus `install_agent_guide`, `prepare_agent_guide` (wired next to `prepare_tip_configs` at `ui.py:1794`), `agent_guide_path`, and the `build-release.ps1` copy line. — check: new `tests/test_agent_guide.py`: (a) every `# example: complete game` block loads with `Registry` into a temp folder with no errors; (b) frontmatter parses as YAML with `name` and `description`; (c) `install_agent_guide` overwrites an edited target copy.
- [x] S2 `config_report.write_validation_report`; call it after startup load and in `reload_configs`. — check: new tests in `tests/test_config_report.py`: clean folder → `Result: no problems` and one `OK` line per file; one broken file → `Result: 1 problem` and `INVALID <name>: …`; empty folder → `ERROR` line.
- [x] S3 `config_watch` watcher, snapshot, debounce, clean auto-reload and dirty-draft notice with pending reload. — check: new offscreen tests in `tests/test_config_editor.py`: external edit adds a VALORANT weapon value → within 2 s `window.registry` resolves it and the Config list is unchanged in selection; a DFSorter Save does not cause a second reload (count `reload_configs` calls); with a dirty draft, an external edit leaves the draft text intact, shows the notice, and Discard then applies the reload.
- [x] S4 Split button and menu (Show game file in Explorer, Open agent guide, Copy agent prompt), theme rule. — check: tests: menu has the three actions; Show is disabled for a new unsaved game; Copy puts text containing the guide path, the folder path and `validation-report.txt` on the clipboard and shows "Agent prompt copied."; Explorer launch is monkeypatched, asserting the `/select,` argument.
- [x] S5 Specs: `specs/dfsorter-specs-clean.md` §17 (split button, prompt, watcher behavior, report) and the packaging paragraph (around line 42: `defaults/agent-skill`, `configs/agent-skill` overwritten at start, `configs/validation-report.txt`); `specs/ui-layout-guide.md` Config section (split button placement and styling). — check: diff review only.

## Acceptance checks
- [x] `uv run pytest tests/test_agent_guide.py tests/test_config_report.py` → pass.
- [x] `uv run pytest tests/test_config_editor.py -k "external_edit or dirty_draft_external or own_save_no_reload or yaml_menu or agent_prompt"` → pass.
- [x] Manual, dev run (`uv run dfsorter`), Dark: open Config → VALORANT; in a text editor add `Spectre2` to weapon values and save → within about a second, the Fields tab shows it without pressing Reload, and `configs/validation-report.txt` reads `Result: no problems`. Make the file invalid (duplicate value) → the row shows Invalid configuration and the report lists `INVALID  VALORANT.yaml: …`. Restore the file afterwards.
- [x] Config bottom row, Dark, 1400×918: Open YAML folder split button aligned with Revert, same height and neutral styling as other secondary buttons, menu arrow visible, hover/pressed/focus states consistent with `specs/ui-layout-guide.md` buttons rule. Capture to `.scratch/YYYY-MM-DD-003/`.
- [ ] Paste the copied prompt into an agent session with a request ("add Vandal alias 'vd' in VALORANT") → the agent edits `configs/games/VALORANT.yaml` and the report stays clean. Optional owner check; record the outcome in Execution notes.
- [x] `packaging/build-release.ps1` diff copies `resources/agent-skill` into `defaults/agent-skill` (read only; no local ZIP build).

## Out of scope
- Config editor table and helper-text work (P2).
- A headless validation CLI, a JSON Schema, an MCP/named-pipe bridge to the running app.
- Watching `configs/tips/` or settings files.
- Installing the skill into any agent's skills folder automatically.

## Execution notes

Baseline: `add886a`, 2026-12-06. P2 is in review and its merged Config grid is present. The planned paths for loading games, opening the YAML folder and packaging still apply. Existing stale-save protection and Config save selection checks passed (2 cases).

- S1 `1273bfd`. Guide examples, frontmatter and overwrite tests passed (3 cases). Skill Creator validation passed. Reviewed the packaging copy by diff.
- S2 `a073fbd`. Clean, invalid and empty reports passed, together with Config's save/selection test (4 cases). Ruff passed on the affected Python files.
- S3 `b9b1516`. External replacement and subsequent in-place edit, added/deleted YAML, single reload on Save, deferred drafts, stale-save protection, discard history and Editing command retention passed (9 cases). Saving a draft for another game applied the pending external edit in the same reload (1 case). Ruff passed.
- S4 `3d49b65`. Menu actions, paths, disabled states and prompt confirmation passed (2 cases). Native Dark checks confirmed aligned heights, arrow, menu, hover, pressed and focus states.
- S5 `006d5e0`. Reviewed the storage, Config behavior and layout changes. `git diff --check a9ad690 HEAD` passed.

Acceptance: The guide/report command passed (6 cases), and the Config acceptance selection passed (8 cases). Ruff passed on all changed Python files. Reviewed the packaging copy in `git diff add886a HEAD -- packaging/build-release.ps1`.

The native check ran as `uv run python .scratch/2026-12-06-003/verify.py`. It launched the development window in Dark mode at 1400×918 with an isolated copy of shipped configs. It wrote the valid and duplicate values directly to the fixture YAML, captured the menu states, and restored the original fixture. Both reloads and the restored clean report passed. The optional owner check using a separate agent session remains open.

Evidence: `.scratch/2026-12-06-003/split-button.png`, `.scratch/2026-12-06-003/split-button-focus.png`, `.scratch/2026-12-06-003/split-button-menu.png`.

Summary: The portable release includes the game-config guide. Config offers the guide, a copyable agent prompt and an Explorer shortcut. Game YAML reloads after external changes, defers while a draft is dirty and writes a validation report on startup and reload. Personal and shipped game files were untouched.

### Response to R1 — 2026-12-06

- R1-A [should], fixed in `50907d8` per the owner's decision. Applying external YAML changes clears the affected files' current and saved Undo/Redo histories. The run-start Revert baseline and other games' history are preserved. The check applies to manual reload, the watcher, and external changes picked up during an in-app save.
- R1-B [note]. The optional separate-agent trial remains open.
- R1-C [note]. The reusable workflow remains tracked as F7.

Checks: The watcher regression reproduced the fault at `caf8a07`. After the fix, `uv run pytest tests/test_config_editor.py -k 'external_edit or dirty_draft_external or own_save_no_reload or undo_crosses_save or revert_confirmation or discard_keeps_saved_history'` passed 12 cases. The Revert case encountered Windows access denied during atomic file replacement and passed when retried individually. The two focused Editing cases (`external_config_reload_preserves_editing_command` and `named_value_blocks_config_draft_and_retains_history`) passed. Ruff and `git diff --check` passed.

Evidence: Re-ran the reviewer's native Dark probe using an isolated fixture. `AgentMap` stayed in the draft after Undo, the draft stayed clean, and Undo and Redo were disabled. See `.scratch/2026-12-06-003-r1/p3-r1-after-reload-and-undo.png`.

## Review

### R1 — 2026-12-06
Verdict: pass
Reviewed: a9ad690..2dfb75d (P3 commits 1273bfd..2dfb75d)
Checks run:
- `uv run pytest tests/test_agent_guide.py tests/test_config_report.py` → 6 passed
- `uv run pytest tests/test_config_editor.py -k "… external_edit or dirty_draft_external or own_save_no_reload or yaml_menu or agent_prompt"` → passed (21 together with the P2 selection)
- `uv run pytest tests/test_ui.py -k external_config_reload_preserves_editing_command` → 1 passed
- `uv run ruff check` on changed modules → all checks passed
- Diff review: guide content matches Q6 and the loader rules; `install_agent_guide`/`prepare_agent_guide`/`agent_guide_path` as decided; the release script copies `resources/agent-skill` to `defaults/agent-skill`; report format and atomic write as decided; snapshot is taken before `Registry` loads, so DFSorter's own saves don't trigger a second reload; dirty drafts defer with the notice; split button and menu as decided. Moving `prepare_*` after `logging.basicConfig` is a harmless improvement (warnings now reach the log).
- Native Dark probe (`.scratch/2026-12-06-002-003-review/probe.py`): external edit adding `AgentMap` to VALORANT → registry reloaded within 2 s, report `Result: no problems`. Split button aligned with Revert at equal height (`p2-fields-weapon.png` footer).
Findings:
- **R1-A** [should] Undo after an automatic reload can silently revert an agent's edit. Reproduced: save a Config edit to VALORANT, then an external edit adds `AgentMap`, DFSorter auto-reloads, Config Undo → the draft no longer contains `AgentMap`, and Save would write it back without warning. Cause: `load_game` keeps the per-file `histories` across reloads (`config_editor.py`, `load_game`/`refresh_after_external_reload`); manual Reload behaved the same, but P3 makes external reloads routine. Recommended: when `check_external_game_configs` reloads a changed file, reset that file's history and saved history to the reloaded state (as Discard does). Leave Revert's run-start baseline as specified, or show the same "changed on disk" warning before an Undo or Revert crosses an external reload. Owner's call.
- **R1-B** [note] The optional owner check (paste the copied prompt into a real agent session) is still open. Run it once before accepting, if wanted.
- **R1-C** [note] Reusable pattern: shipped agent skill + copy-prompt action + file watcher with snapshot + plain-text validation report, for apps whose configs users may hand to their own agents. Suggest a row in DFDesign `standards/patterns.md` pointing to dfsorter `resources/agent-skill/`, `src/dfsorter/config_watch.py`, `src/dfsorter/config_report.py`. → F7.
Owner decision 2026-12-06: fix R1-A as recommended (reset the reloaded file's history and saved history to the reloaded state when an external change is applied; Revert's run-start baseline unchanged).

### R2 — 2026-12-06
Verdict: pass
Reviewed: caf8a07..ceb2218
Checks run:
- `uv run pytest tests/test_config_editor.py -k "external_edit or dirty_draft_external or own_save_no_reload or undo_crosses_save or revert_confirmation or discard_keeps_saved_history"` → 13 passed
- `uv run pytest tests/test_ui.py tests/test_config_editor.py -k "external_config_reload_preserves_editing_command or named_value_blocks_config_draft_and_retains_history"` → 2 passed
- `uv run ruff check` on changed modules → all checks passed
- Native Dark probe `.scratch/2026-12-06-002-003-review/probe.py` (the R1-A reproduction) → after the auto-reload, Undo leaves the draft clean and `AgentMap` stays in it
Earlier findings:
- R1-A [should] fixed (`50907d8`). `Window.reload_configs` compares the file snapshot before and after loading, treating an in-app save's own digest (`saved_source`, refreshed by `GameFile.save`) as already known. It clears current and saved history only for files changed outside DFSorter. Revert's run-start baseline and other games' histories are kept. This covers the watcher, manual Reload and changes picked up during a save. Verified by `test_external_edit_resets_only_changed_game_undo_history[watcher|manual|hidden]` and the probe.
- R1-B [note] closed by owner acceptance; the optional separate-agent trial was not run.
- R1-C [note] tracked as F7.
Findings: none.

Owner accepted 2026-12-06.
