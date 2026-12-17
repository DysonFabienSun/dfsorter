# P29 — A two-tone violet glass from the current clip
<!-- File plans/029-vibrant-corner-gradient.md; ID P29. IDs: DFDesign standards/ids.md. -->

Status: done
Base: 5cbb14a
Created: 2026-12-17 · Approved: 2026-12-17 · Redirected: 2026-12-17 (R3, Q7; R5, Q8)

> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal
**Refined in R5 (owner, Q8):** keep Q7's violet tint, but as a two-tone diagonal gradient between a main and a second clip color, plus a light glass streak. S8–S11 carry this out.

**Redirected in R3 (owner, Q7):** the clip no longer replaces the violet. The Dark working area on clip pages stays the Home violet (`work_surface`), shifted to a slightly different shade by the current clip's main color: a capped hue turn, a little more saturation and almost no lightness change. Gray clips leave it unchanged. S4–S7 carry this out; S1–S3 remain as history. The original goal follows.

Original goal: the Dark working area on clip pages (Browse, Editing, Export) shows a smooth, clearly colored gradient taken from the current clip's main colors. It replaces the blocky blurred-thumbnail glass. There is no image detail and no blockiness, and tab switching stays as fast as P27 left it.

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

- Q7 Look (owner, 2026-12-17, R3; supersedes Q1, Q2, Q4 and Q6 for the look). Owner: "the idea of these colors is not quite this. It's more that it would edit the original purple to be a slightly different shade, using an algorithm. It shouldn't edit the theme too much." Board `.scratch/2026-12-17-violet-tint/board.html`, pick Q13b ("It is exactly what I wanted"). The reference implementation is `hue_of` and `nudge` in `.scratch/2026-12-17-violet-tint/render.py`, variant `b`. The field is a single flat color plus grain, with no gradient, veil or thumbnail detail:
  - Base: the theme's `work_surface` token, read at runtime (Dark `#1D1B28`, HSL hue ≈ 249°, saturation ≈ 0.194, lightness ≈ 0.131).
  - Sample: scale the centered crop of the thumbnail to the 16×18 seed (as `_saturation_adjusted_seed` does, with no saturation change and no toning). Over all seed pixels, compute HSL chroma `c = s × (1 − |2l − 1|)` per pixel; skip achromatic pixels (hue < 0) for the hue. The clip hue is the chroma-weighted circular mean of hue. Mean chroma and mean lightness divide by the total pixel count, including achromatic pixels.
  - Weight: `w = min(1, mean_chroma / 0.12)`, so a gray clip gives w ≈ 0 and leaves the violet as it is.
  - Hue: take the signed shortest distance from the base hue to the clip hue, in (−180°, 180°]. Clamp it to ±45°, multiply by `w` and add it to the base hue. A warm clip turns the violet toward plum and never reaches orange.
  - Saturation: base + 0.16 × `w`, clamped to 1.
  - Lightness: base + 0.04 × (mean_lightness − 0.3), clamped to [0.11, 0.16].
  - Field: fill with that color, then the existing grain overlay at `work_glass_grain`. No veil.
  - Tokens (Dark): remove `work_glass_luma`, `work_glass_saturation`, `work_glass_hue`, `work_glass_hue_mix`, `work_glass_veil`, `work_glass_veil_opacity` and `work_glass_corner_boost`. Add `work_glass_hue_cap` 45 (degrees), `work_glass_saturation_gain` 0.16, `work_glass_full_chroma` 0.12, `work_glass_lightness_gain` 0.04, `work_glass_lightness_pivot` 0.3, `work_glass_lightness_min` 0.11 and `work_glass_lightness_max` 0.16. Keep `work_glass_grain`. `work_glass_luma` is the "glass on" sentinel in `theme.py` (`work_fill`), `ui.py` (`queue_work_glass`, `refresh_work_glass`) and `widgets.py` (`glass_source_available`, `work_glass`). Switch every check to `work_glass_hue_cap`.
  - Remove code that becomes dead (`_tone_seed`, `_luminosity`, `_set_luminosity`, the corner gradient, `_clamp_corner`, `_corner_color`). Keep `_relative_luminance` only if a test or the contrast guard uses it. `build_glass_seed` may return the single tint `QColor`. Keep its name and the `PanelGround` caching (one build per source, size-keyed LRU) unchanged.
  - Contrast: the lightness ceiling of 0.16 keeps every result far below the luminance needed for 4.5:1 secondary text, so no clamp is needed. A test asserts it (S5).
  - Q5 still holds: the same pages, sources, caching, covers, Light without glass, the no-thumbnail fallback (flat `work_surface`) and the P27 pacing.

- Q8 Two-tone glass (owner, 2026-12-17, R5; extends Q7 and replaces its single flat color). Owner: "Maybe a bit more of a GRADIANT? … identify a few different primary and secondary colors … more like somewhat of a transition … bring a bit of the glass feel back". Boards: `.scratch/2026-12-17-violet-gradient/board.html` (Q14a, "I much prefer two tone diag's color variety"; the frosted option was rejected as "too dark in concept") and `.scratch/2026-12-17-diag-glass/board.html` (Q16d, glass streak). The reference implementation is `seed`, `stats`, `nudge`, `palette`, `palette_colors`, `grad_a` and `streak` in `.scratch/2026-12-17-diag-glass/render.py`; the target look is its `assets/t{n}-d.png`.
  - Seed: the centered crop scaled to 32×36 (it was 16×18), once per source.
  - Overall clip color: Q7's chroma-weighted circular mean hue and mean chroma over the seed.
  - Palette: a 12-bin hue histogram (30° bins) weighted by HSL chroma. Bins are taken in descending weight, skipping a bin under 15% of the top bin's weight or within 50° of a hue already taken (the bin's hue is its chroma-weighted circular mean). Each palette entry records its hue, mean chroma per pixel in the bin, and share of the seed's pixels.
  - Light and dark: sort the seed's HSL lightness values. `bright` is the mean of the top third and `dark` the mean of the bottom third.
  - `nudge(hue, chroma, light)` is Q7's rule with new lightness values: weight `w = min(1, chroma / 0.12)`, hue turn clamped to ±45° × `w`, saturation base + 0.16 × `w`, lightness base + 0.12 × (light − 0.3) clamped to [0.10, 0.19].
  - Main color: `nudge(overall hue, overall chroma, bright)`.
  - Second color: if the palette has a second entry, `nudge(its hue, max(its chroma × min(1, 4 × its share), overall chroma × 0.5), dark)`. Otherwise `nudge(overall hue, overall chroma × 0.4, dark)`.
  - Tone spread: if the two lightnesses differ by less than 0.04, raise the main color's lightness by 0.025 (at most 0.19) and lower the second color's by 0.02 (at least 0.10).
  - Field, per size: a linear gradient from the main color at the top-left corner (0, 0) to the second color at the bottom-right corner (w, h). Then the streak: a white linear gradient from (0.2w, 0) to (0.75w, 0.55h) with alpha 0 at stops 0, 0.38, 0.62 and 1, and alpha 13/255 at 0.5. Then a 3 px top edge fading from white alpha 20/255 to 0. Then the existing grain. No veil.
  - Tokens (Dark): set `work_glass_lightness_gain` 0.12, `work_glass_lightness_min` 0.10 and `work_glass_lightness_max` 0.19. Add `work_glass_tone_spread` 0.04, `work_glass_palette_min_share` 0.15, `work_glass_palette_separation` 50 (degrees), `work_glass_streak_alpha` 13 and `work_glass_edge_alpha` 20. The other Q7 tokens and the `work_glass_hue_cap` sentinel stay as they are.
  - `build_glass_seed` returns the two colors (a tuple). `glass_field` draws the gradient, streak, edge and grain. The caching, LRU, covers, pages, Light (no glass) and no-thumbnail fallback (flat `work_surface`, no streak) are unchanged.
  - Contrast: the board renders measured at least 5.2:1 for `text_secondary` everywhere, including the top edge. The S9 test asserts at least 4.5:1 for secondary and at least 7:1 for primary text over the whole rendered field. No clamp is needed unless the test fails; if it does, stop and ask.

## Constraints
- New-source build (seed + corners) ≤ 10 ms median, and a warm field ≤ 15 ms at 1600×1000 (P27 budgets).
- Same-clip page switches still build nothing (`test_switching_pages_keeps_home_glass_seed` must keep passing; rename it only if its name now misleads).
- Do not touch the transition timing code or the splitter minimums from P27.

## Steps
- [x] S1 Corner gradient and tokens. Replace the seed-upscale field in `work_glass.py` with the four-corner gradient (Q1, Q3, Q4) and set the Dark tokens (Q2). — check: `uv run pytest tests/test_work_glass.py` passes with the budgets met. A new test with a thumbnail that is pure red on the left and pure blue on the right asserts that the field's left edge is redder than its right edge, the right edge is bluer, both corners have HSL saturation ≥ 0.45, and adjacent pixels along a row never differ by more than 3 per channel apart from the grain (test with the grain set to 0).
- [x] S2 Update the old-look tests. In `test_working_area_glass_normalizes_thumbnails_and_stays_inside_frames`, keep the luma-spread check at the new target (tolerance may widen to 0.04 and must be recorded), replace `saturation ≤ 0.35` with `saturation ≥ 0.45` for the blue thumbnail, and keep the fallback and Light checks. Add the Q6 contrast check. — check: `uv run pytest tests/test_lite_browse.py::test_working_area_glass_normalizes_thumbnails_and_stays_inside_frames tests/test_work_glass.py` → pass.
- [x] S3 Spec. Update `specs/ui-layout-guide.md` § Working area: the four-corner gradient, the new tokens and the 16×18 seed, replacing the seed-upscale and blur text. — check: diff review.

- [x] S4 Violet tint and tokens (Q7). Replace the corner gradient in `work_glass.py` with the tint, set the Dark tokens, switch the sentinel checks and remove the dead code. — check: `uv run pytest tests/test_work_glass.py`. Remove or replace the obsolete red/blue gradient test, and keep the budgets (new-source build ≤ 10 ms median, warm field ≤ 15 ms at 1600×1000) and the same-clip and page-switch tests. New unit tests on `build_glass_seed`, each a solid-color 160×90 thumbnail unless stated:
  - a mid-gray `#808080` gives `work_surface` within 1 RGB level;
  - an orange `#E07020` (hue ≈ 25°) gives hue 249° + 45° = 294° ± 1°, and saturation base + 0.16 ± 0.01;
  - a blue `#3050E0` (hue ≈ 229°) gives the clip hue within ±1° (the turn is under the cap);
  - a near-gray warm `#84837F` (chroma ≈ 0.02, so w ≈ 0.16) moves the hue less than 10°;
  - with grain at 0, the field is one color at every pixel.
- [x] S5 Update the old-look tests. In `tests/test_lite_browse.py::test_working_area_glass_normalizes_thumbnails_and_stays_inside_frames`, replace the luma-spread and `saturation ≥ 0.45` checks. Every test thumbnail must give a field hue within 45° of the base hue and HSL lightness in [0.11, 0.16]. Contrast must be ≥ 4.5:1 for `text_secondary` and ≥ 7:1 for `text_primary`. Keep the fallback and Light checks. Drop the `_toned_seed` import. — check: `uv run pytest tests/test_lite_browse.py::test_working_area_glass_normalizes_thumbnails_and_stays_inside_frames tests/test_work_glass.py -k "not light"` → pass, plus one run of the Lite Browse case, which covers Light.
- [x] S6 Spec. Rewrite `specs/ui-layout-guide.md` § Working area for the violet tint (Q7): base token, sampling, weight, caps, tokens and flat fill with grain. Replace the four-corner gradient text. — check: diff review.
- [x] S7 Board parity and captures. Running the reference picks in `.scratch/2026-12-17-violet-tint/render.py` (indices `3, len//2, -4, len//4, 3*len//4` of the sorted `cache/thumbnails/*.png`) through the new code with grain 0 gives the board colors within 2 RGB levels, listed in `.scratch/2026-12-17-violet-tint/assets/colors.json` under `t{n}-b` (for example `t1-b` `#2c162e`, `t0-b` `#1a1926`). Then make nine 1600×1000 Dark `widget.grab()` captures (Browse, Editing and Export × t0–t2) in `.scratch/2026-12-17-029-gradient/r3/`, with a short `comparison.txt`. — check: a parity script in that folder exits 0.

- [x] S8 Two-tone glass (Q8). Change `work_glass.py` and the Dark tokens. — check: `uv run pytest tests/test_work_glass.py -k "not light"`, budgets as before. Update the unit tests:
  - a mid-gray `#808080` thumbnail gives two colors with the base hue ±1°, base saturation ±0.01, and lightness at least 0.04 apart;
  - an orange `#E07020` main color has hue 294° ± 1°;
  - a thumbnail split into a left half `#E07020` and a right half `#3050E0` gives a main color and a second color whose hues differ by at least 30°;
  - with grain 0, the field's top-left pixel (below the 3 px edge) is closer to the main color and the bottom-right pixel closer to the second color, and adjacent pixels along a row and a column differ by at most 3 per channel, except across the streak's own stops and the edge.
- [x] S9 Lite Browse test. In `test_working_area_glass_normalizes_thumbnails_and_stays_inside_frames`, the hue-distance check (≤ 45°) and the lightness range become [0.10, 0.19] plus the streak. Assert lightness only on field corners other than the top edge, and assert contrast (≥ 4.5:1 secondary, ≥ 7:1 primary) on a sampled grid over the whole field, every 25 px, including row 0. — check: `uv run pytest tests/test_lite_browse.py::test_working_area_glass_normalizes_thumbnails_and_stays_inside_frames tests/test_work_glass.py -k "not light"` → pass, plus one run of the Lite Browse case.
- [x] S10 Spec. Update `specs/ui-layout-guide.md` § Working area for Q8. — check: diff review.
- [x] S11 Board parity and captures. With grain 0, the five reference picks (same indices as S7) through the new `build_glass_seed` match the two colors in `.scratch/2026-12-17-violet-gradient/assets/colors.json` `t{n}-a` within 2 RGB levels per channel (for example `t1-a` `#3a1d3d` → `#1a1320`). Make nine 1600×1000 Dark `widget.grab()` captures in `.scratch/2026-12-17-029-gradient/r5/` with `parity.py` and `comparison.txt`. — check: the parity script exits 0.

## Acceptance checks
- [x] The S1 and S2 commands → pass; record the seed and field medians.
- [x] Full Dark captures of Browse, Editing and Export at 1600×1000 with three real thumbnails from `cache/thumbnails/` (the same three `src/vibrant.py` picks), compared with `assets/t*-vib-v3.png`, saved under `.scratch/2026-12-17-029-gradient/` with `widget.grab()` only.
- [x] S4–S7 checks pass; record the seed and field medians.
- [x] S8–S11 checks pass; record the seed and field medians.
- [x] Owner: the two-tone violet glass looks right in the live app (restart DFSorter Dev first). Accepted 2026-12-17.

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

### R3 execution — 2026-12-17

Baseline: `d23f79e`. Worktree clean. The R2 implementation still uses the four-corner gradient and the original sentinel. `uv run pytest -q -s tests/test_lite_browse.py::test_working_area_glass_normalizes_thumbnails_and_stays_inside_frames tests/test_work_glass.py` → 11 passed in 9.77 s. Seed median 1.34 ms and warm 1600 × 1000 field median 7.66 ms.

- S4: `4d9395c`. `uv run pytest -q -s tests/test_work_glass.py -k 'not light'` → 13 passed, 1 deselected. Seed median 0.24 ms, warm field median 3.11 ms. The same-clip page switches reused the seed. Scoped Ruff passed.

- S5: `5de085c`. `uv run pytest -q -s tests/test_lite_browse.py::test_working_area_glass_normalizes_thumbnails_and_stays_inside_frames tests/test_work_glass.py -k 'not light'` → 14 passed, 1 deselected in 7.99 s. Seed median 0.24 ms and warm field median 2.97 ms. Running the Lite Browse case alone → 1 passed, including Light and the no-thumbnail fallback. Minimum contrast was 12.32:1 primary and 7.16:1 secondary. Scoped Ruff passed.

- S6: `e4eb59f`. Reviewed the Working area diff against the Q7 implementation and tokens. `git diff --check` passed.
- S7: On `e4eb59f`, `QT_QPA_PLATFORM=offscreen`, `uv run python .scratch/2026-12-17-029-gradient/r3/parity.py` → exit 0. All five sorted-cache picks match the saved Q13b RGB colors exactly with grain at zero. Nine 1600 × 1000 Dark window grabs were saved with grain enabled.
- R3 acceptance: the S5 run on `5de085c` exercised the final application code. The later commits change the specification and plan records. Theme-parametrized checks used Dark only under the project testing rule. The Lite Browse case explicitly exercised Light and fallback.

Evidence: `.scratch/2026-12-17-029-gradient/r3/parity.py`, `.scratch/2026-12-17-029-gradient/r3/comparison.txt` and `.scratch/2026-12-17-029-gradient/r3/full-dark-{browse,editing,export}-t{0,1,2}.png`.

Follow-ups: Owner visual acceptance in DFSorter Dev after restart.

Blocked: None.

Summary: Dark Browse, Editing and Export keep the Home violet and tint it toward the current clip. Achromatic thumbnails return the base violet. The five board samples match exactly, and the seed and field medians meet the P27 budgets. The guide now documents the tint and fallback.

### R5 execution — 2026-12-17

Baseline: `5b1b394`. Clean worktree. The current implementation is the Q7 single-tint field. `uv run pytest -q -s tests/test_lite_browse.py::test_working_area_glass_normalizes_thumbnails_and_stays_inside_frames tests/test_work_glass.py -k 'not light'` → 14 passed, 1 deselected. Seed median 0.25 ms and warm 1600 × 1000 field median 3.65 ms.

- S8: `9552747`. `uv run pytest -q -s tests/test_work_glass.py -k 'not light'` → 14 passed, 1 deselected. Seed median 1.21 ms, warm field median 3.57 ms. Same-clip page switches reused the seed. Scoped Ruff and `git diff --check` passed.
- S9: `36376d1`. `uv run pytest -q -s tests/test_lite_browse.py::test_working_area_glass_normalizes_thumbnails_and_stays_inside_frames tests/test_work_glass.py -k 'not light'` → 15 passed, 1 deselected in 14.29 s. Seed median 1.23 ms and warm field median 3.14 ms. The Lite Browse case alone → 1 passed in 1.48 s, including Light and fallback. Minimum contrast across the sampled grid was 8.13:1 primary and 4.72:1 secondary. An RGB32 corner rounded from 0.19 to 0.190204 lightness, so the rendered-corner bound allows half an RGB level. Scoped Ruff and `git diff --check` passed.
- S10: `fd52bc4`. Reviewed the Working area diff against Q8 and the implementation. `git diff --check` passed.
- S11: On `fd52bc4`, `QT_QPA_PLATFORM=offscreen` with `uv run python .scratch/2026-12-17-029-gradient/r5/parity.py` → exit 0. Both Q14a endpoints for all five thumbnails match exactly. Each sampled field matched Q16d exactly at 800 × 950, including the three top-edge rows. Nine 1600 × 1000 Dark window grabs were saved with grain enabled.
- R5 acceptance: The S9 runs on `36376d1` cover the final application code and tests. The later commits update the spec and plan records. Seed median 1.23 ms and warm 1600 × 1000 field median 3.14 ms.

Evidence: `.scratch/2026-12-17-029-gradient/r5/parity.py`, `.scratch/2026-12-17-029-gradient/r5/comparison.txt` and `.scratch/2026-12-17-029-gradient/r5/full-dark-{browse,editing,export}-t{0,1,2}.png`.

Follow-ups: Owner visual acceptance in DFSorter Dev after restart.

Blocked: None.

Summary: Dark Browse, Editing and Export shade the current theme's violet using two clip-derived colors, with a diagonal streak and fading top edge. The Q14a endpoints and sampled Q16d fields match the boards exactly. The rendered-corner lightness check accounts for RGB32 rounding. The Working area guide documents the palette, gradient and overlays.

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

### R3 — 2026-12-17 (owner redirect)
Verdict: fix needed
Reviewed: owner reaction to the R2 result, before a live check
Findings:
- **R3-A** [must] The look is wrong in concept, not in tuning. P29 replaces the violet with the clip's own colors, so a warm clip turns the whole area orange. The owner wants the Home violet kept and only shifted to a slightly different shade. Q7 records the chosen algorithm (board pick Q13b). Carry out S4–S7. The R1 and R2 results stay as history.

### R4 — 2026-12-17
Verdict: pass
Reviewed: d23f79e..d578391
Checks run:
- `QT_QPA_PLATFORM=offscreen uv run python .scratch/2026-12-17-029-gradient/r3/parity.py` → exit 0. All five board picks match the Q13b colors exactly (run by the reviewer).
- The focused tests (14 passed, Light cover case deselected; the Lite Browse case separately with Light and fallback), scoped Ruff and `git diff --check`: accepted from Execution notes at 5de085c. The later commits change only the spec and the plan.
- Diff review of `work_glass.py`, `theme.py`, `ui.py`, `widgets.py` and the tests against Q7. The chroma-weighted circular mean, ±45° cap × weight, saturation gain and lightness clamp follow the reference. The sentinel moved to `work_glass_hue_cap` in all five places. The dead toning, corner and clamp code is gone. The obsolete red/blue test has been replaced by the gray, orange, blue, near-gray and flat-field tests (reviewer).
- `.scratch/2026-12-17-029-gradient/r3/full-dark-editing-t1.png`: the warm clip gives a plum-violet working area, the same as board b (reviewer).
Findings:
- **R4-A** [note] A fully achromatic thumbnail returns `work_surface` exactly and skips the small lightness term that near-gray clips get (at most about 2 RGB levels). The difference cannot be seen; recorded only.
Owner check left: the live look in DFSorter Dev after a restart.

### R5 — 2026-12-17 (owner refinement)
Verdict: fix needed
Reviewed: owner reaction to the R4 result
Findings:
- **R5-A** [must] The single flat tint reads as "a rather solid color". The owner wants a transition between a main and a second clip color and some glass back, but nothing that darkens the area. Q8 records the picks (Q14a two-tone diagonal, Q16d glass streak). Carry out S8–S11. Q7's hue and saturation rule stays.

### R6 — 2026-12-17
Verdict: pass
Reviewed: 5b1b394..31fafcd
Checks run:
- `QT_QPA_PLATFORM=offscreen uv run python .scratch/2026-12-17-029-gradient/r5/parity.py` → all five Q14a endpoint pairs match the board exactly (for example `t1` `#3a1d3d` → `#1a1320`), and the Q16d fields match with RGB delta 0 outside the labels (run by the reviewer).
- The S8/S9 tests (14 and 15 passed; the Lite Browse case alone with Light and fallback), scoped Ruff and `git diff --check`: accepted from Execution notes. The minimum contrast was 8.13:1 primary and 4.72:1 secondary, and the medians were seed 1.23 ms and field 3.14 ms.
- Diff review of `work_glass.py` and `theme.py` against Q8. The 32×36 seed, the 12-bin palette with its 15% and 50° rules, the bright and dark thirds, `_nudge` with the new lightness range, the tone spread, and the diagonal, streak, edge and grain all follow the reference. The fallback has no streak (reviewer).
- `.scratch/2026-12-17-029-gradient/r5/full-dark-editing-t1.png`: the plum top-left fades to dark violet at the bottom right, with the soft streak, matching board Q16d (reviewer).
Findings: none. Owner check left: the live look in DFSorter Dev after a restart.

