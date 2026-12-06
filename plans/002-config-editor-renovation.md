# P2 — Renovate the Config editor tables and helper text
<!-- File plans/002-config-editor-renovation.md; ID P2. IDs: DFDesign standards/ids.md. -->

Status: done
Base: 74867e2
Created: 2026-12-06 · Approved: 2026-12-06
> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal
The Config page's Fields tab behaves like a small spreadsheet: tables are as tall as their content, columns fit their text, a field's values and their aliases are edited on the same row, lists can be pasted from Excel or a web page, and several rows can be removed at once. Helper text is short, and one help popover explains how matching works: case is ignored, values keep their stored spelling, and only generated titles are lowercased.

## Context
Verified at Base `74867e2`. Evidence screenshots (Dark, 1400×918, VALORANT): `.scratch/2026-12-06-config-renovation/fields-weapon.png`, `identity.png` (scratch; regenerate with `shoot.py` in the same folder, run natively, not offscreen, because `BlockedCloseBell` fails under `QT_QPA_PLATFORM=offscreen`).

- `src/dfsorter/config_editor.py` (1,738 lines).
  - `Rows` (line 338) wraps a `ConfigTable(QTableWidget)` (line 224) with Add row / Remove row / search / prev-next, plus an optional hint label. **Every table is `setFixedHeight(128)` (line 365)**, so the 27 VALORANT weapons show about 3 rows inside a table scrollbar nested in the Fields `QScrollArea`, while the one-row Prefix aliases table takes the same 128 px. Columns: `setStretchLastSection(True)` only; no per-column sizing.
  - The same long editing instruction exists twice: the table tooltip (line 366) and `ConfigEditor.table_edit_hint` (line 729).
  - Selection is `SingleSelection` / `SelectItems` (lines 352–353). Spec §17 requires only one cell selected across the editor tables at a time (`ConfigEditor.select_table`, line 1051).
  - `build_fields` (line 700): `QSplitter` with the field `QListWidget` on the left (about a third of the width, mostly empty) and a `QFormLayout` in a `QScrollArea` on the right with rows Type, multiple, reserved note, table hint, Prefix aliases (`self.prefixes`), Enum/Named values (`self.values`, 1 column), Value aliases (`self.aliases`, 2 columns Alias | Canonical value), Inference links (`self.links`, 3 columns).
  - Data flow for values/aliases: `select_field` (line 1358) loads `definition["values"]` and `definition["aliases"]` (dict alias → canonical); `capture_field` (line 1446) writes them back; `validate_draft` (line 912) produces per-cell errors (duplicate value, duplicate alias, alias to unknown canonical value); `update_field_rows` (line 1420) sets the Enum/Named values label, tooltip and hint text.
  - Editing's "Tab to add value to config" path calls `ConfigEditor.rebase_named_value` (line 1166) and `break_history_group`; it edits the draft dict, not the tables, but re-renders through `select_field`.
- Known pre-existing failure: a Config sidebar surfaces test fails at Base (index idea F2). Record it in the Baseline and do not count it against this plan.
- Test coupling: `tests/test_config_editor.py` has **58 references** to `editor.values` / `editor.aliases`. They must be migrated explicitly (S3).
- Matching facts the help text must state correctly: matching is case-insensitive (`config.py:18`, `casefold`); canonical values are stored and shown in their configured spelling (spec §7.3); only generated titles are lowercased, by the `lowercase_generated_titles` setting, default on (`config.py:283`). Field names already work as prefixes.
- Shared help control pattern: `settings_dialog.py:276`: `tool("circle-help", text, lambda: QMessageBox.information(...))`, `setAccessibleName`, `set_icon(..., "circle-help", "text_secondary")`.
- Specs: `specs/dfsorter-specs-clean.md` §17 Config Panel (around lines 1068–1130); `specs/ui-layout-guide.md` "Export and Config" (around line 549). No validated values or aliases in shipped or personal configs contain a comma (checked with `.scratch/2026-12-06-config-renovation/commas.py`).

## Decisions
- Q1 split: this plan covers the editor only; the agent-update path is P3 (owner: Q1a). The two pieces are independent and each fits one session.
- Q2 layout: auto-sizing tables plus a merged Values grid (owner: Q2b).
  - Every `Rows` table sizes its height to its rows: minimum 3 visible rows, maximum 12, then it scrolls. Height is recomputed whenever the row count changes. Use the table's own row height, header height and frame, not layout size hints of inputs.
  - Columns: in multi-column tables, every column except the last uses `QHeaderView.ResizeMode.Interactive` with an initial width from `resizeColumnToContents`, applied after rows load, never below the header text width. The last column stretches. Single-column tables just stretch.
  - Fields splitter: the field list gets stretch factor 0 and the detail pane 1. Give the list a 140 px minimum and set an initial left size of 180 px once, on the first show of the Fields tab. The user can still drag the splitter.
  - Values and Value aliases merge into one `Rows` table with columns **Value | Aliases**. Aliases is a comma-separated list (`kj, killjoy`). Whitespace around each alias is trimmed; empty entries are dropped. Commas are therefore not allowed inside an alias. The section label stays **Enum values** or **Named values** by type.
  - YAML is unchanged: `values` list in row order; `aliases` mapping rebuilt by row order then in-cell order. On the first save after this change, the order of alias keys in an existing file may change. That is accepted; the three-way default merge compares mappings by key, so reordering is not a conflict.
  - A row with aliases but an empty Value is an error on the Value cell ("Value is required for these aliases"). Duplicate values (case-insensitive) mark the Value cell. An alias that duplicates any value or any other alias in the field (case-insensitive) marks the Aliases cell, naming the duplicate. The existing collision checks against field names, prefixes and global clip fields still run through `validate_candidate`.
  - Removing a value row removes its aliases with it (they live in the same row). Inference links that use the removed value stay and turn red, as today. Affected-clip counts and confirmation for removing a used value still apply.
  - Prefix aliases and Inference links keep their own tables.
- Q3 spreadsheet behavior: paste, multi-row selection and Delete (owner: Q3a).
  - Selection becomes `ExtendedSelection` of cells, still confined to one table at a time (clicking another table clears the previous table's selection, as now).
  - **Remove row** and the **Delete** key (when no cell editor is open) remove every row that contains a selected cell. This is one Config undo step. Backspace is unchanged.
  - **Ctrl+V** (no cell editor open) with clipboard text: split into lines (drop a trailing empty line), each line into columns by tab. A single line without tabs replaces the current cell's text. Otherwise insert one row per line below the current row (or append if nothing is selected), filling columns left to right; extra columns are ignored, missing ones are empty. In the merged Values grid, a single-column paste fills Value only. One Config undo step per paste. Inside an open cell editor, Ctrl+V keeps normal text paste.
  - Drag-to-reorder still moves one row: starting a drag collapses the selection to the dragged row.
  - No sorting action.
- Q4 helper text: short lines plus one help popover (owner: Q4a).
  - Remove `table_edit_hint` and the long table tooltip. Replace the tooltip with: "Double-click or type to edit · Enter on the last row adds a row · Ctrl+V pastes lines as rows · Delete removes selected rows".
  - One-line hints under sections (impersonal, no "you"):
    - Prefix aliases: "The field name already works as a prefix. Add shorter prefixes, such as wpn."
    - Enum values: "Accepted values, stored with this spelling. Aliases are extra spellings for the same value."
    - Named values: "Optional shortcuts accepted without a prefix. Any other text still works with the field prefix."
    - Inference links: keep the current text, trimmed to one sentence: "A source value fills another field when it is empty; explicit values take priority."
  - Add a shared circle-help button at the right end of the Type row, accessible name "How matching works", tooltip and click dialog with this text:
    "Matching ignores case: JETT, jett and Jett all match the value Jett.\nValues are saved and shown with the spelling in this list.\nWorking titles and generated filenames are lowercased only when Settings → Lowercase working titles and generated filenames is on.\nThe field name works as a prefix (weapon:vandal); prefix aliases add shorter forms.\nAliases are other spellings of a value; they cannot repeat a value, another alias, a field name or a prefix."
    The checkbox label is quoted verbatim from `settings_dialog.py:145` (group "Browse · Editing · Export"); if that label changes, follow it.
- Q5 tips scope: editor helper text only; `configs/tips/*.yaml` is unchanged (owner: Q5a).

## Constraints
- YAML schema, `config_store.GameFile` save behavior (comment and unknown-key preservation, external-change block), Config history, Save/Revert/Discard flows and the Title & review tab stay as they are.
- Reuse `theme.py` tokens and shared widgets; no local stylesheets or hard-coded font sizes (AGENTS.md style rules). Dark-mode tests only.
- Do not touch `configs/games/` or `configs/shipped/` content.
- Application text stays impersonal (AGENTS.md "Application Language").

## Steps
- [x] S1 Auto-height tables and column sizing in `Rows`/`ConfigTable`; Fields splitter sizing. Remove the fixed 128 px height. — check: new test `test_rows_height_tracks_row_count` (0, 3, 8 and 20 rows → heights match 3, 3, 8, 12 visible rows, scrollbar only at 20) and `test_alias_columns_fit_content`; plus existing `-k "active_table_row_is_visible or enter_in_last_row"` pass.
- [x] S2 Spreadsheet behavior: extended selection within one table, multi-row Remove row / Delete, Ctrl+V paste as described in Q3, drag collapses selection. — check: new tests `test_paste_multiline_inserts_rows`, `test_paste_tab_separated_fills_columns`, `test_delete_removes_selected_rows_as_one_undo`, plus existing `-k "row_actions_use_selected_cell or table_search"` pass.
- [x] S3 Merge Values and Value aliases into the Value | Aliases grid (load in `select_field`, save in `capture_field`, per-cell errors in `validate_draft`, labels in `update_field_rows`). Migrate the 58 test references to the merged table; keep each test's intent. — check: `uv run pytest tests/test_config_editor.py -k "not desktop"` limited to the migrated tests; round-trip test: load VALORANT, save without edits, reload → same `values` list and same alias mapping (order aside).
- [x] S4 Helper text: remove duplicated instruction, new one-line hints and tooltip, "How matching works" help button. — check: new test `test_matching_help_explains_case_rules` (button visible for enum/freeform, hidden for kill/clutch; text contains "ignores case" and "Lowercase working titles and generated filenames"); grep confirms no "you"/"your" in changed strings.
- [x] S5 Update `specs/dfsorter-specs-clean.md` §17 (table sizing, merged grid, paste/Delete/multi-select, replace "Only one cell … is selected at a time" with the one-table rule, removal of aliases with their value) and `specs/ui-layout-guide.md` Config section (auto-height 3–12 rows, column sizing, help button placement). — check: diff review only.

## Acceptance checks
- [x] `uv run pytest tests/test_config_editor.py -k "rows_height or alias_columns or paste or delete_removes or matching_help or round_trip"` → all pass.
- [x] Previously passing cases in `tests/test_config_editor.py` that touched values/aliases still pass after migration (run only those, by `-k`).
- [x] Config → VALORANT → Fields → weapon, Dark, 1400×918: Prefix aliases table about 3 rows tall; Values grid shows 12 rows with its own scrollbar; aliases visible on the Operator/Headhunter rows; no two scrollbars inside one table area; field list about 180 px wide. Compare with `fields-weapon.png` and `specs/ui-layout-guide.md` "Export and Config". Capture to `.scratch/YYYY-MM-DD-002/`.
- [x] Same screen, freeform field (Counter-strike 2 → weapon): label reads Named values, hint is the Named values line.
- [x] Copy three lines from a text editor, select a Values cell, Ctrl+V → three new rows below it; Ctrl+Z restores in one step.

## Out of scope
- Agent guide, Open YAML folder menu, file watching, validation report (P3).
- Editing tips in `configs/tips/`.
- Identity and Title & review tab redesign beyond the shared `Rows` sizing they inherit.
- Sorting, column filters, undo inside a single cell editor.
- Splitting `config_editor.py` (track separately if it grows past about 1,900 lines).

## Execution notes

Baseline: `a9ad690`, 2026-12-06. Application code matches `74867e2`. The eight existing active-row, Enter, row-action and search cases passed. `test_config_sidebar_uses_continuous_surfaces[dark]` reproduced the known baseline failure at the sidebar color assertion.

S3 clarification: The existing YAML loader accepts alias keys containing commas. The owner approved splitting these into separate aliases on structured save, subject to normal validation.

- S1 `8830431`. Sizing, columns, active-row visibility and Enter checks passed (11 cases).
- S2 `9feb833`. Paste and Delete/Remove row passed (4 cases), with row actions, search and active-row checks also passing (5 cases).
- S3 `238507c`. Migrated grid, validation, history and round-trip checks passed (22 cases). Editing-side named-value registration and history passed separately (1 case).
- S4 `d1eb8b4`. Matching help, shared selection, inference note, reserved fields and type popup passed (5 cases). A diff search found no second-person pronouns in the new strings.
- S5 `99a6870`. Reviewed Config Panel and Config layout guide changes with `git diff --check`.

Acceptance: The specified `pytest -k` selection passed (13 cases). The migrated cases and Editing registration test passed in S3. `uv run python .scratch/2026-12-06-002/verify.py` passed with native Windows Qt in Dark mode at 1400×918. The freeform check used Escape from Tarkov → weapon because Counter-strike 2 → weapon is an enum in the shipped fixture. Copied three rows from a text editor and verified Ctrl+Z restored the table in one step.

Evidence: `.scratch/2026-12-06-002/fields-weapon.png`, `.scratch/2026-12-06-002/fields-weapon-aliases.png`, `.scratch/2026-12-06-002/fields-named-values.png`.

Follow-up: The pre-existing Dark Config sidebar color assertion remains tracked as F2.

Summary: The Config editor now sizes tables to their contents and supports cell selection, tab-separated paste and grouped row removal. The merged grid retains the YAML schema and saved spellings. Matching help and both Config specifications reflect the editor controls.

## Review

### R1 — 2026-12-06
Verdict: pass
Reviewed: a9ad690..2dfb75d (P2 commits 8830431..add886a)
Checks run:
- `uv run pytest tests/test_config_editor.py -k "rows_height or alias_columns or paste or delete_removes or matching_help or round_trip or external_edit or dirty_draft_external or own_save_no_reload or yaml_menu or agent_prompt"` → 21 passed (P2 and P3 selections together)
- `uv run ruff check` on changed modules → all checks passed
- Diff review of S1–S5 against Q1–Q5: auto-height (3–12 rows), interactive and fit-to-content columns, 180 px field list, ExtendedSelection within one table, Delete/Remove row on all selected rows, Ctrl+V paste (single cell, multi-line, tab columns), drag collapses to one row, Value | Aliases grid with commas as separators, per-cell errors, short hints, matching help with the exact Settings label. Owner-approved deviation (comma alias keys split on save) is recorded.
- Native Dark, 1400×918, `.scratch/2026-12-06-002-003-review/probe.py`: VALORANT → weapon shows 12 value rows with their own scrollbar and no nested table scrollbar; Prefix aliases 3 rows tall; field list about 180 px; agent shows `brim`/`ch` aliases on their rows; help button right of Type; Identity aliases table 3 rows. Captures: `.scratch/2026-12-06-002-003-review/p2-fields-weapon.png`, `p2-fields-agent.png`, `p2-fields-kill.png`, `p2-identity.png`, `p2-fields-weapon-narrow.png`.
- Not rerun: the remaining 59 cases in `tests/test_config_editor.py`; the executor's per-step runs cover the migrated ones.
Findings:
- **R1-A** [note] At 1000×700 the Fields detail pane scrolls horizontally: section hints are clipped mid-sentence and the matching-help button is off-screen (`p2-fields-weapon-narrow.png`). The row-actions line (Add row, Remove row, search, arrows) sets the minimum width. The cramped narrow layout predates P2 (the old field list was wider), so this is a follow-up. → F5.
- **R1-B** [note] `src/dfsorter/config_editor.py` is now 1,953 lines, past the plan's "about 1,900" marker. Split `Rows`/`ConfigTable` and the YAML menu into their own modules in a later plan. → F6.

Owner accepted 2026-12-06.
