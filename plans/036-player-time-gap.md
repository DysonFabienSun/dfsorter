# P36 — Space the player time readout from the volume slider
<!-- File plans/036-player-time-gap.md; ID P36. IDs: DFDesign standards/ids.md. -->

Status: ready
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
- [ ] S1 Gap (Q1, Q2). — check: a Dark offscreen test asserting the horizontal gap between `volume.geometry().right()` and `time.geometry().left()` is at least 12 px in a Browse, an Editing and an Export player. Also run `test_player_controls_at_minimum_window` (en, zh_CN) and the P32 window-minimum test.
- [ ] S2 Evidence: Dark captures of Lite Browse and Full Editing controls, cropped to the player row, in en and zh_CN, in `.scratch/2026-12-18-036-time-gap/`. — check: the readout is clearly separated.

## Acceptance checks
- [ ] S1–S2 checks pass.
- [ ] Owner: the player row looks right in DFSorter Dev.

## Out of scope
- Any other player control change, including the time label's font.

## Execution notes

## Review
