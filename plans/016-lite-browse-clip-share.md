# P16 — Lite Browse: Clip panel, folded Share bar, one title, three-way verdict

Status: done
Base: f1025e6
Created: 2026-12-12 · Approved: 2026-12-12

> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal
Lite Browse stops being cramped and confusing below the player. A clip has one title, which is also its share name. The verdict is one visible three-way choice (Unsorted, Keep, Delete later) with a key for each. Share folds into a single line that still has its Share button; clicking that line opens the full Share options and folds the clip details out of the way.

This plan runs after P15, which provides `PanelFrame`, header strips and the Browse Preview/Clip panels.

## Context
Verified at f1025e6; P15 changes the surrounding shell but not these controls.
- Design source: art library `D:/1. Workflow/2. Resources (for Projects)/DFS/DFDesign/art/app-themes/dfsorter/`, board `passes/01-surfaces-browse/board.html` (`#Q1d-Q2c-Q3b-Q4b`) and `FEEDBACK.md` → D1 (D1-Q2c, D1-Q3b, D1-Q4b, D1-share-bar, D1-U).
- `BrowsePage.__init__` (`src/dfsorter/browse.py:30–182`). Lite builds `title_code` + `title_input` (`workingTitle`, placeholder **Add a title**, saves on `editingFinished`), a danger `delete_button` (tooltip **Move to Recycle Bin…** in Lite, `delete_source`), and `verdict_buttons` (`ShortcutHintButton` **★ Keep** K and **Delete later** D, roles `keep`/`discard`) plus the note **Unsorted when neither is on**. The Share form is a `QGridLayout`: `custom_title` (row 0), `destination` (480 px) + folder picker + **Share** label + `mode` (140 px) (row 1), then `range_status`, `color_summary`, the encoding line and `share_button`.
- Title ↔ Share coupling: `update_share_title` / `mark_custom_share_title_edited` / `auto_share_title` / `custom_share_title_edited` implement spec §9.6's prefill-and-preserve rule. `share()` (`browse.py:613`) passes `custom=self.custom_title.text().strip()` to `share_clip` and `subtitle=f"{safe_stem(custom)}.mp4"`. `update_share()` (`browse.py:517`) enables Share only with a non-empty custom title, a folder and a valid range.
- Verdict: `toggle_verdict` sets `triage` through `window.set_lite_fields`, toggling off when the same verdict is pressed; `handle_lite_key` maps K and D (ignoring auto-repeat) and Enter/F2 to the title. `Key_U` is unused anywhere in `src/`.
- Fullscreen: `fullscreen_share_button` → `show_share_form()` exits fullscreen and focuses `custom_title`.
- Segmented-control precedent: `periodSegment` QSS (`theme.py`, used in `session_page.py:253`, `settings_dialog.py:153`, `project_export_dialog.py:166`).
- Spec: `specs/dfsorter-specs-clean.md` §9.6 (lines 470–478: title, verdict, filter, deletion) and §10.1 (line 524, inline Share with a required custom title); `specs/ui-layout-guide.md` → "Browse reference" (Lite paragraph, lines around 191–200).
- Tests coupled to these internals: `tests/test_lite_browse.py` (12 references to `custom_title` / `verdict_buttons`; `test_verdict_keys_and_buttons`, `test_share_title_prefill_preserves_manual_text`, `test_lite_immediate_recycle`), `tests/test_ui.py` (28 references, mostly Full Browse `custom_title`, which stays).

## Decisions
From design pass D1 (owner, 2026-12-12: `picks` → Q2c, Q3b, Q4b; follow-up "Expands on click anywhere in that area except the button … fold the main metadata above"; U = yes) and planning questions (owner: `ok` to all recommendations). Numbering continues from P15.
- D1-Q2c Layout: full-width **Clip** panel, then a separate **Share** bar panel, below the Preview panel.
- D1-Q3b One title: Lite has no separate custom-title field. Share's name is the clip title, with a one-off rename.
- D1-Q4b Verdict: one three-way switch **Unsorted · ★ Keep · Delete later** with U, K and D hints inside; the "Unsorted when neither is on" note is removed; immediate delete moves to the Clip panel's ⋯ menu.
- D1-share-bar: a click anywhere on the folded bar except its Share button expands it; expanding folds the Clip panel's details.
- D1-U: U sets Unsorted.
- Q5 Clip fold (owner: Q5a): while Share is expanded, the Clip panel shows only its title row (code + title input, still editable); the filename row and the verdict switch are hidden. They return when Share folds.
- Q6 Fold back and memory (owner: Q6a): clicking the bar's top row again (anywhere except the Share button) folds it; a successful Share submission folds it. The expanded state persists across clip changes and page switches for the running session and starts folded at every application start. It is not saved to settings.
- Q7 Untitled clips (owner: Q7a): Share requires a name. The effective share name is the rename override if set, otherwise the title input's current text, trimmed. If it is empty, Share is disabled with tooltip **Add a title or rename** and the folded bar shows **No title** in muted text where the name goes.
- Q8 Verdict keys (owner: Q8a): K sets Keep, D sets Delete later, U sets Unsorted. Pressing the key or clicking the segment for the current verdict does nothing (no history entry). Auto-repeat is ignored. Each change records one edit in the clip's existing undo history, as today. Keys work with focus outside text fields only, as today.
- Q9 Full Browse (owner: Q9a): unchanged apart from P15's panels; it keeps its trash button, custom title and form.

### Clip panel (Lite)
- Header strip **Clip** (from P15). Strip action: a ⋯ ghost tool button (the `ellipsis` icon already in `resources/icons`; tooltip and accessible name **More clip actions**) opening a menu with one item, **Move to Recycle Bin…**, which calls the existing `delete_source` flow unchanged. The item is disabled when the source is unavailable or activities are busy (same rule as today's button). The square danger trash button is removed in Lite.
- Spacing (owner Q12a, 2026-12-12, after "immensely claustrophobic"): the Clip panel body uses P15's amended 12 px padding on all sides and 8 px between rows; the Share bar's expanded body uses the same 12 px padding and 8 px row gaps.
- Row 1: muted game code + title input (unchanged behaviour: Enter saves and returns focus to the player, Esc restores, focus-out saves, F2/Enter focuses). The title reads as a heading editable in place (Q12a): 15 px semibold, no border or fill at rest (transparent background, 1 px transparent border so text does not shift), `border_default` border with `surface_control` fill on hover, the 2 px `focus` border on focus; placeholder **Add a title** muted. Styled through a shared QSS role in `theme.py` (e.g. `QLineEdit[inlineTitle="true"]`), not a local stylesheet.
- Row 2: source filename (`secondary`).
- Row 3: verdict switch: three checkable segments in an exclusive group, styled with the `periodSegment` pattern (shared radius on the outer ends, no gaps). Labels and hints: **Unsorted** U, **★ Keep** K, **Delete later** D, via `ShortcutHintButton`. **Delete later** has a 14 px `trash-2` icon before its label. Checked styles reuse the existing roles: Unsorted = pending treatment (pressed surface, strong border, secondary text), Keep = `keep`, Delete later = `discard`. Disabled when no clip is loaded. Tooltips: **Unsorted · U**, **Keep · K**, **Delete later · D**.

### Share bar (Lite)
- Its own panel, no header strip; the top row is the header. Height 40 px. Contents left to right: label **SHARE** (strip type: 11 px / 600 / uppercase / muted), range text (**Whole clip** or **Selected range · mm:ss–mm:ss**), a muted →, the output folder elided in the middle (full path in the tooltip), a muted ·, the effective name in 12 px mono (JetBrains Mono when installed, else Consolas; no bundled fonts) with a muted `.mp4` (or **No title** muted), stretch, the existing `share_button` (primary, existing states: Share / Share in progress / Shared), and a 16 px chevron (down when folded, up when expanded; accessible name **Show share options** / **Hide share options**).
- The whole top row except `share_button` is one click target that toggles expansion; the chevron is a focusable tool button doing the same, so the bar works from the keyboard (Space/Enter on the chevron).
- Expanded body, in rows with shared label column (labels `text_secondary`, 84 px column): **Folder** [`destination`, stretching] [folder picker]; **Range** [`mode`, 150 px] [`range_status` text]; **Saves as** [effective name, mono 12 px, `.mp4` muted] [pencil tool button **Rename this share**] and, while an override is active, [↺ tool button **Use clip title**]; then `color_summary` (HDR only) and the encoding line **H.264 MP4 · All audio tracks mixed to stereo AAC**, both tertiary (`muted`, 12 px). The fixed 480 px folder width does not apply in Lite.
- Rename: the pencil swaps the name label for a `QLineEdit` prefilled with the effective name, focused with all text selected. Enter or focus-out commits: a value that is empty or equal to the current title clears the override, otherwise it becomes the override. Esc cancels. The override is cleared on clip change. It is never written to the catalogue.
- The fullscreen Share button in Lite exits fullscreen, expands the bar and focuses `share_button`.
- Share submission uses the effective name exactly where `custom` is used today (`share_clip(custom=…)`, job subtitle). Saving the title first: clicking Share while the title input is modified saves the title (as focus-out does today) before submitting.

### Amendment after R2 (owner, 2026-12-13)
From the owner's review of the running app ("title and the tag … a little too spaced apart"; "some way to convey … that it can be clicked on"; Share name "misaligned and too high up"; "too much space between the name of the textbox … and the actual selection") and board `.scratch/2026-12-13-p16-review/p16-inline-title/board.html` (`picks` → Q1c, Q2c, Q3a; follow-up: "a and b have the textbox so close to the tag (cs2), and it's just unacceptable"). Plan IDs continue the numbering.
- Q14 Edit cue (board Q1c): the inline title keeps no frame at rest. A 14 px `pencil` icon (already in `resources/icons`), tinted `text_muted`, sits 6 px after the end of the title text, or after the placeholder **Add a title** when untitled. It is a child of the title input (so hovering it is hovering the title and the hover frame shows, as today), `NoFocus`, tooltip and accessible name **Edit title**; clicking it focuses the title with the cursor at the end. It is visible at rest and on hover and hidden while the title has focus. When the text reaches the field's right edge, the pencil pins to the right inside the padding and the input reserves that space with a right text margin so text never runs under it. The hover and focus states stay as Q12a. (Deviation from the board, by the coordinator: the board hid the pencil on hover, but the pencil is inside the hover area and would vanish under the pointer.)
- Q15 Code–title gap (board Q2c, adjusted by the owner's follow-up): the Lite title row spacing becomes 6 px (from 12). The hover/focus frame then starts 6 px after the game code and the title text sits 15 px after it (from about 21 px). Title padding and frame are unchanged, so the text does not shift between states.
- Q16 Share labels (board Q3a): the expanded Share body's label column fits the widest label (**Saves as**) instead of a fixed 84 px, with 12 px between the label column and the controls. Row gaps stay 8 px.
- Q17 Mono name baseline (bug, no choice): the effective name in 12 px mono and its muted `.mp4` share one text baseline with the surrounding Segoe UI text, in the folded bar (`ShareBarSummary`, which today centres each run on its own font's height) and in the expanded **Saves as** row (aligned with the **Saves as** label's baseline). Draw from a common baseline rather than `AlignVCenter` per font.

## Constraints
- Full Browse behaviour and tests stay as they are (Q9a).
- Catalogue schema, undo history format, Share encoding, filename sanitisation, collision handling and the Delete marked footer are unchanged.
- Card glyphs and the Clips filter terms (Unsorted / Keep / Delete later) are unchanged.
- Use P15's `PanelFrame` and theme tokens; no local colour stylesheets.
- Application language stays impersonal (AGENTS.md).

## Steps
- [x] S1 Verdict switch. Build the three-way switch in place of `verdict_buttons` and the note; add U; change K/D to set-only (Q8a); keep `verdict_buttons` as a dict keyed `None`/`"keep"`/`"discard"` so tests can address segments. Update `test_verdict_keys_and_buttons` and add cases for U, repeated K (no history entry) and segment clicks. — check: `uv run pytest tests/test_lite_browse.py -k "verdict"` passes.
- [x] S2 Clip panel actions. ⋯ menu with **Move to Recycle Bin…**; remove the Lite trash button; enabling rules as today. Update `test_lite_immediate_recycle` to trigger the menu action. — check: `uv run pytest tests/test_lite_browse.py -k "recycle"` passes.
- [x] S3 One title. Remove Lite's `custom_title` row and the prefill/preserve state (`auto_share_title`, `custom_share_title_edited`, `update_share_title`, `mark_custom_share_title_edited`) from the Lite path; add the effective-name logic, the rename override and the Q7 rule; route `share()` and `update_share()` through the effective name in Lite. Replace `test_share_title_prefill_preserves_manual_text` with tests for: name follows the title live, override sticks across title edits, override clears on clip change, empty name disables Share with the tooltip, Esc cancels a rename. — check: `uv run pytest tests/test_lite_browse.py -k "share or title"` passes; `uv run pytest tests/test_ui.py -k "browse and share and not light"` still passes (Full).
- [x] S4 Share bar. Folded row, expanded body, toggle targets, Clip fold (Q5a), fold after a successful submission, session-only memory (Q6a), fullscreen Share path. Add tests: click on the row expands, click on `share_button` does not toggle, successful submission folds, state survives a clip change, Clip filename/verdict hidden while expanded. — check: `uv run pytest tests/test_lite_browse.py -k "share_bar"` passes.
- [x] S5 Specs. Rewrite `specs/dfsorter-specs-clean.md` §9.6 lines 470–478 (title is the Share name with a one-off rename; three-way verdict with U/K/D set semantics; Share bar) and add a Lite exception to §10.1's inline Share paragraph; rewrite `specs/ui-layout-guide.md` → Browse reference Lite paragraph to the Clip panel / Share bar layout above. — check: diff review only.
- [x] S6 Captures under `.scratch/2026-12-12-016-lite-browse/`. — check: images present and reviewed.
- [x] S7 Title cue and gap (Q14, Q15). Pencil child button, positioning on text change, resize and font change, right text margin, focus hiding, click-to-focus; title row spacing 6 px. Add tests: pencil visible at rest, hidden on focus, click focuses the title; pencil stays inside the field for a long title; untitled places it after the placeholder. — check: `uv run pytest tests/test_lite_browse.py -k "title"` passes.
- [x] S8 Share rows and baseline (Q16, Q17). Fit-to-label column with 12 px spacing; common-baseline drawing in `ShareBarSummary`; baseline-aligned **Saves as** name. Add a test that the summary's name and folder runs share a baseline (compute it from the paint geometry or font metrics the widget uses), and one that the label column is narrower than 84 px. Update `specs/ui-layout-guide.md` (Lite Browse paragraph) for Q14–Q16. — check: `uv run pytest tests/test_lite_browse.py -k "share_bar or share"` passes.
- [x] S9 Recapture with the existing script: Dark and Light (a) at rest, hover and focus, Dark (b) expanded, Dark (d) untitled, Dark 1100 × 720. Pixel-check in the captures that the mono name's glyph bottoms (no descenders, e.g. "loadout") sit on the same row as the adjacent Segoe UI text's ("Whole clip"), folded and expanded. — check: images present and reviewed; result recorded.

## Acceptance checks
- [x] `uv run pytest tests/test_lite_browse.py` → all pass.
- [x] `uv run pytest tests/test_ui.py -k "browse and not light"` → all pass (Full Browse unchanged).
- [x] Captures, Lite Browse, Dark, 1400 × 918: (a) Share folded, clip titled, Keep active; (b) Share expanded with Clip folded to its title row; (c) rename active with override and ↺ shown; (d) untitled clip, **No title** in the bar and Share disabled. Light capture of (a). Capture (a) also with the pointer over the title and with the title focused, showing the at-rest, hover and focus states of the inline title (Q12a). Each matches board `#Q1d-Q2c-Q3b-Q4b` for structure, with the exact text above.
- [x] Lite Browse at a 1100 × 720 window: the folded bar elides the folder first, then the name; `share_button` and the chevron are never clipped; the verdict switch is not clipped.
- [x] Keyboard only, Lite Browse: U, K and D change the verdict and card glyph; Tab reaches the chevron and Space toggles the bar; Ctrl+Z undoes the last verdict change.

## Out of scope
- Full Browse redesign.
- Saving the Share bar state across restarts.
- Localization of the new strings (P14 wraps them afterwards).

## Execution notes

Baseline at `85e4770`, 2026-12-12, with a clean worktree. `uv run pytest tests/test_lite_browse.py tests/test_ui.py -k '(lite_browse or browse) and not light'` returned 67 passed, 7 skipped and 346 deselected. P15 had already introduced the Clip and Preview frames and the 12 px body padding. The P15 native capture measured a 1287 × 720 client window in response to a 1100 × 720 request.

- S1 (`269adb4`): `uv run pytest tests/test_lite_browse.py -k verdict` returned 3 passed and 18 deselected. Verified set-only keys and segments, hint and verdict glyph changes, ignored auto-repeat, and one undo entry per change.

- S2 (`a104851`): `uv run pytest tests/test_lite_browse.py -k recycle` returned 3 passed and 19 deselected. The coordinator confirmed that the plan's description of existing behavior was wrong about busy activities. The menu checks availability and activity state upon opening and retains the existing deletion-handler guard.
- S3 (`4b16742`): `uv run pytest tests/test_lite_browse.py -k "share or title"` returned 5 passed and 19 deselected. `uv run pytest tests/test_ui.py -k "browse and share and not light"` returned 4 passed, 2 skipped and 393 deselected.
- S4 (`3941262`): `uv run pytest tests/test_lite_browse.py -k share_bar` returned 5 passed and 24 deselected. Fullscreen Share focuses Share when enabled and falls back to the chevron when Share is disabled, so its options remain keyboard-accessible.
- S5 (`fcf195f`): Reviewed the specification diff and ran `git diff --check`. The main spec defines Lite behavior and the layout guide documents the visual arrangement, sizing and states.
- S6 (`a2eef98`): Native capture review exposed a missing verdict icon, premature folder elision and a narrow rename editor. Corrected all three and recaptured the ten screenshots. The coordinator confirmed that Dark-only applies to tests and requested Light at-rest, hover and focus captures as well.

**Acceptance results**

- `uv run pytest tests/test_lite_browse.py` at the final code state (`a2eef98`): 29 passed in 15.33 s.
- `uv run pytest tests/test_ui.py -k "browse and not light" -rs` with the completed Full behavior at `3941262`: 46 passed, 7 desktop-only skipped, 346 deselected in 79.90 s.
- `uv run pytest tests/test_ui.py --desktop -m desktop -k "browse and not light" -rs` with the same Full behavior: all 7 desktop cases passed, 392 deselected in 18.20 s.
- `uv run python .scratch/2026-12-12-016-lite-browse/capture_lite_browse.py` at the final code state: ten captures with the P15 fixture. Checked native U/K/D and card glyphs, Ctrl+Z, Tab/Space on the chevron, and the fullscreen Share exit and focus. Verified title colors at rest, hover and focus by pixel checks in both themes. The hover captures position the cursor and hold Qt's hover flag through the widget grab.
- With Share folded at an actual 1100 × 720, the video and its viewport are both 311 px high. The folder elides before the filename. The Share button, chevron and all verdict segments fit. The minimum Lite Browse client width is 890 px folded or expanded, with minimum heights of 553 px and 635 px respectively. At 890 × 720 the folded video is 224 px high. The expanded folder input measures 271 px at that width. P15's R3-B reference was approximately 200 px of video at its 1287 × 720 minimum-width window.

**Evidence** under `.scratch/2026-12-12-016-lite-browse/`

- Dark at 1400 × 918: `dark-folded-keep.png`, `dark-title-hover.png`, `dark-title-focus.png`, `dark-expanded.png`, `dark-rename-override.png`, `dark-untitled.png`.
- Light at 1400 × 918: `light-folded-keep.png`, `light-title-hover.png`, `light-title-focus.png`.
- Small and minimum window evidence: `dark-small-1100x720.png`, `measurements.json`. Reproduction script: `capture_lite_browse.py`.

**Summary** Lite Browse uses the Clip title and a temporary Share override, a three-way verdict switch and a separate collapsible Share panel. Full Browse checks passed in both offscreen and native Qt. Open blockers: none. Follow-ups: P14 localization remains outside P16.

### Response to R1 — 2026-12-13

- **R1-A** [should] fixed in `658ec3d`. At baseline `72eb599`, the 1100 × 720 evidence showed a bare ellipsis for the folder. The folded summary now keeps the last folder segment before eliding the filename, with right elision for a segment that exceeds the available space. Both tooltips still show the full values.
- Dark/offscreen checks at `658ec3d`. `uv run pytest tests/test_lite_browse.py::test_share_bar_keeps_last_folder_segment_before_eliding_name` passed (1 passed). `uv run pytest tests/test_lite_browse.py -k share_bar` passed (6 passed, 24 deselected).
- `uv run python .scratch/2026-12-12-016-lite-browse/capture_lite_browse.py --small-only` refreshed `dark-small-1100x720.png` and `measurements.json`. At 1100 × 720, the bar shows `…\Final clips` and `Park operator loadout and squad ext….mp4`. The Share button, chevron and verdict segments fit, and the video viewport measures 311 px.

### Amendment (S7–S9)

- Baseline at `771c9e2`, 2026-12-13, with a clean worktree. `uv run pytest tests/test_lite_browse.py -k "title or share"` returned 11 passed and 19 deselected.
- S7 (`ad8e388`). `uv run pytest tests/test_lite_browse.py -k "title"` returned 5 passed and 27 deselected.
- S8 (`52b757f`). `uv run pytest tests/test_lite_browse.py -k "share_bar or share"` returned 11 passed and 23 deselected. The expanded label column measured 44 px, with 12 px before its controls.
- S9 (this commit). `uv run python .scratch/2026-12-12-016-lite-browse/capture_lite_browse.py` refreshed ten captures and `measurements.json` in the same folder. Reviewed Dark and Light at rest, hover and focus, and Dark expanded, rename, untitled and 1100 × 720. At 1100 × 720 the Share button, chevron and verdict switch fit, the folder retains its final segment, and the video viewport is 311 px high.
- At 1400 × 918 in Dark, the descender-free portion of **Whole clip** and **loadout** both ended on pixel row 867 in the folded bar. **Saves as** and **loadout** both ended on row 838 in the expanded form. Rows are zero-based from the top of each PNG.
- With Q15's specified frame and padding, the title frame begins 6 px after the code and its styled contents begin 15 px after the code. Qt adds a 2 px line-edit text inset, so the measured text origin is 17 px after the code and the first visible title pixel is 18 px after it. This is the only measurement difference from the plan.

### Response to R3 — 2026-12-13

- **R3-A** [must] fixed in this commit. The Folder, Range and Saves as rows each set an explicit 8 px control gap. The layout test checks the Range row and the 12 px label-column gap.
- `uv run pytest tests/test_lite_browse.py -k "share"` returned 11 passed and 23 deselected in 9.04 s in Dark mode with offscreen Qt.
- `uv run python .scratch/2026-12-12-016-lite-browse/capture_lite_browse.py` refreshed ten captures and passed the script's native keyboard and fullscreen Share checks. Visually verified the gaps beside the folder picker and range summary in both `dark-expanded.png` and `dark-rename-override.png`, beside the rename pencil in the expanded view, and beside the reset button in the rename editor.

## Review

### R1 — 2026-12-13
Verdict: pass
Reviewed: 85e4770..d232815
Checks run:
- `git status`, `git log --oneline 85e4770..HEAD`, `git diff 85e4770..HEAD --stat` → clean tree; seven commits (S1–S6 plus the status commit); changes limited to `browse.py`, new `browse_share.py`, `theme.py`, `ui.py`, `widgets.py`, `tests/test_lite_browse.py`, both specs, plan and index. No scratch or root files committed (run by the reviewer).
- `git diff 85e4770..HEAD -- tests/test_lite_browse.py` → `test_share_title_prefill_preserves_manual_text` replaced as S3 requires by name, rename, focus-out/reset, Share bar, range summary, submission and recycle-menu tests; no other coverage removed (run by the reviewer).
- `git diff 85e4770..HEAD -- src specs | rg "\b(you|your)\b"` on added lines → no matches (run by the reviewer).
- `uv run python .scratch/2026-12-12-016-review/probe_title.py` (native, Light, 1400 × 918) → title input Segoe UI 15 px weight 600, 30 px tall; Clip panel 148 px, Share bar 44 px folded, verdict switch 30 px; window minimum width 890 px (run by the reviewer).
- `uv run pytest tests/test_lite_browse.py` → 29 passed, accepted from Execution notes at `a2eef98` (only the plan/index commit `d232815` follows).
- `uv run pytest tests/test_ui.py -k "browse and not light"` → 46 passed, 7 skipped; `--desktop -m desktop` → 7 passed, accepted from Execution notes at `3941262` (S6 changed only Lite rendering in `browse_share.py`/`widgets.py`, whose `ShortcutHintButton` change is covered by the 29 Lite cases).
- Captures in `.scratch/2026-12-12-016-lite-browse/` inspected (all ten, Light and Dark): structure matches the Decisions — inline title borderless at rest, `border_default` + `surface_control` on hover, 2 px focus border on focus, text not shifting between states (Lite has no `#browseClipDetails` object name, so the shared `inlineTitle` role applies alone); three-way switch with the 14 px `trash-2` icon; Clip folds to its title row while Share is expanded; rename editor with ↺; **No title** muted with Share disabled.
- Measurements accepted from `measurements.json`: 311 px of video at an actual 1100 × 720 (P15 R3-B: about 200 px at its 1287 px minimum); minimum client width 890 px folded or expanded, 224 px of video at 890 × 720.
Findings:
- **R1-A** [should] `src/dfsorter/browse_share.py:94–100` — at 1100 × 720 with a long title the folded bar's folder collapses to a bare `…` while the name shows 45 characters (`dark-small-1100x720.png`), so the bar no longer says where the file goes. It follows the plan's literal "folder first, then the name" rule. Suggest a floor before the name starts eliding: keep the folder's last segment (`…\Final clips`) or about a third of the summary width, then elide the name.
- **R1-B** [note] The rename override is cleared by clip change (`browse.py:262`), but an open rename editor at that moment relies on focus-out to commit to the new clip's state. A test that changes clip with the editor open would close the gap; low risk.
- **R1-C** [note] New Lite strings (Unsorted, Delete later, More clip actions, Move to Recycle Bin…, Show/Hide share options, Rename this share, Use clip title, Add a title or rename, No title, Folder, Range, Saves as) go into P14's localization inventory.
- R1-A owner decision (2026-12-13): `P16 fix R1-A`; R1-B and R1-C stay notes.

### R4 — 2026-12-13
Verdict: pass
Reviewed: e477dd2..d2d0e97
Checks run:
- `git status`, `git diff e477dd2..HEAD` → clean tree; `d2d0e97` adds `setSpacing(8)` to the folder, range and Saves-as rows and one spacing assertion; nothing else in code (run by the reviewer).
- `uv run pytest tests/test_lite_browse.py -k "share"` → 11 passed, 23 deselected, accepted from Execution notes at `d2d0e97`.
- `dark-expanded.png` inspected → combo to **Temporary range** 8 px, input to folder button and name to rename pencil restored (run by the reviewer).
Earlier findings:
- R3-A [must] fixed (`d2d0e97`), verified by the capture and the new assertion.
- R1-B [note], R1-C [note] remain notes.
Findings: none.

### R3 — 2026-12-13
Verdict: fix needed
Reviewed: 42884ac..c9eb841 (amendment S7–S9)
Checks run:
- `git status`, `git log --oneline 42884ac..HEAD`, `git diff 42884ac..HEAD` → clean tree; three step commits; changes limited to `browse.py` (`InlineClipTitle`, row spacing, Share grid), `browse_share.py` (common baseline), one theme rule, tests, layout guide, plan and index (run by the reviewer).
- `uv run pytest tests/test_lite_browse.py -k "title"` → 5 passed; `-k "share_bar or share"` → 11 passed, accepted from Execution notes at `52b757f` (only the capture/plan commit `c9eb841` follows).
- Captures `light-folded-keep.png`, `dark-expanded.png` inspected; baseline rows accepted from Execution notes (folded 867, expanded 838) (run by the reviewer).
Findings:
- Q14 pencil: present at rest after the text, muted, inside the title; hidden on focus by code; retinted with the theme through `iconColorRole`. Matches the amendment.
- Q15: code to frame 6 px; first title ink 17–18 px after the code (Qt's 2 px line-edit inset), accepted as within the owner's intent.
- Q17: name and `.mp4` sit on the Segoe UI baseline in both places.
- **R3-A** [must] `src/dfsorter/browse.py` `build_lite_share_form` — after `form.setHorizontalSpacing(12)` with vertical spacing 8, `QGridLayout.spacing()` returns -1, so the nested row layouts (folder row, range row, Saves-as row) inherit no spacing: in `dark-expanded.png` **Temporary range · …** starts at the combo's right edge (0 px; 8 px before S8), the folder button sits about 7 px from the input (15 px before) and the rename pencil about 7 px from the name (14 px before). Expected: give each nested row an explicit 8 px spacing (or the spacing it had at `42884ac`), so only the label column gap changes. Add an assertion on the range row spacing and recapture `dark-expanded.png` and `dark-rename-override.png`.

### R2 — 2026-12-13
Verdict: pass
Reviewed: 72eb599..7159608
Checks run:
- `git status`, `git log --oneline 72eb599..HEAD`, `git diff 72eb599..HEAD` → clean tree; fix `658ec3d` touches only `ShareBarSummary.visible_text`, one new test, the layout-guide sentence, plan and index (run by the reviewer).
- `uv run pytest tests/test_lite_browse.py::test_share_bar_keeps_last_folder_segment_before_eliding_name` → 1 passed; `-k share_bar` → 6 passed, accepted from Execution notes at `658ec3d` (only the plan/index commit `7159608` follows).
- `dark-small-1100x720.png` and `measurements.json` inspected → folded bar reads `…\Final clips · Park operator loadout and squad ext….mp4`; Share and chevron unclipped; video 311 px (run by the reviewer).
Earlier findings:
- R1-A [should] fixed (`658ec3d`), verified by the capture, the summary in `measurements.json` and the new test's two cases (segment kept; over-long segment elided on the right).
- R1-B [note], R1-C [note] remain notes for the index Ideas and P14.
Findings: none.

### Follow-ups after acceptance — 2026-12-13
- R1-B [note] closed: behaviour was already correct; test `test_share_rename_open_during_clip_change_is_discarded` added (`a297435`), `uv run pytest tests/test_lite_browse.py -k share_rename` → 3 passed.
- R1-C [note] closed: strings listed in P14's Context (`4dfad67`).
