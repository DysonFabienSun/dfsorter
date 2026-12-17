# P29 — Replace the blocky glass with a vibrant four-corner gradient
<!-- File plans/029-vibrant-corner-gradient.md; ID P29. IDs: DFDesign standards/ids.md. -->

Status: review
Base: 5cbb14a
Created: 2026-12-17 · Approved: 2026-12-17

> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal
The Dark working area on clip pages (Browse, Editing, Export) shows a smooth, clearly colored gradient taken from the current clip's main colors. It replaces the blocky blurred-thumbnail glass. There is no image detail and no blockiness, and tab switching stays as fast as P27 left it.

## Context
- P27 (done) made the glass cheap by building a 27×32 seed (`work_glass.py` `build_glass_seed` → `_desaturated_seed` + `_tone_seed`) and scaling it up per size in `glass_field`, with no blur. The owner, 2026-12-17: it "looks rather off. It's very blocky", and "This has too much variance".
- Design pass: `.scratch/2026-12-17-glass-smoothing/board.html` (owner `picks`: Q12b four corners; Q11 superseded). Vibrancy chosen from `.scratch/2026-12-17-glass-smoothing/src/vibrant.py` level `v3`, renders `assets/t*-vib-v3.png`. The reference implementation of the corner gradient is `corners()` in that script.
- Where the glass is used, unchanged by this plan: `widgets.py` `PanelGround.set_glass_source` (one build per source), `glass_fields` size LRU, `paint_glass_slice`, and `WorkAreaCover` (clip-scope covers paint the same field). `ui.py` `work_glass_clip_id` picks the clip on screen; `glass_enabled` limits the glass to Browse, Editing and Export.
- Tokens: `theme.py` Dark `work_glass_luma` 0.10, `work_glass_saturation` 0.5, `work_glass_hue` `#3A3350`, `work_glass_hue_mix` 0.2, `work_glass_veil` `#1D1B28`, `work_glass_veil_opacity` 0.6, `work_glass_grain` 0.035.
- Tests that encode the old look: `tests/test_lite_browse.py::test_working_area_glass_normalizes_thumbnails_and_stays_inside_frames` (luma spread ≤ 0.02 across four thumbnails, blue sample saturation ≤ 0.35, no-thumbnail fallback ≈ `#1D1B28`), and `tests/test_work_glass.py` (seed/field budgets, follows the clip on screen, page switches build nothing).
- Spec: `specs/ui-layout-guide.md` § Working area describes the seed and toning.

## Decisions
- Q1 Shape: a four-corner gradient. Average the toned seed's four quarters; each quarter's color sits at its corner, blended bilinearly across the field. No thumbnail detail (owner: Q12b).
- Q2 Vibrancy: "far more vibrant" (owner) → board level v3. The Dark tokens become `work_glass_saturation` 1.8, `work_glass_luma` 0.24, `work_glass_veil_opacity` 0.1 and `work_glass_hue_mix` 0.0. Add `work_glass_corner_boost` 1.9, a saturation multiplier applied to each corner color in HSL after averaging, clamped to 1. `work_glass_veil` and `work_glass_grain` keep their values; the grain still dithers the gradient against banding. Luma normalization (`_tone_seed`) stays, so different clips keep a similar brightness and the gradient varies in color, not in light.
- Q3 Seed: toning runs on a 16×18 seed (the four quarters need no more), once per source, as now.
- Q4 Rendering: build the field by drawing the gradient for the frame size, for example a 2×2 image scaled with `SmoothTransformation`, or per-row `QLinearGradient` as in the reference. Any method is fine within the budgets. No visible blocks or seams at real tones.
- Q5 Unchanged: which pages show glass, the source per page, the caching and LRU, covers, Light (no glass), the no-thumbnail fallback (flat `work_surface`) and the P27 pacing results.
- Q6 Text (amended in R1-A: clamp each corner's luminance, keep the 0.24 target): primary text `#D7DCE2` and secondary text keep at least 4.5:1 contrast on the brightest corner a test thumbnail produces. Verify it; if it fails, lower `work_glass_luma` until it passes and record the value.

## Constraints
- New-source build (seed + corners) ≤ 10 ms median, and a warm field ≤ 15 ms at 1600×1000 (P27 budgets).
- Same-clip page switches still build nothing (`test_switching_pages_keeps_home_glass_seed` must keep passing; rename it only if its name now misleads).
- Do not touch the transition timing code or the splitter minimums from P27.

## Steps
- [x] S1 Corner gradient and tokens. Replace the seed-upscale field in `work_glass.py` with the four-corner gradient (Q1, Q3, Q4) and set the Dark tokens (Q2). — check: `uv run pytest tests/test_work_glass.py` passes with the budgets met. A new test with a thumbnail that is pure red on the left and pure blue on the right asserts that the field's left edge is redder than its right edge, the right edge is bluer, both corners have HSL saturation ≥ 0.45, and adjacent pixels along a row never differ by more than 3 per channel apart from the grain (test with the grain set to 0).
- [x] S2 Update the old-look tests. In `test_working_area_glass_normalizes_thumbnails_and_stays_inside_frames`, keep the luma-spread check at the new target (tolerance may widen to 0.04 and must be recorded), replace `saturation ≤ 0.35` with `saturation ≥ 0.45` for the blue thumbnail, and keep the fallback and Light checks. Add the Q6 contrast check. — check: `uv run pytest tests/test_lite_browse.py::test_working_area_glass_normalizes_thumbnails_and_stays_inside_frames tests/test_work_glass.py` → pass.
- [x] S3 Spec. Update `specs/ui-layout-guide.md` § Working area: the four-corner gradient, the new tokens and the 16×18 seed, replacing the seed-upscale and blur text. — check: diff review.

## Acceptance checks
- [x] The S1 and S2 commands → pass; record the seed and field medians.
- [x] Full Dark captures of Browse, Editing and Export at 1600×1000 with three real thumbnails from `cache/thumbnails/` (the same three `src/vibrant.py` picks), compared with `assets/t*-vib-v3.png`, saved under `.scratch/2026-12-17-029-gradient/` with `widget.grab()` only.
- [ ] Owner: the gradient looks vibrant and smooth in the live app (restart DFSorter Dev first).

## Out of scope
- Glass in Light, or outside the working area.
- Animating the gradient between clips.
- The R1-C theme-switch re-baseline from P27.

## Execution notes

Baseline: `37e05bc`, 2026-12-17. `uv run pytest -q -s tests/test_lite_browse.py::test_working_area_glass_normalizes_thumbnails_and_stays_inside_frames tests/test_work_glass.py -k 'not test_clip_covers_match_editing_surface[light]'` → 9 passed, 1 deselected. Seed median 3.19 ms, field median 6.01 ms. Worktree clean. P28 landed since the plan base and does not change the glass implementation, tests or layout guide. The same-clip switch test is already named `test_switching_pages_keeps_clip_glass_seed`.

- S1: `da2b43a`. `uv run pytest -q -s tests/test_work_glass.py` → 10 passed. Seed median 1.32 ms and 1600 × 1000 warm field median 7.40 ms. Same-clip switches reused the seed.
- S2: `3a3cf71`. `uv run pytest -q -s tests/test_lite_browse.py::test_working_area_glass_normalizes_thumbnails_and_stays_inside_frames tests/test_work_glass.py` → 11 passed. At the v3 target of 0.24, the reference secondary text reached 3.11:1. Q6 lowered the target to 0.06. The brightest test corner, `#0303C3`, yields 8.44:1 for `#D7DCE2`, 4.60:1 for the board's secondary text `#9AA4AE`, and 5.30:1 for the current secondary theme token `#A1B1C0`. Measured luma spread 0.0221, so the tolerance widened from 0.02 to 0.04 under S2.
- S3: `3e1483a`. Reviewed the Working area diff against the implementation and ran `git diff --check` with no findings.
- Acceptance on final P29 code through `3e1483a`: `uv run pytest -q -s tests/test_lite_browse.py::test_working_area_glass_normalizes_thumbnails_and_stays_inside_frames tests/test_work_glass.py` → 11 passed in 10.00 s, including all 10 S1 cases. Seed median 1.31 ms and warm 1600 × 1000 field median 7.21 ms.
- Capture acceptance: `QT_QPA_PLATFORM=offscreen`, `uv run python .scratch/2026-12-17-029-gradient/capture.py` → nine 1600 × 1000 window grabs, one per page and board thumbnail. The cache images matched `t*-thumb.png` pixel for pixel. At 0.24, the new implementation differed from `t*-vib-v3.png` by at most one RGB level at the sampled corners. At the final Q6 target of 0.06 the same corner colors are substantially darker. The owner still needs to assess that tradeoff in DFSorter Dev after a restart.

Evidence: `.scratch/2026-12-17-029-gradient/full-dark-{browse,editing,export}-t{0,1,2}.png`, `.scratch/2026-12-17-029-gradient/comparison.txt`, and `.scratch/2026-12-17-029-gradient/acceptance.txt`.

Follow-ups: Owner visual acceptance in DFSorter Dev after a restart.

Blocked: None.

Summary: Dark clip pages now blend four colors extracted from a 16 × 18 thumbnail seed. Tests cover smoothness, saturation, same-clip caching, field boundaries, fallback, Light, and contrast. The implementation uses the v3 corner treatment with the lower Q6 luma target. The unrelated P28 acceptance commit `1b6e42e` landed during P29 execution.

### Response to R1 — 2026-12-17

- R1-A [must] fixed in `bce421e`. Restored the 0.24 target and reduced only over-limit corners in HSL, preserving hue and saturation. The WCAG limit is calculated from the active secondary text token. With coordinator approval, S2 now checks the toned seed against the original 0.04 spread limit. Toned spread is 0.0006 and rendered spread is 0.1693, as expected with the corner clamp.
- Check: `uv run pytest -q -s tests/test_lite_browse.py::test_working_area_glass_normalizes_thumbnails_and_stays_inside_frames tests/test_work_glass.py -k 'not test_clip_covers_match_editing_surface[light]'` → 10 passed, 1 deselected. The Lite Browse acceptance case still exercises Light and fallback. Minimum synthetic corner contrast was 7.82:1 primary and 4.91:1 secondary. Seed median 1.32 ms, warm field median 6.98 ms. Scoped Ruff and `git diff --check` passed.
- Evidence: `QT_QPA_PLATFORM=offscreen`, `uv run python .scratch/2026-12-17-029-gradient/r1/capture.py` → nine 1600 × 1000 widget grabs under `.scratch/2026-12-17-029-gradient/r1/`. The script asserts contrast for all twelve corners of the three board thumbnails and the t1 top-left RGB delta. Board minima were 7.648:1 primary and 4.805:1 secondary. The t1 top-left was `#5C3516`, 12 RGB levels from `#683D17`. The output is in `r1/comparison.txt`.
- R1-B [note] acknowledged. The contrast assertion uses the actual secondary token.

Follow-ups: Owner visual acceptance in DFSorter Dev after restart. Blocked: None.

## Review

### R1 — 2026-12-17
Verdict: fix needed
Reviewed: 37e05bc..3244d3a (P29 commits; 1b6e42e is the unrelated P28 acceptance)
Checks run:
- `uv run pytest -q -s tests/test_lite_browse.py::test_working_area_glass_normalizes_thumbnails_and_stays_inside_frames tests/test_work_glass.py` → 11 passed; seed 1.31 ms, field 7.21 ms. Accepted from Execution notes at 3e1483a (3244d3a changes only the plan files).
- Diff review of `work_glass.py` and `theme.py`: four quarter averages, an HSL boost clamped to 1, a per-row bilinear `QLinearGradient`, and the v3 tokens except `work_glass_luma` 0.06 (reviewer).
- `.scratch/2026-12-17-029-gradient/full-dark-editing-t2.png` and `comparison.txt`: runtime corners are `#0b0a0c`–`#1b1209`, against v3's `#261f25`–`#683d17`; the working area reads near-black, darker than the P26/P27 glass (reviewer).
- Contrast computed by the reviewer (WCAG relative luminance) against the theme secondary token `#A1B1C0` (L = 0.428, so a background must stay at or below L = 0.0563 for 4.5:1): the v3 corners from the three board thumbnails give 3.86–6.44:1 for secondary text and 6.1–10.2:1 for primary `#D7DCE2`.
Findings:
- **R1-A** [must] `theme.py` `work_glass_luma` 0.06 — meeting Q6 by lowering the global luma target makes every clip near-black, the opposite of the owner's "far more vibrant". The cause is the planner's Q6, which measured contrast on the brightest corner any test thumbnail produces (a pure-blue image) and allowed only a global fix. Q6 is amended: restore `work_glass_luma` 0.24 (v3), then clamp each corner color's WCAG relative luminance to at most the value that gives 4.5:1 for the theme's secondary text token (`text_secondary`, currently `#A1B1C0`, giving 0.0563), computed from the token at runtime rather than hard-coded. Lower the corner's HSL lightness while keeping hue and saturation. Ordinary clips then stay at or very near v3 and only the bright corners dim. Check: the Q6 test asserts ≥ 4.5:1 for secondary and ≥ 7:1 for primary text on every corner, for the pure-blue thumbnail and the three board thumbnails. A new assertion checks that board thumbnail t1's top-left corner is within 12 RGB levels of v3's `#683d17` after the clamp. Recapture the nine pages.
- **R1-B** [note] The contrast in Execution notes was measured against `#9AA4AE`, a color the planner's render script used. The app's secondary token is `#A1B1C0`; R1-A uses the token.

### R2 — 2026-12-17
Verdict: pass
Reviewed: 933bfad..ee1f4eb
Checks run:
- The targeted tests (10 passed, the Light cover case deselected), scoped Ruff and `git diff --check`: accepted from Execution notes at bce421e (ee1f4eb changes only the plan files).
- `.scratch/2026-12-17-029-gradient/r2_probe.py` at ee1f4eb → corners for the three board thumbnails: `#3b4448 #3d4240 #3a3b3a #353534`, `#633814 #5a2f0d #5c350f #57350a`, `#4e403c #3f4254 #332a2a #271f25`. These are within a few levels of v3 (`#683d17` vs `#633814`) (run by the reviewer).
- Pixel samples of `.scratch/2026-12-17-029-gradient/r1/full-dark-editing-t{0,1,2}.png` → `#394045…`, `#5d3616…`, `#483c3b…`, matching the probe once the 10% veil and grain are applied. The top-level captures in that folder are the stale R0 set; the `r1/` set is current (reviewer).
- Diff review of bce421e: the luma target is back to 0.24, and `_clamp_corner` binary-searches HSL lightness to the WCAG luminance limit derived from `text_secondary` at runtime. The S2 spread assertion moved to the toned seed before the clamp, as agreed with the executor; the rendered spread is 0.1693 (reviewer).
- Review sheet `.scratch/2026-12-17-029-review/sheet.html`: Editing, Browse and Export for the three thumbnails (reviewer).
Earlier findings:
- R1-A [must] fixed (bce421e), verified by the probe and captures above.
- R1-B [note] addressed: contrast is now measured against `text_secondary`.
Findings: none new. Owner check left: the live look in DFSorter Dev after a restart.
