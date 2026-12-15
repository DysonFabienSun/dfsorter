# P19 — Full / Lite switch on the main toolbar

Status: review
Base: 2e8c683
Created: 2026-12-15 · Approved: 2026-12-15

> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal
A compact `Full | Lite` switch on the main toolbar, just left of Undo, changes the interface mode in one click without opening Settings. Like the existing Settings selector, the change is saved at once and applies after a restart.

## Context
Verified at Base `2e8c683`.
- **Toolbar:** built in `src/dfsorter/ui.py`, around 333–391.
  - Order: navigation buttons, `navigation.addStretch()`, then `undo_button` / `redo_button`, Output Jobs (`activities_button`), `theme_button`, `settings_button`.
  - Utilities set `navUtility=True` and `navUtilityStyle="ghost"`, styled in `theme.py:594–602`.
  - Lite builds the same row, with Slate colours in Dark.
- **Settings selector:** `src/dfsorter/settings_dialog.py:52–62` (`interface_mode` QComboBox, tooltip **Lite shows Home, Browse and Games only.**).
  - `save_interface_mode` (376–390) stores `settings["interface_mode"]` and calls `window.save_settings()`. When the saved mode differs from the running one (`window.lite`), it shows a **Restart DFSorter** box ("The interface will change after DFSorter restarts.") with **Restart now** / **Later**. Restart now calls `window.request_restart` (`ui.py:539`).
- **Mode resolution:** `src/dfsorter/interface_mode.py`, with `valid_mode`, `source_override()` (`DFSORTER_INTERFACE`, source runs only) and `is_lite`.
- **Segment styling:** `QPushButton[periodSegment="true"]` with `periodPosition` first/last (`theme.py:482–484`). It was used by the old overview period buttons; check whether P18 left any user.
- **Spec:** `specs/dfsorter-specs-clean.md` §9.6 (Settings selector paragraph). **Layout guide:** `specs/ui-layout-guide.md` toolbar diagram, around line 357.
- **Tests:** `tests/test_interface_mode.py` covers the Settings selector, at lines 75–85.

## Decisions
- Q1 Look: a two-segment text toggle, `Full | Lite`, placed immediately left of Undo with the same gap as Undo → Redo before it and 12 px after it (owner: Q1a).
  - **Naming:** object name `interfaceModeSwitch`. Accessible name and tooltip `Interface mode · Lite shows Home, Browse and Games only.`
  - **Both modes:** shown in Full and in Lite.
- Q1 revised (owner, R1-A)
  - Make the switch 28 px tall, with segments at least 52 px wide, 12 px horizontal padding, and 13 px medium text. Keep the 4 px leading gap and 12 px before Undo.
  - Use one 1 px `border_default` outline with 4 px control corners and a 1 px `border_default` divider. Use dedicated switch selectors in the shared theme.
  - Use `accent_soft` fill and semibold `text_primary` for the selected segment, with square inner corners. The unselected segment uses transparent fill and `text_secondary`. Hover on the unselected segment uses `surface_hover`. Pressed segments use `surface_pressed`.
  - Center the 6 px pending dot on the top-right corner of the outline. Under the source override, use `border_subtle` for the outline and divider, `text_disabled` for both labels, and `surface_subtle` for the selected fill.
- Q2 Pending state: the switch shows the **saved** mode, matching the Settings dropdown (owner: Q2a).
  - **When saved ≠ running:** a 6 px `status_warning` dot sits at the top-right corner of the switch. The tooltip becomes `Lite after restart · Lite shows Home, Browse and Games only.` (or `Full after restart · …`).
  - **When back in sync:** clicking back to the running mode saves it, closes no dialog and removes the dot (the existing method already skips the prompt when saved == running).
- Q3 Dev override: when `source_override()` is set, the switch is disabled (shared disabled styling). It shows the running mode, with tooltip `Set by DFSORTER_INTERFACE for this source run.` (owner: Q3a).
- Q4 One code path (owner: Q4a).
  - **Shared method:** move the save-and-prompt logic out of `SettingsDialog.save_interface_mode` into a window-level method `set_interface_mode(mode, parent)`. It saves, then prompts **Restart now** / **Later** only when the saved mode differs from the running one, then calls `request_restart` on Restart now.
  - **Callers:** the Settings combo and the toolbar switch both call it, and each refreshes the other's displayed value. An open Settings dialog that the switch changes underneath is out of reach (Settings is modal), so only the toolbar needs refreshing after a Settings change.
  - **Prompt text:** unchanged.
- Q5 Clicking the already-selected segment does nothing. Keyboard: both segments take Tab focus and toggle with Space, like other push buttons.

## Constraints
- `interface_mode` storage, startup resolution, the first-run chooser and the restart flow stay as they are.
- No new settings keys.
- Toolbar utilities to the right (Undo, Redo, Output Jobs, Theme, Settings) keep their positions relative to each other. Navigation tabs are not pushed or wrapped at the minimum window width; check Full at its minimum width.
- Impersonal wording (AGENTS.md → Application Language).

## Steps
- [x] S1 Extract `set_interface_mode` from `SettingsDialog.save_interface_mode`; the Settings combo calls it. — check: `uv run pytest tests/test_interface_mode.py` → passes unchanged.
- [x] S2 Add the toolbar switch (Q1, Q3, Q5) wired to `set_interface_mode`, with the pending dot and tooltips (Q2); refresh it after Settings closes. — check: new tests in `tests/test_interface_mode.py`, Dark only:
  - clicking Lite in Full saves `lite` and shows the prompt (stub it); Later → dot shown and tooltip `Lite after restart…`;
  - clicking Full again → saved `full`, no prompt, no dot;
  - with `DFSORTER_INTERFACE` set, the switch is disabled;
  - the switch sits immediately left of `undo_button` in the toolbar layout.
- [x] S3 Spec and guide: add the toolbar switch to §9.6 and to the layout guide's toolbar diagram and utility notes. — check: diff review.

## Acceptance checks
- [x] `uv run pytest tests/test_interface_mode.py` → all pass.
- [x] Full, Dark, 1400×950: `Full | Lite` sits left of Undo with Full highlighted; styling matches the neighbouring ghost utilities. Capture under `.scratch/2026-12-15-019-mode-switch/`.
- [x] Same, after clicking Lite → Later: Lite highlighted with the amber dot; tooltip reads `Lite after restart · …`.
- [x] Lite, Dark (Slate) and Lite, Light: the switch is legible with Lite highlighted; one capture each.
- [x] Full at minimum window width: no overlap with the navigation tabs.

## Out of scope
- Live switching without a restart.
- Disabling the Settings dropdown under `DFSORTER_INTERFACE` (unchanged behaviour).
- Localization of the new strings (P14 picks them up).

## Execution notes

Baseline: `0a31a06`, 2026-12-15. Clean working tree. `uv run pytest tests/test_interface_mode.py` → 18 passed, 1 failed. `test_home_opens_selected_clip_in_browse[full]` looks up `sessionOverview` and `sessionSetup`, which are absent from the application at the plan base; calling `isVisible()` on the result raises `AttributeError`.

Baseline correction: `d2ba612` updates the Home-to-Browse test to check the Session queue and Create session controls after P18, with coordinator approval. `uv run pytest tests/test_interface_mode.py` → 19 passed.

- S1: `9fee52d`. `uv run pytest tests/test_interface_mode.py` → 19 passed in 12.61 s.
- S2: `4b0a9da`. `uv run pytest tests/test_interface_mode.py -k 'toolbar_interface_mode or mode_setting_applies_on_restart'` → 4 passed, 18 deselected in 2.28 s.
- S3: `eda6f72`. Reviewed the two spec diffs against the implemented switch, prompt, and states. `git diff --check 2e8c683..HEAD` → no whitespace errors at `eda6f72`.

Acceptance at `eda6f72`:

- `uv run pytest tests/test_interface_mode.py` → 22 passed in 20.90 s.
- `uv run python .scratch/2026-12-15-019-mode-switch/capture.py` → Full Dark, pending Lite after Later, Lite Slate Dark and Lite Light passed visual and geometry checks in Qt offscreen. The probe confirmed 24 px segments, 12 px text and a 12 px gap before Undo. Full at its minimum of 845×357 kept 128 px between Games and the switch. The captured tooltip reads `Lite after restart · Lite shows Home, Browse and Games only.`

Evidence in `.scratch/2026-12-15-019-mode-switch/`: `full-dark-1400x950.png`, `full-dark-pending-lite.png`, `full-dark-pending-tooltip.png`, `lite-dark-1400x950.png`, `lite-light-1400x950.png`, and `full-dark-minimum.png`. Matching toolbar crops are in the same directory.

Follow-ups: P14 covers localization of the new strings as planned.

Blocked: None.

Summary: Full and Lite now share a toolbar mode switch and the same save-and-restart path as Settings. Settings already filters main-window input while open, so the toolbar refreshes when the dialog closes. The only scope change was the approved, standalone baseline test correction for P18.

### Response to R1 — 2026-12-15

- R1-A [must] fixed in `618be8c`. The 28 px switch has one outline, a divider, distinct label weights, and the pending dot centered on the outer corner. The owner's revised Q1 supersedes the ghost appearance in the original acceptance check. `uv run pytest tests/test_interface_mode.py` → 22 passed in 23.32 s.
- `uv run python .scratch/2026-12-15-019-mode-switch/r1-a/capture.py` → visual and geometry checks passed in Qt offscreen for Full Dark, hover and press, pending Lite after Later, Lite Slate Dark, Lite Light, and the disabled source override. At 845×357 the switch kept its width with 85 px clear after Games. The outline remained 12 px from Undo.
- Evidence in `.scratch/2026-12-15-019-mode-switch/r1-a/`: `full-dark-toolbar.png`, `full-dark-pending-toolbar.png`, `lite-dark-toolbar.png`, `lite-light-toolbar.png`, `full-dark-minimum-toolbar.png`, and `lite-dark-override-toolbar.png`.

## Review
### R1 — 2026-12-15
Verdict: pass
Reviewed: 0a31a06..b4203ee
Checks run:
- `uv run pytest tests/test_interface_mode.py` → 22 passed, accepted from Execution notes at eda6f72; b4203ee changes only plan files.
- Read the diff of `ui.py`, `settings_dialog.py`, `theme.py`, `test_interface_mode.py` and the two spec files (run by the reviewer). The prompt logic moved verbatim into `Window.set_interface_mode`. Settings and the switch share it, the switch refreshes on Settings close, and the override disables the switch.
- Checked the baseline correction d2ba612 (run by the reviewer). It swaps the removed `sessionOverview` / `sessionSetup` lookups for P18's `session_queue_stack` / `session_create_button` and keeps the intent: absent in Lite, hidden on Home in Full. It is a P18 regression that P18's review missed, because the review never ran this file.
- Read the toolbar crops in `.scratch/2026-12-15-019-mode-switch/` (run by the reviewer): Full Dark with Lite pending and the amber dot, Lite Slate Dark and Lite Light. Placement is left of Undo with the planned gaps.
Findings:
- **R1-A** [should] The unselected segment has no border, so at rest `Full | Lite` reads as a plain word followed by a button rather than one two-way control (`lite-dark-toolbar.png`, `full-dark-pending-toolbar.png`). This follows Q1 as written (ghost, transparent unselected segment). A 1 px `border_subtle` outline around the whole switch would make it read as a toggle. Owner's call.
- **R1-B** [note] P18's review ran only Session-scoped UI tests and missed a regression in `tests/test_interface_mode.py`. For future reviews of plans that remove widgets, grep `tests/` for the removed object names.

Owner, 2026-12-15: R1-A upgraded to [must]. The switch is far too small, and the missing border reads wrong. The fix spec (28 px, outlined, 13 px text) went to the worker; it revises Q1.

### R2 — 2026-12-15
Verdict: pass
Reviewed: 1087def..4783817
Checks run:
- `uv run pytest tests/test_interface_mode.py` → 22 passed, accepted from the Response to R1 at 618be8c; 4783817 changes only plan files.
- Read the diff of `theme.py`, `ui.py`, `test_interface_mode.py` and `ui-layout-guide.md` at 618be8c (run by the reviewer). The switch now has dedicated `#interfaceModeSwitch` theme rules. The `periodSegment` ghost overrides are removed. The geometry test asserts 28 px height, segments ≥ 52 px and the 12 px gap to Undo, and checks that the width holds at the minimum window width.
- Read the r1-a toolbar crops (run by the reviewer): Full Dark with Lite pending (dot on the outline corner), Lite Slate Dark, Lite Light, and Lite Dark under the override (muted). The switch reads as one outlined two-way control.
Earlier findings:
- R1-A [must, owner] fixed (618be8c).
- R1-B [note] → Ideas.
Findings: none.

Owner, 2026-12-15: labels in full caps. Applied by the reviewer in 013f9c7 via QFont AllUppercase with 106 % letter spacing, so the source strings stay "Full" / "Lite" for P14. `uv run pytest tests/test_interface_mode.py -k toolbar` → 3 passed. Capture script → all style and geometry checks passed. Crops in `.scratch/2026-12-15-019-mode-switch/caps/`.
Owner, 2026-12-15: the labels looked misaligned. Fixed by the reviewer in the commit after 19a6b46:
- double inset removed, so the selected fill spans the full inner height;
- equal segment widths;
- the fill no longer has a half-blended bottom row;
- segments take Tab focus only, so a click leaves no underline.
`uv run pytest tests/test_interface_mode.py` → 22 passed. Capture script → checks passed. Zoomed crops `zoom-*.png` are in `.scratch/2026-12-15-019-mode-switch/caps/`.
