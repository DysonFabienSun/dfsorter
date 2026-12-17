# P36 — Space the player time readout from the volume slider
<!-- File plans/036-player-time-gap.md; ID P36. IDs: DFDesign standards/ids.md. -->

Status: done
Base: c522d4a
Created: 2026-12-18 · Approved: 2026-12-18

> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal
Owner, 2026-12-18: "in the video player, the 01:20 / 02:00 looks ugly and very close set to the volume slider … In both languages." The time readout gets clear space after the volume slider in every player (Browse Full and Lite, Editing, Export), with nothing else in the controls row changing.

## Context
- `playback.py:409–422`: `controls` adds `mute`, then `self.volume` (56–100 px since P31), then `self.time`, with no spacing between the slider and the label. The owner's screenshot is `.scratch/2026-12-18-readme-shots/owner-hero-reference.png`: the slider handle nearly touches "01:20".
- P32 brought the Full minimum to about 955 px (en) and 923 px (zh_CN). `test_player_controls_at_minimum_window` checks the controls at the minimum width.

## Decisions
- Q1 Insert a fixed 12 px gap (`controls.addSpacing(12)`, or the theme's spacing token for 12 if the row uses tokens) between the volume slider and the time label. Change nothing else.
- Q2 The Full window minimum must stay ≤ 1000 px in en and zh_CN. If it does not, stop and ask with the numbers.

## Steps
- [x] S1 Gap (Q1, Q2). — check: a Dark offscreen test asserting the horizontal gap between `volume.geometry().right()` and `time.geometry().left()` is at least 12 px in a Browse, an Editing and an Export player. Also run `test_player_controls_at_minimum_window` (en, zh_CN) and the P32 window-minimum test.
- [x] S2 Evidence: Dark captures of Lite Browse and Full Editing controls, cropped to the player row, in en and zh_CN, in `.scratch/2026-12-18-036-time-gap/`. — check: the readout is clearly separated.

## Acceptance checks
- [x] S1–S2 checks pass.
- [x] Owner: the player row looks right in DFSorter Dev. Accepted 2026-12-18.

## Out of scope
- Any other player control change, including the time label's font.

## Execution notes

Baseline: `c0ecb4c`, 2026-12-18. Clean tree. The only commit after `c522d4a` adds P36. `uv run --no-sync pytest -q -s tests/test_interface_mode.py::test_player_controls_at_minimum_window` passed both languages at Full widths of 937 px (en) and 909 px (zh_CN). With the new gap assertion and unchanged production code, both cases failed on the first player (Full Browse, 0 px gap). The offscreen P32 `measure.py` probe reported styled Full minima of 955 px (en) and 923 px (zh_CN).

- S1: `47be6ef`. `uv run --no-sync pytest -q -s tests/test_interface_mode.py::test_player_controls_at_minimum_window` → 2 passed, including all four player rows per language. Fixture Full minima were 937 px (en) and 925 px (zh_CN). `uv run --no-sync python .scratch/2026-12-18-f36-width/measure.py` with `QT_QPA_PLATFORM=offscreen` and `AUDIT_LANG=en` / `zh_CN` → styled Full minima of 955 px (en) and 939 px (zh_CN). `uv run --no-sync ruff check src/dfsorter/playback.py src/dfsorter/project_workspace.py tests/test_interface_mode.py` → all checks passed.
- S2: at `47be6ef`, `uv run --no-sync python .scratch/2026-12-18-036-time-gap/capture.py en` and the same command with `zh_CN`, using `QT_QPA_PLATFORM=offscreen` and `QT_QPA_FONTDIR` set to Windows Fonts → four Dark row crops. All measured a 12 px gap and visually showed the complete `01:20 / 02:00` clearly separated from the maximum-volume handle. The capture probe supplied an illustrative position and duration on a temporary catalogue fixture.

Approved deviation: With the spacer alone, zh_CN Export at the fixture's 921 px Full minimum had 535 px for a 539 px controls row and gave the time label 72 of the 75 px it needed. The coordinator approved adjusting the minimum using the controls' size hints. Export now initializes its existing hidden I/O warning glyph before the window measures the pages. Like Editing, its row includes the retained warning slot in its minimum size hint from startup.

Evidence: `.scratch/2026-12-18-036-time-gap/` contains `lite-browse-dark-en.png`, `lite-browse-dark-zh_CN.png`, `full-editing-dark-en.png`, and `full-editing-dark-zh_CN.png`.

Follow-ups: None.

Blocked: None. Owner acceptance in DFSorter Dev remains pending.

Summary: The shared player adds a fixed 12 px space before the time readout. Export's warning slot is measured at construction, keeping the row within the Full window minimum in both languages.

### Response to R2 — 2026-12-18

- R2-A [must] fixed in `1c32d5b`. The reference used the inherited 13 px Segoe UI font, with the time ink centered at 15.0 px and the play ink at 13.5 px in the Dark crops. The shared `font("base")` gives the readout 14 px and brings the ink center to 14.5 px with the existing `AlignVCenter` layout. The readout remains plain and the spacer remains 12 px.
- `uv run --no-sync python .scratch/2026-12-18-036-time-gap/r2/capture.py en` and the same command with `zh_CN`, with `QT_QPA_PLATFORM=offscreen` and `QT_QPA_FONTDIR` pointing to Windows Fonts → eight Dark row checks passed across Lite Browse, Full Browse, Editing, and Export. The readout and play ink centers differed by 1.0 px in each row. Four 2× crops were visually checked in that folder (`lite-browse-dark-{en,zh_CN}.png`, `full-editing-dark-{en,zh_CN}.png`).
- `uv run --no-sync pytest -q -s tests/test_interface_mode.py::test_player_controls_at_minimum_window` → 2 passed, with Full fixture minima of 937 px (en) and 933 px (zh_CN). The styled P32 offscreen `measure.py` probe reported Full minima of 955 px and 939 px, respectively. `uv run --no-sync ruff check src/dfsorter/playback.py` and `git diff --check` passed.

## Review

### R1 — 2026-12-18
Verdict: pass
Reviewed: c0ecb4c..9308fb8
Checks run:
- The two Dark minimum-window tests (937 px en, 925 px zh_CN), the styled probe (955 / 939 px), scoped Ruff and the four row crops with a 12 px gap: accepted from Execution notes.
- Diff review:
  - `controls.addSpacing(12)` sits after the volume slider.
  - The approved content-minimum adjustment came from setting the Export "I/O not set" warning glyph's pixmap at construction, so Qt measures the row at its real width. It is not a hard-coded minimum.
  (reviewer)
Findings: none. The owner also asked to restyle the readout digits; that follows as R2 after the owner's board pick (`.scratch/2026-12-18-time-readout/board.html`).

### R2 — 2026-12-18 (owner: readout restyle)
Verdict: fix needed
Reviewed: the owner's response to `.scratch/2026-12-18-time-readout/board.html`
Findings:
- **R2-A** [must] Owner: "The numbers are a tad small, and not centered vertically. The ref font format is fine." Keep the current format, plain "01:20 / 02:00" in one style (no weights, chip or remaining time), and change two things in every player (Browse Full and Lite, Editing, Export):
  - **Size:** the readout uses the theme's `base` font size (14 px; `FONT_SIZES["base"]`) through the shared font or role helpers, not a local stylesheet. Check the current size first and record it.
  - **Vertical centering:** the digits' ink is centered on the row's icon centers (play, previous and next, mute, and the right-hand buttons). Measure it: in a grabbed control row, the vertical center of the readout's ink is within ±1 px of the vertical center of the play icon's ink. Fix it in the layout or the label alignment, not with a hard-coded pixel offset.
  - Keep the 12 px gap, and keep the Full minimum at or below 1000 px in both languages.

  Check: the ink-centering test (Dark, en and zh_CN), the minimum-window tests, and 2× crops of the Lite Browse and Full Editing rows in both languages in `.scratch/2026-12-18-036-time-gap/r2/`.

### R3 — 2026-12-18
Verdict: pass
Reviewed: ee04eae..c5661e1
Checks run:
- The eight Dark ink-centering measurements (within 1 px of the play icon), both minimum-window tests, the styled minima (955 px en, 939 px zh_CN) and scoped Ruff: accepted from Execution notes.
- Diff review: `self.time.setFont(font("base"))` in `playback.py`, through the shared helper; the size went from 13 to 14 px with the existing AlignVCenter layout. There is no local stylesheet and no offset (reviewer).
- `r2/lite-browse-dark-zh_CN.png`: "01:20 / 02:00" is larger, level with the icons, and clear of the slider (reviewer).
Earlier findings:
- R2-A [must] fixed (c5661e1).
Findings: none. Owner check left: the player row in DFSorter Dev.
