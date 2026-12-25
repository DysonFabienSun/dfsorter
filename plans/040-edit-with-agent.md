# P40 — Edit game configs with an agent, made obvious
<!-- File plans/040-edit-with-agent.md; ID P40 (P40 = plans/040). IDs: DFDesign standards/ids.md. -->

Status: ready
Base: 3d0c66a
Created: 2026-12-26 · Approved: 2026-12-26 (owner `picks`, nothing clicked, so the board defaults apply)

> **Executor:** Claude Sonnet for this plan (owner, 2026-12-26), not Codex. Read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order on a `plan/040-edit-with-agent` branch, one commit per step where practical, and tick each step after its check passes. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done. No AI attribution in commit messages.

## Goal
A new FULL user who opens Games sees at once that a coding agent can edit game fields for them. One button explains how it works, takes the request and copies a prompt with every absolute path the agent needs. The agent then also coaches the user: it asks what they play and record, suggests fields and aliases that suit that, and ends by showing what to type in the command bar.

## Context
P3 (`plans/003-agent-config-updates.md`) built the working parts. They stay:
- `src/dfsorter/config_editor.py`: `build_yaml_button` makes the **Open YAML folder** split button (`configYamlButton`) with **Show game file in Explorer**, **Open agent guide** and **Copy agent prompt**. `copy_agent_prompt` already copies absolute paths to the guide, `configs/games` and `validation-report.txt`. It does not name the install folder, the running version, the selected game or a backup rule.
- `resources/agent-skill/dfsorter-game-config/SKILL.md` is the guide. `app_paths.prepare_agent_guide` installs it to `configs/agent-skill/` in releases. `tests/test_agent_guide.py` loads its complete examples.
- `config_watch.GameConfigWatcher` and `ui.check_external_game_configs` reload disk edits after 400 ms, or wait while a draft is dirty. `config_report.write_validation_report` writes the report on start and on every reload.

What is missing:
- **Discovery.** The prompt sits behind a small arrow in the footer of `fields_editor`. Games learned from NVIDIA or Medal show `learned_identity` instead, which has no footer at all. If the first game in the list is a learned one, the feature is not on screen anywhere. README, `docs/` and the FULL tour do not mention it.
- **Undo.** An external change drops the affected game's Undo and Redo (`reset_game_histories`). **Revert** still restores the configuration first loaded in the current run, but nothing covers a change noticed after a restart.
- **Guide.** It explains the format, not how to choose good fields. It omits the field key pattern (`[a-z][a-z0-9_]*`, `config.py` `_load`) and what happens when YAML is added for a learned game (the learned row is folded into it by `load_game_registry`).

Reuse: `widgets.PulsingToolButton` (visibility-aware `QVariantAnimation`), `widgets.PanelHeader` and `ui.page_strips["Config"]` (the Games header, visible for every game type; `add_action` forces a square size), `onboarding.full_tour_steps` (last step is Game fields). Specs: `specs/dfsorter-specs-clean.md` §17, `specs/ui-layout-guide.md` "Export and Games". No existing code reads the Windows animation setting.

Design board: `.scratch/2026-12-26-040-agent-config/01-agent-button/board.html`.

## Decisions
- Q1 Button look: neutral dark fill, cyan to violet gradient outline with a soft glow, `sparkles` icon (owner: Q1a, default). Save stays the main action on the page.
- Q2 Motion: the glow breathes slowly (3 s cycle) until the first copied prompt, then the button rests as a still gradient outline without a glow (owner: Q2a, default).
- Q3 Click: opens a panel that explains the steps and takes the request (owner: Q3a, default). See Q8.
- Q4 Placement: right side of the Games header (`page_strips["Config"]`), so it shows for YAML-backed, learned and invalid games. FULL only. Label **Edit with agent**. The footer split button keeps **Show game file in Explorer** and **Open agent guide**; **Copy agent prompt** moves to the panel so there is one path.
- Q5 Colour: new theme tokens `agent_start` and `agent_end`: Dark `#43B6C3` → `#A897F0`, Light `#087F8C` → `#6B57C8`. Amber stays reserved for focus. The header is 36 px high (`lite_panel_header`): the visible button is 26 px with 5 px above and below for the glow, all painted inside the widget's own rectangle, so its size never changes. The keyboard focus ring uses the shared `focus` token.
- Q6 Reduced motion: when Windows "Animation effects" is off (`SystemParametersInfoW`, `SPI_GETCLIENTAREAANIMATION` 0x1042), the glow is still. Read it when the button is shown; if the call fails, animate. The animation stops while the button is hidden.
- Q7 First use: setting `agent_edit_used` (default false) becomes true on the first copied prompt.
- Q8 Panel: `AgentEditDialog`, a window-modal `QDialog` in a new `src/dfsorter/agent_edit.py`, about 520 px wide. In order:
  1. Title **Edit with agent**, then "A coding agent such as Codex or Claude Code can edit game fields, values and aliases. It runs outside DFSorter and needs access to files on this computer."
  2. **Requested change** (multi-line, optional), placeholder "Example: add the new Valorant agent and shorter weapon aliases". Helper: "Leave it empty for suggestions based on the games played."
  3. Three numbered lines: "Copy the prompt." / "Paste it into the agent." / "Keep DFSorter open. Saved changes load by themselves, and problems are listed for the agent to fix."
  4. With an unsaved draft, a warning line: "Unsaved edits delay changes made by the agent. Save or revert them first."
  5. Footer: link **Open agent guide** (disabled when the guide is missing), **Close**, primary **Copy prompt**.
  Copying keeps the panel open and the button reads **Copied** until the request text changes. The typed request is kept until DFSorter closes. Escape closes the panel.
- Q9 Prompt: always English, plain text, absolute paths, in this form. `Selected game` is omitted when nothing is selected. For a learned game it reads `<name> (code <code>), no YAML file yet`; for a new unsaved draft, `<name>, not saved yet`.
  ```text
  Update DFSorter game configurations.

  DFSorter folder: <ROOT>
  DFSorter version: <version>
  Guide (read first): <guide>
  Editable game files: <root>\configs\games
  Validation report: <root>\configs\validation-report.txt
  Backups: <root>\configs\agent-backups
  Selected game: <name> (<absolute YAML path>)

  Rules:
  - Edit only YAML files in the editable folder.
  - Before the first edit, copy each file to be changed into a new timestamped folder under Backups.
  - DFSorter must be running to refresh the report. After each save, check the report's time and fix every problem it lists.
  - Reply in the language the user writes in. Finish with a short summary and examples of what to type in the command bar.

  Requested change:
  <request>
  ```
  With an empty request the last line is `None given. Follow "Coach the user" in the guide.` Version comes from the same source as the update check; in a source run it reads `source`.
- Q10 Backups: made by the agent, in `configs/agent-backups/<YYYY-MM-DD-HHMMSS>/`. It lies outside the watched folder. DFSorter never reads or deletes it. Add it to `.gitignore`.
- Q11 Guide: add three sections. **Coach the user**, used when no change is given or when asked for advice:
  1. Read the selected game's file, or list the games if none is selected.
  2. Ask at most three short questions: which games matter, what the clips are for (montage, sharing, finding them again), and what the user would want to search by.
  3. Propose a small set of changes and wait for agreement before editing.
  Advice to give: start with two to four fields; use `enum` for short fixed lists such as maps or agents, and `freeform` with named values for long or changing lists such as weapons; give long names a short alias people already say; use `multiple: true` only when a clip often has several; use links only when one value always implies another; put a field in `display_order` only when it helps in a title; keep `suggested_fields` to what is worth filling in every time; set `command_example` to a realistic line. The owner's Tarkov setup is the model: a freeform `weapon` with `multiple`, the prefix `wpn`, and named values such as `mp5sd` with the alias `mp5`. Finish with two or three example command lines.
  **Backups** (Q10 and how to restore). **Games without a YAML file**: create `<Canonical name>.yaml` with the exact name and code shown in DFSorter; the learned entry and its clips join it on reload. Also add the field key pattern and "keep DFSorter open" to the existing Rules and Workflow.
- Q12 After a reload caused by a disk change, the status line on Games shows "Updated from disk: <game names>" (up to three names, then "and N more"). It clears on edit, game switch or tab switch, like the current prompt message. Load errors keep using the existing notification.
- Q13 Tour: the FULL tour's Game fields step gains the sentence "Edit with agent hands the same changes to a coding agent." No extra step, and the tour is not shown again to people who have seen it.
- Q14 README: a short **Editing game fields with an agent** part under Games in both languages: what it does, the three steps, that DFSorter stays open, where the backups go. Add one feature bullet. Re-capture `docs/images/{en,zh-CN}/games.png` with a YAML-backed game selected, using the method in `.scratch/2026-12-18-readme-shots/`.
- Q15 zh-CN strings (planner): Edit with agent 用智能体编辑 · Requested change 修改需求 · Copy prompt 复制提示词 · Copied 已复制 · Copy the prompt. 复制提示词。 · Paste it into the agent. 粘贴到智能体中。 · Keep DFSorter open… 保持 DFSorter 开启。保存的更改会自动载入，发现的问题会列出供智能体修复。 · intro Codex、Claude Code 等编程智能体可以编辑游戏的字段、值和别名。智能体在 DFSorter 之外运行，需要能够访问本机文件。 · placeholder 例如：添加新的 Valorant 特工，并为武器设置更短的别名 · helper 留空则根据常玩的游戏给出建议。 · warning 未保存的编辑会推迟载入智能体所做的更改。请先保存或还原。 · Updated from disk: {names} 已从磁盘更新：{names} · and {count} more 等另外 {count} 个 · tour sentence “用智能体编辑”可将同样的修改交给编程智能体完成。

## Constraints
- The YAML format, loader rules, watcher timing, draft conflict protection and report format do not change.
- DFSorter does not start agents, make network calls for this feature or send anything. It only copies text.
- Never write to `configs/games/` in this repository. It holds the owner's personal configs. Tests and captures use temporary copies.
- No local stylesheets; tokens and rules go in `theme.py`. LITE is unchanged.
- UI text is impersonal American English (AGENTS.md).

## Steps
- [ ] S1 Prompt: `src/dfsorter/agent_edit.py` with a pure `build_agent_prompt(...)` for Q9, and `.gitignore` for Q10. Check: new `tests/test_agent_edit.py` covers a YAML-backed game, a learned game, an unsaved draft, no selection, an empty request, and a root containing spaces and Chinese characters. Every path is absolute.
- [ ] S2 Guide: Q11. Check: `uv run pytest tests/test_agent_guide.py`.
- [ ] S3 Panel: `AgentEditDialog` (Q3, Q8). Check: tests for copy, Copied reset, the kept request, the dirty warning and Escape.
- [ ] S4 Button: the glow button in the Games header, tokens, motion and first-use setting (Q1, Q2, Q4–Q7); move **Copy agent prompt**. Add `sparkles.svg` to `resources/icons` from `node_modules/lucide-static/icons`. Check: tests that it is visible for a YAML-backed and a learned game, absent in LITE, stops animating when hidden or with Windows animation off, and settles after the first copy. Update the two existing YAML-menu tests in `tests/test_config_editor.py`.
- [ ] S5 Status line and tour (Q12, Q13). Check: the external-change tests in `tests/test_config_editor.py`, and the FULL tour test.
- [ ] S6 zh-CN strings (Q15) in `i18n/dfsorter_zh_CN.ts`, and specs §17 and the layout guide. Check: `uv run pytest tests/test_i18n.py`.
- [ ] S7 README in both languages and the two Games images (Q14). Check: diff review; images show the button.

## Acceptance checks
- [ ] `uv run pytest tests/test_agent_edit.py tests/test_agent_guide.py tests/test_i18n.py` → all pass, and the narrowed selections from S4 and S5 pass.
- [ ] Games in FULL, Dark, 150%, English and zh-CN, with (1) a learned game and (2) a YAML-backed game selected: the button is fully visible and matches the board's picked look. Captures in `.scratch/2026-12-26-040-agent-config/`.
- [ ] The same two states in Light, plus the open panel in Dark and Light: no clipped text or halo.
- [ ] End to end on a temporary copy of the app folder: paste the copied prompt into an agent with a one-line request. It reads the guide, makes a backup, edits one YAML file, and the report has a newer time and no problems. Games shows "Updated from disk".
- [ ] `git status` shows no change under `configs/games/` or `configs/shipped/`.

## Out of scope
- Running an agent inside DFSorter, API keys or a chat view.
- An in-app list of backups, or a validator that works while DFSorter is closed.
- Changes to shipped game definitions.

## Execution notes
<!-- Executor only. -->

## Review
<!-- Reviewer only. -->
