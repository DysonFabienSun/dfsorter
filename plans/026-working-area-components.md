# P26 — Working-area components follow the violet, and a consistent dull glass

Status: done
Base: a5c5bc6
Created: 2026-12-17 · Approved: 2026-12-17

> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal
Inside the working area (P25: the right column on every page), cards, buttons, inputs, lists, chips and their hover and pressed states look like part of the violet surface instead of slate patches on top of it. In Dark they let the frosted glass show through. The Dark glass itself is rebuilt as a dull, consistent acrylic in today's tone: every clip tints the working area by the same small amount, with a soft trace of the clip and a fine grain, instead of P25's stretched, clip-dependent glow.

Glass: owner picked D19f-Q1c after boards D19–D19f ("Perfect. I take C."). Rubric: DFDesign `art/app-themes/dfsorter/passes/19f-dull-glass/board.html`, option c (MW4 and VALORANT).
Owner, 2026-12-17, with a Full Dark Home capture (`.scratch/2026-12-17-work-area-items/owner-home-dark.png`): "On anything with in-built items, it doesn't follow the purple, so it looks very strange. Home and games in particular, for example."

## Context
Verified at Base `d6af77c` (P25 R2 pass, not yet accepted).
- **Working area:** `WorkAreaFrame` (`src/dfsorter/widgets.py`) holds `content_panel` and the Browse preview, clip and Lite share frames (`ui.py`, `browse.py`).
  - `stylesheet()` in `src/dfsorter/theme.py` has `WorkAreaFrame …` rules that override only the plain container backgrounds (`work_fill`), the library search, the verdict track (`work_track`) and pressed or checked fills (`work_active`).
  - Everything else inside uses the slate component tokens: `surface_raised`, `surface_subtle`, `surface_control`, `surface_prominent_neutral`, `surface_hover`, `surface_pressed`, `border_default`, `border_subtle`, `border_strong` and `button_edge_light`/`_dark`. They appear about 105 times in `stylesheet()`, mostly `border_subtle` (23), `border_default` (17), `surface_hover` (17), `surface_pressed` (13) and `surface_subtle` (12).
- **Painters:** custom painters read colors through `widget_colors(widget)` (`theme.py`, returns the window's `theme_colors`) or the global `COLORS`. Inside the working area these include:
  - `CaptureFolderDelegate.paint` (`widgets.py:1833-1836`): folder card fill `surface_raised` / `surface_hover`, border `border_panel`.
  - `widgets.py:685`, `:748`, `:1967`.
  - `session_queue.py:282`, `ui_menus.py:99`, `ghost_input.py:110`.
- **P25 glow today:** `PanelGround.set_glow_source` and `work_glow` (`widgets.py`) shrink the thumbnail to 32 px, multiply saturation by 0.5 and value by 1.25 (HSV), and stretch it over `content_panel`'s rectangle, ignoring aspect. `PanelFrame.paintEvent` paints it at `work_glow_opacity` 0.6 under `work_surface` at `work_tint_opacity` 0.82. The result: about 11% is visible, it varies strongly by clip, and it shows HUD shapes under the Clip and Share panels.- **Theme-switch time after P25 R1-A:** Full 974 ms, Lite 94 ms (`.scratch/2026-12-16-025-working-area/timing-r1.py`).

## Decisions
- **Translucent components.** Inside the working area, component surfaces and borders become overlays that take the violet (and, in Dark, the glass) from beneath. New tokens in `THEMES` and `LITE_SLATE`, used only for descendants of `WorkAreaFrame`:

  | Role (replaces) | Dark | Light |
  |---|---|---|
  | `work_raised` (`surface_raised`, `surface_subtle`) | `rgba(255,255,255,0.04)` | `#FFFFFF` |
  | `work_hover` (`surface_hover`) | `rgba(255,255,255,0.07)` | `rgba(76,60,140,0.06)` |
  | `work_pressed` (`surface_pressed`) | `rgba(255,255,255,0.11)` | `rgba(76,60,140,0.10)` |
  | `work_prominent` (`surface_prominent_neutral`) | `rgba(255,255,255,0.10)` | `#FFFFFF` |
  | `work_control` (`surface_control`), Full | `rgba(0,0,0,0.22)` (sunken) | `#FFFFFF` |
  | `work_control` (`surface_control`), Lite | `rgba(255,255,255,0.07)` (filled) | `#FFFFFF` |
  | `work_border` (`border_default`) | `rgba(255,255,255,0.10)` | `rgba(76,60,140,0.18)` |
  | `work_border_subtle` (`border_subtle`, `border_panel` inside painters) | `rgba(255,255,255,0.06)` | `rgba(76,60,140,0.10)` |
  | `work_border_strong` (`border_strong`) | `rgba(255,255,255,0.18)` | `rgba(76,60,140,0.30)` |
  | `work_edge_light` / `work_edge_dark` (`button_edge_light` / `_dark`) | `rgba(255,255,255,0.14)` / `rgba(0,0,0,0.30)` | `rgba(76,60,140,0.18)` / `rgba(76,60,140,0.26)` |

  P25's `work_track` (verdict track and library search) and `work_active` (checked Unsorted segment) are unchanged. Text, accent, status, rating and game colors are unchanged.
- **QSS mechanism.** Build the working-area rules from the same `stylesheet()` source. Render the rules that reference any replaced token with the working-area values, prefix every selector with `WorkAreaFrame `, and append them after the base rules in the one window or application sheet, as P25 R1-A did. Do not use per-frame `setStyleSheet`. Pseudo-states (`:hover`, `:pressed`, `:checked`, `:disabled`) keep their structure. Popups that are top-level windows (menus, combo popups, tooltips) are not descendants and stay slate.
- **Painter mechanism.** `widget_colors(widget)` returns the window's working-area palette (window colors with the table's replacements applied) when `widget` is a `WorkAreaFrame` or has one among its ancestors; otherwise it behaves as today. Build that palette per theme apply. Painters listed in Context that read the global `COLORS` for these tokens switch to `widget_colors(self)` (or the delegate's parent) so they pick up the working-area values. Painters outside the working area are unaffected.
- **D19f-Q1c dull glass (Dark only), replacing P25's glow** (owner: "Perfect. I take C."). Build one field image per clip and field size (`content_panel`'s rectangle in `panel_ground` coordinates) from the library's current clip thumbnail, as P25 does. In order:
  1. **Crop:** center-crop the thumbnail to the field's aspect ratio (cover). Never stretch.
  2. **Desaturate:** HSL saturation ×0.5.
  3. **Blur:** the equivalent of a 40 px Gaussian at field resolution. Downscale to 1/8 of the field size, apply three passes of a 5 px separable box blur with edge clamping, then scale up smooth.
  4. **Luminosity:** take the mean Rec. 709 luma of the blurred field (sRGB / 255, every 4th pixel). If it is above 0.10, paint black at alpha min(0.92, 1 − 0.10 / mean). Otherwise paint white in Screen mode at alpha min(0.5, (0.10 − mean) / (1 − mean)).
  5. **Hue blend:** a W3C "color" blend (the hue and saturation of `#3A3350` with the field's luminosity, using SetLum from the W3C Compositing spec), mixed at 20%. Do this per pixel on the 1/8-scale image before upscaling. The luminosity step may also run there.
  6. **Veil:** `#1D1B28` at 60% over the field.
  7. **Grain:** a 128 × 128 grayscale noise tile (fixed seed), tiled with `QPainter.CompositionMode_Overlay` at 3.5%.

  **Painting:** working-area frames paint their slice of the field at full opacity, replacing P25's glow and tint (retire `work_glow_opacity` and `work_tint_opacity` so the old path is unused), then the D15 edge on top.

  **Fallback:** with no current clip or thumbnail, paint opaque `#1D1B28` plus the grain.

  **Bounds:** the mpv video stays opaque and untouched. The glass never reaches the gutters, navigation or library side (D17c). Light keeps its flat lavender (D18-Q2a).

  **Tokens (Dark only):** `work_glass_luma` 0.10, `work_glass_saturation` 0.5, `work_glass_blur` 40, `work_glass_hue` `#3A3350`, `work_glass_hue_mix` 0.2, `work_glass_veil` `#1D1B28`, `work_glass_veil_opacity` 0.6, `work_glass_grain` 0.035.
- **Components on glass:** the translucent component overlays above sit on the glass field as they do on the flat surface.- **Primary and semantic controls stay solid.** Primary buttons (accent fill, Lite commit fill), danger, success and warning soft fills, selection (`accent_selection`), focus rings and the timeline keep their current colors.
- **Performance.** Theme-switch time stays within 20% of P25 R1 (Full ≤ 1170 ms, Lite ≤ 113 ms) with the same timing script. A breach is recorded and reported, not worked around by dropping coverage.

## Constraints
- No layout, size or text changes. Library side unchanged.
- Reuse `stylesheet()` and `widget_colors()`. No hard-coded colors in widgets.
- Run only the tests named per step (Dark cases, plus Light where a step names it), per AGENTS.md.

## Steps
- [x] S1 Tokens and the working-area palette. Add the table's tokens to `THEMES` and `LITE_SLATE`, add a helper that builds the working-area palette from window colors, and make `widget_colors()` return it inside `WorkAreaFrame`. — check: a focused test asserts that for a widget inside `content_panel`, `widget_colors()` returns `work_raised`'s value for `surface_raised`, and that for a library-side widget it returns the slate value, in Dark and Light, Full and Lite.
- [x] S2 QSS. Generate and append the prefixed working-area rules (QSS mechanism). Record the before and after timing. — check: a focused test grabs a neutral `QPushButton`, a `QLineEdit` and a `QComboBox` inside the Home working area. In Dark, each surface pixel differs from its slate counterpart and lies between the violet work surface and white for overlays (or darker, for sunken Full inputs). In Light, the input is `#FFFFFF`. The same controls on the library side keep slate values. Existing P25 working-area tests pass: `test_working_area_styles_reapply_to_frames_and_inputs`, `test_working_area_glow_uses_current_thumbnail_and_stays_inside_frames` and the Lite verdict tests.
- [x] S3 Painters. Folder cards and the painters listed in Context use the working-area palette. — check: a focused test paints a folder card in Dark Full Home and asserts its fill is not `#1A232D`, and its border is not `#27323D`. Existing folder-card, Review Queue and command-input painter tests pass.
- [x] S4 Dull glass. Replace the P25 glow processing and painting with the D19f-Q1c recipe, keeping the cache per clip id, thumbnail key and field size. — check: focused tests with synthetic thumbnails:
  - **Consistency:** bright, colorful blue, muted gray and near-black thumbnails give Clip-frame center pixels whose Rec. 709 lumas are within 0.02 of each other (Dark).
  - **Violet ceiling:** the colorful thumbnail's Clip pixel has HSL saturation ≤ 0.35.
  - **Confinement:** a gutter pixel stays `#0E131A`.
  - **Fallback:** with no current clip, the Clip pixel is within ±3 per channel of `#1D1B28`.
  - **Light:** the Clip pixel stays `#F8F6FF`.

  Update P25's glass test to these rules, keeping its confinement and Light coverage. Record the field-build time for one clip.
- [x] S5 Specs. Update `specs/ui-layout-guide.md`: the working area's component overlay table and mechanism, popups staying slate, and the dull glass recipe replacing the P25 glow. — check: diff review.
- [x] S6 Evidence. Adapt `.scratch/2026-12-16-025-working-area/capture.py` into `.scratch/2026-12-17-026-work-components/`. Capture at 1400 × 950, English:
  - Dark and Light, Full: Home, Games, Export, Review Queue, Browse.
  - Dark and Light, Lite: Home, Games, Browse.
  - Dark Full Home with a hovered folder card.
  - Dark Lite Browse with the muted MW4-style fixture, the colorful VALORANT-style fixture and no clip (glass rubric: D19f option c).

  Probe a folder card, a neutral button and an input in the working area against the library side. Report with `worker_done`. — check: captures and `probe.log` in that folder.

## Acceptance checks
- [x] S1–S4 tests pass.
- [ ] Dark Lite Browse glass matches D19f option c: today's dull violet tone, a soft blurred trace of the clip, fine grain, similar strength for muted and colorful clips, and no glass in the video, gutters or library side.
- [x] Dark Full Home matches the owner's complaint resolved: folder cards, Add folder / Games / Rescan buttons and the card borders read as violet glass, not slate. Compare with `.scratch/2026-12-17-work-area-items/owner-home-dark.png`.
- [x] Games (Full and Lite) inputs, tables and buttons inside the working area follow the violet; the library side and popups stay slate.
- [x] Light working area: white cards and inputs on lavender with violet-ink borders.
- [x] Browse unchanged apart from neutral controls (verdict switch, Share bar button) following the overlays.
- [x] Theme-switch timing recorded and within the Performance decision, or the breach is reported.

## Out of scope
- Library-side styling, popups and menus, accent and semantic colors, layout.
- DFDesign art record updates (the coordinator does them).

## Execution notes

Baseline c49d9f1, 2026-12-17. P25 working-area style and glow tests passed (3 cases). The P25 timing script measured 1065.5 ms Full and 96.1 ms Lite. The working tree was clean, and the drift from Context commit d6af77c was confined to plan records.

- S1: e6e4eec, test_working_area_painter_palette → 2 passed across Full, Lite, Dark and Light.

- S2: 76ca65d, Home neutral controls, P25 style and glow, and Lite verdict tests → 8 passed. timing-r1.py → Full 1150.1 ms and Lite 112.3 ms median, within both limits.

- S3: 97dad4d, folder-card, Review Queue and command-input checks → 8 passed. The strengthened card pixel assertion passed separately.

- S4: 1d68f01, final glass and style probes → 5 passed. 875 × 868 field builds for one 168 × 96 clip: 88.9 ms cold, 74.2 and 73.2 ms warm.

- S5: 355b4b3. Reviewed the UI Layout Guide diff and ran `git diff --check`.
- S6: 1920783 and bfba77a. The captures exposed inherited slate in the Games editor stack. The scoped stylesheet now carries the working-area fill into subclass containers. Qt also follows the QObject parent of some popups during QSS matching, so menus and combo popup viewports explicitly use the slate surface.

At final code commit bfba77a, `uv run --no-sync pytest -q "@.scratch/2026-12-17-026-work-components/acceptance-nodes.txt"` reported 18 passed in 35.62 s. The list includes Full and Lite palette, Home control and style cases, Lite verdict and glass cases, folder-card cases, Review Queue and command ghost cases. Scoped Ruff passed for the changed painter and theme modules and Lite Browse test. The pre-existing `ui.py` import-order warning also reproduces at baseline.

The P25 `timing-r1.py` script at bfba77a measured Full 2784.4 ms and Lite 248.3 ms. A separate rerun measured Full 2906.1 ms and Lite 275.6 ms. Both exceed the respective 1170 ms and 113 ms thresholds. Before the popup rules, 1920783 measured 1136.0 ms Full and 108.6 ms Lite. The final popup probe verified opaque `#131A21` samples in both menus and combo lists in both modes.

Evidence is in `.scratch/2026-12-17-026-work-components/`. The 20 English captures are 1400 × 950. See `probe.log`, `popup-probe.log`, `acceptance-tests.log`, `timing-final.log` and `timing-recheck.log`. Full Dark Home card fill and border are `#2A2C36` and `#33353E`, and hover raises them to `#31333D` and `#373841`. Games' Full input is `#171620` in Dark and `#FFFFFF` in Light. The Dark library and gutter probes remain `#131A21` and `#0E131A`. The empty Browse capture explicitly clears the loaded player after clearing the library selection. Native video pixels in the captures come from the fixture frame composited into the opaque video rectangle, following the P25 capture script.

Follow-ups:
- Profile the popup QSS during theme switches. Timing went over both budgets after the opaque slate popup rules were added.
- Review the D19f option c degree of consistency with the real fixtures. The MW4 and VALORANT Clip-region means were 0.0949 and 0.1229 Rec. 709 luma. The synthetic point-sample range passed the planned 0.02 threshold. The visual acceptance item remains open for the fixture difference.
- Existing P25-era import-order warning in `ui.py`.

Blocked: none.

Summary: Implemented violet component overlays, painter palettes and the cached Dark glass recipe. Full Home and Games show the overlays, the library stays slate, and Light uses white controls on lavender. The separate reviewer has the real-fixture comparison and reproducible timing breach to assess.

### Response to R1 — 2026-12-17

- R1-A [must] fixed in 7599737. Qt polish marks menus with a property and combo views with an object name. Flat QSS selectors restore their slate fills, and the generated QWidget rule covers plain working-area containers. The existing popup probe measured opaque `#FF131A21` for menus and combo views in Full and Lite. The unchanged P25 `timing-r1.py` measured medians of 1160.4 ms Full and 108.7 ms Lite against limits of 1170 ms and 113 ms. The 18 focused acceptance cases passed in 19.46 s, and scoped Ruff and `git diff --check` passed. Logs are in `.scratch/2026-12-17-026-r1-a/`.
- R1-B [should] awaits the owner’s decision on consistency across the real fixtures.
- R1-C [note] remains a follow-up in Execution notes.

## Review

### R1 — 2026-12-17
Verdict: fix needed
Reviewed: c49d9f1..05ef1e2
Checks run:
- `git log --oneline c49d9f1..HEAD` → one commit per step plus two S6 capture fixes (`1920783` Games containers, `bfba77a` popup slate); `05ef1e2` touches only the plan and the index (run by the reviewer).
- Test diff: the removed P25 glass assertions (glow saturation 0.5, bluer pixel) are replaced by the D19f rules; gutter `#0E131A`, Light `#F8F6FF` and the `#1D1B28` fallback are still asserted in `tests/test_lite_browse.py:58-77` (run by the reviewer).
- 18 acceptance nodes → 18 passed in 35.62 s at `bfba77a`, accepted from Execution notes (only plan files after).
- Captures and probes (20 PNGs, `probe.log`, `popup-probe.log`) → accepted from Execution notes. The reviewer inspected Full Dark Home (with hover), Full and Lite Dark Games, Full Light Games and Home, and Lite Dark Browse (muted, colorful, empty) against the owner's capture and D19f option c. The components follow the violet; the glass matches the dull tone.
- Timing → Full 2784 / 2906 ms, Lite 248 / 276 ms at `bfba77a` against a budget of 1170 / 113 ms; 1136 / 109 ms at `1920783` (before the popup rules), accepted from Execution notes.
Findings:
- **R1-A** [must] `src/dfsorter/theme.py` `_working_area_rules` (added in `bfba77a`): `WorkAreaFrame QMenu, WorkAreaFrame QComboBox QAbstractItemView, WorkAreaFrame QComboBox QAbstractItemView .QWidget { background: surface_panel }` takes the theme switch from 1136 to about 2850 ms in Full and from 109 to about 260 ms in Lite, more than double the P26 budget and slower than before P25 (2352 ms). Expected: popups stay opaque slate without deep descendant selectors. For example, mark popup menus and combo views with a dynamic property or object name where they are created, and style them with a flat selector, or give them an explicit palette. Then re-run the popup probe and `timing-r1.py` within the 1170 / 113 ms budget.
- **R1-B** [should] Glass consistency on real fixtures: the Clip-region mean luma is 0.095 for MW4 and 0.123 for VALORANT, against the 0.02 synthetic point-sample target, which passes. It is visually close and matches the D19f board. Owner's call: accept, or tighten the normalization (for example, measure luma after the veil and the hue blend).
- **R1-C** [note] Pre-existing import-order warning in `src/dfsorter/ui.py` (reproduces at baseline). Goes to Ideas.

### R2 — 2026-12-17
Verdict: pass
Reviewed: 18951cb..fcb81b5
Checks run:
- `git log --oneline 18951cb..HEAD` → `7599737` (R1-A, `theme.py` only), `fcb81b5` plan only (run by the reviewer).
- Diff review: popups are marked at `ApplicationStyle.polish` (`slatePopup` property on `QMenu`, `slateComboPopup` object name on combo views) and styled with flat selectors. The deep `WorkAreaFrame QComboBox QAbstractItemView .QWidget` rule and the hand-written `WorkAreaFrame .QWidget` rule are gone (run by the reviewer).
- `.scratch/2026-12-17-026-review-r2/capture.py full dark games` at `fcb81b5` → Full Dark Home, Home hover, Games and Review Queue recaptured. The Games working area stays violet after the `.QWidget` removal; probes show working `#1E1C29`, library `#131A21`, library input `#0E1318` (run by the reviewer).
- Popup probe → opaque `#131A21` menus and combo views in Full and Lite; 18 acceptance nodes → 18 passed; timing → Full 1160.4 ms, Lite 108.7 ms within the 1170 / 113 ms budget; accepted from Response to R1 at `7599737`.
Earlier findings:
- R1-A [must] fixed (`7599737`), verified by the recorded timing, the popup probe and the reviewer's Games recapture.
- R1-B [should] waived by owner (2026-12-17: "wave the other two").
- R1-C [note] waived by owner; the pre-existing `ui.py` import-order warning stays as is.
Findings: none.
