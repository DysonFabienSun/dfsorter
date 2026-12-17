# P30 — Align the Editing tab label with the other navigation tabs
<!-- File plans/030-editing-tab-baseline.md; ID P30. IDs: DFDesign standards/ids.md. -->

Status: done
Base: 577a3ee
Created: 2026-12-17 · Approved: 2026-12-17

> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal
In the Full navigation strip, the "Editing" label (with its `0/50` count) sits on the same text line as Home, Browse, Review Queue, Export and Games, whether checked or not.

## Context
- Owner, 2026-12-17: "the editing export games row is a few pixels below the left three." Screenshot (live app, display scaling above 100%): `.scratch/2026-12-17-tab-row/owner-tab-row.png`, zoomed in `owner-zoom.png`. In the zoom, "Editing 0/50" is clearly lower. Export and Games look level with Home, so the owner's "export games" most likely reads the row from Editing onward. S1 confirms this by measurement.
- Measured by the planner offscreen at 100% (`.scratch/2026-12-17-tab-row/test_probe2.py`): the text ink of Home starts at y = 12, and Editing at y = 13, both checked and unchecked. Every tab is 34 px high. `SE_PushButtonContents` is y 0, height 32, because `QPushButton#navigation` has `border-bottom: 2px` (`theme.py` line ~739).
- Cause: `NavigationTab.paintEvent` in `widgets.py` (line ~129) paints the count variant itself. It draws `CE_PushButtonLabel` with `option.rect` equal to the whole 34 px widget rect, while plain stylesheet buttons centre the label in the 32 px contents rect. The label therefore lands 1 px lower at 100%, and further at higher scaling. The count baseline (line ~150) repeats the same whole-height centring.
- Review Queue is also a `NavigationTab`, but it has no count, so it takes the `super().paintEvent` path and is level.

## Decisions
- Q1 Fix the custom paint path, not the stylesheet: centre the label and the count baseline in the vertical span of `SE_PushButtonContents` (computed from the unadjusted option), keeping the existing horizontal handling of the count. No hard-coded pixel offsets.
- Q2 Lite is unaffected (no counts on Lite tabs); do not change Lite rules.

## Steps
- [x] S1 Measure. Promote the probe into `tests/test_interface_mode.py` (or the nearest navigation test file) as a test that sets `update_review_navigation(0, 50)` and compares the first text-ink row of every Full nav tab, in Dark, with Editing unchecked and checked. It must fail before the fix (Editing is 1 px low) and show whether Export and Games are level. Record the numbers. — check: the new test fails on the base commit for Editing only.
- [x] S2 Fix (Q1). — check: the S1 test passes. Also run the existing `NavigationTab` count and progress tests (grep `set_count`, `nav_review_progress`) and `-k dark` only.
- [x] S3 Captures: a 2× zoom of the Dark navigation strip before and after, with Editing checked and `0/50`, using `widget.grab()` only, saved in `.scratch/2026-12-17-tab-row/`. — check: Editing's label and count sit on the same line as the other tabs.

## Acceptance checks
- [x] The S1–S2 commands pass.
- [x] Owner: the tab row reads as one line in DFSorter Dev after a restart. Accepted 2026-12-17.

## Out of scope
- Any other navigation styling, spacing or Lite changes.

## Execution notes

Baseline: `e31c6bf`, 2026-12-17. Only plan documents changed since `577a3ee`, and the starting worktree was clean. `uv run --no-sync pytest -q tests/test_interface_mode.py::test_full_review_navigation_tracks_queue_progress` passed (1 test). With the S1 test added and the baseline application code, `uv run --no-sync pytest -q tests/test_interface_mode.py -k 'dark and navigation_label_rows'` failed as expected (2 failed, 39 deselected). At 100% scale, Home, Browse, Review Queue, Export and Games first showed text ink at y = 12 in both cases. Editing first showed text ink at y = 13, both unchecked and checked.

- S1 (`bcd76b9`): The Dark alignment test failed on the baseline as expected, with Editing the only differing tab in either state.
- S2 (`7800ebb`): `uv run --no-sync pytest -q tests/test_interface_mode.py -k 'dark and navigation_label_rows'` passed (2 passed, 39 deselected). `uv run --no-sync pytest -q tests/test_interface_mode.py::test_full_review_navigation_tracks_queue_progress` passed (1 test, Dark fixture). `uv run --no-sync ruff check src/dfsorter/widgets.py tests/test_interface_mode.py` and `git diff --check` passed.
- S3: With `PYTHONPATH` set to `tests` and `P30_CAPTURE_PHASE` set to `before` at the baseline and `after` at `7800ebb`, `uv run --no-sync pytest -q -s -p conftest .scratch/2026-12-17-tab-row/test_capture_p30.py -k dark` passed once per capture. Both images are 3200×68. Pixel comparison confirmed that only Editing text pixels changed. At 2× zoom the label's ink moved from rows 26–51 to 24–49 and the count moved from rows 30–47 to 28–45.

Evidence: `.scratch/2026-12-17-tab-row/p30-before-dark-2x.png` and `.scratch/2026-12-17-tab-row/p30-after-dark-2x.png`.

Follow-ups: Owner to confirm the row after restarting DFSorter Dev.

Blocked: None.

Summary: The Editing label and count use the vertical span of the Qt button contents. The Dark rendering test checks alignment in both selection states. The capture comparison confirmed a one-pixel upward shift for both the label and count at 100% scale.

## Review

### R1 — 2026-12-17
Verdict: pass
Reviewed: e31c6bf..bd7d2db
Checks run:
- `uv run pytest tests/test_interface_mode.py -k full_navigation_label_rows_dark` → 2 passed (run by the reviewer). The executor recorded that both cases failed on the base commit for Editing only.
- Diff review of `NavigationTab.paintEvent`: the label rect and the count baseline now use the vertical span of `SE_PushButtonContents`, computed before the rect is adjusted, with no fixed offsets. The count's horizontal position is unchanged in effect (reviewer).
- `.scratch/2026-12-17-tab-row/p30-after-dark-2x.png`: "Editing 0/50" sits on the same line as the other tabs (reviewer).
Findings: none. Owner check left: the tab row in DFSorter Dev after a restart.

