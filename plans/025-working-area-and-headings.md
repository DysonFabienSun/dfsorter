# P25 — Violet working area, frosted glass, game colors and one heading style

Status: review
Base: c7a0a91
Created: 2026-12-16 · Approved: 2026-12-16

> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal
DFSorter reads as one deliberate product with a clear focal point:
- The library side stays neutral slate.
- The right column (the working area) is violet. In Dark it is frosted glass that takes on the colors of the selected clip.
- Every panel uses one quieter heading style with an icon.
- Clip rows and titles show their game's color.
- The near-black ground and the opaque panel outlines are gone.

All of this applies in Full and Lite, Dark and Light.

## Context
Verified at Base `c7a0a91`. Design record: DFDesign `art/app-themes/dfsorter/FEEDBACK.md` D15–D18. Rubric boards (all under `art/app-themes/dfsorter/passes/`):
- `15-ground-lift/board.html` (Q1b, Q2b)
- `17c-glass-working-area/board.html` (Q1b, glow confined)
- `18-light-and-headings/board.html` (Q1c, Q2a, Q3c)

### Code at Base
- **Palette:** `src/dfsorter/theme.py`. `THEMES["dark"]` (shared Slate-on-black from P24) and `THEMES["light"]`. `LITE_SLATE` holds Lite's dark overrides. `stylesheet(colors, lite)` (`:407` onward) starts with `QWidget { background: surface_workspace }`, so every child widget paints an opaque background. `apply_lite_theme()` and `apply_theme()` apply it. F4 measured a theme switch at about 1 s.
- **Panels:** `src/dfsorter/widgets.py`.
  - `PanelFrame.paintEvent` (`:325-343`) paints `surface_panel`, an opaque `border_panel` outline, a 1 px `panel_highlight` line and the focus ticks.
  - `PanelGround.paintEvent` (`:364-383`) paints the ground and an 8 px (`panel_gap`) drop using `panel_drop` / `panel_drop_opacity`.
  - `PanelHeader` (`:251`): with `glyph`, it uses the integrated Lite style (36 px `lite_panel_header`, Geist via `lite_heading_font`, `FONT_SIZES["lite_heading"] = 15`, icon). Without it, Full's 28 px strip uses an 11 px uppercase `panel_heading()` label. The transparent integrated-header rule `QWidget[litePanelHeader="true"]` lives only in the Lite part of `stylesheet()`.
- **Panel layout:** `src/dfsorter/ui.py:431-459`. `library_panel` is on the left. `content_panel` is on the right; it is unframed on Browse, where `browse.preview_panel`, `browse.clip_panel` and, in Lite, `browse.share_panel` (`browse.py:131-145, 281`) are the frames. Page strips (`ui.py:707`) pass a glyph only in Lite. `editing.py:1085` (`session_header`) and `config_editor.py:804` (`sidebar_header`) are further `PanelHeader`s.
- **Game colors:**
  - `theme.game_palette(clips)` (`:314`) ranks games by clip count into `game_palette_1..7`; `game_color()` (`:320`) resolves the color.
  - Callers: `folder_controller.py:576` and `session_page.py:62`.
  - Slot 2 is violet (`#9C82E6` dark, `#6F55C9` light), which clashes with the violet working area.
- **Clip rows:** `ClipDelegate.paint` (`widgets.py:1234`). A selected non-Browse row draws a 2 px accent bar at its left edge (`:1278-1282`); a danger selection draws it in red.
- **Game-code prefix in rich titles:** `theme.title_styles()` (`:898-921`) defines the `"prefix"` style (muted, 400). Callers include `browse.py:553, 612`, `clip_library.py:280`, `config_editor.py:1170` and `editing.py:1595, 1602`.
- **Icons:** loaded through `icon()` from `resources/icons/`. Lucide lives in `node_modules/lucide-static/icons`. Already present: `library`, `folders`, `list-todo`, `pencil`, `gamepad-2`, `id-card`, `monitor-play`, `film`, `share-2`. Missing: `package`.
- **Tests pinning current values:** `tests/test_interface_mode.py::test_dark_ground_shared_by_full_and_lite` (or its pre-P24 name), plus any tests asserting header heights, uppercase labels or `lite_heading` 15. Find them with `rg -n "panel_header|lite_heading|panelHeaderLabel|AllUppercase|litePanelHeader|game_palette" tests`.

## Decisions
- **D15-Q1b ground:** `surface_ground` and `surface_canvas` in `THEMES["dark"]` become `#0E131A` (from `#07080B`). No other dark surface token changes.
- **D15-Q2b panel edge, Dark:**
  - Outline: 1 px white at 6.5% alpha.
  - Top inner highlight: 1 px white at 4.5% alpha.
  - These replace the opaque `border_panel` outline and the `panel_highlight` line in `PanelFrame`. `border_panel` stays in use for QSS rules (header bottom rules, toolbars).
  - Corners (2 px), focus ticks and the dark drop are unchanged.
- **D18-Q2a panel edge, Light:**
  - Outline: 1 px `rgba(16,24,32,0.09)`, with no highlight line.
  - Drop: `PanelGround` uses a 2 px extent at opacity 0.07 in Light (new tokens `panel_drop_extent`, Light 2 / Dark 8, and Light `panel_drop_opacity` 0.07).
- **D17 working area** (owner: D17-Q2a): the right column takes the working-area surface. That means `content_panel` on every page, and on Browse the preview and clip frames plus Lite's share frame. The library panel and everything on the left stay as they are. New tokens:
  - Dark: `work_surface` `#1D1B28`, `work_track` `#161520`, `work_active` `#2E2C3B`.
  - Light: `work_surface` `#F8F6FF`, `work_track` `#EBE9F7`, `work_active` `#DCD8F0`.
- **Working-area styling mechanism** (planner, owner: ok):
  - Each working-area `PanelFrame` gets the dynamic property `workArea="true"` and its own `setStyleSheet(stylesheet(work_colors, lite))`. A widget's own stylesheet wins over the window's in Qt, so all descendants (labels, containers, controls) pick up the working-area colors consistently.
  - `work_colors` is the window palette with these overrides: `surface_workspace`, `surface_panel`, `surface_panel_header` and `bg_library_toolbar` = `work_surface`; `bg_library_search` = `work_track` (the verdict-switch track); `surface_pressed` = `work_active`.
  - Re-apply on theme change, mode change and language change, wherever the window stylesheet is re-applied today.
  - Measure the theme-switch time before and after (`apply_theme` plus `apply_lite_theme`, Full and Lite). Record the numbers. A slowdown above 20% goes to Follow-ups; it does not block.
- **D17c-Q1b frosted glass, Dark only.** Each working-area frame paints, bottom to top:
  1. Ground `#0E131A`.
  2. The glow field at opacity 0.6.
  3. Tint `rgba(29,27,40,0.82)`.
  4. Its edge (D15-Q2b).

  In glass mode, `work_colors` sets `surface_workspace`, `surface_panel`, `surface_panel_header` and `bg_library_toolbar` to `transparent`, so the frame's paint shows through.

  - **Glow field:** one image covering `content_panel`'s rectangle in `panel_ground` coordinates. Each frame paints the part of the field under itself, so the glow is continuous across Preview, Clip and Share and never appears in gutters, navigation or the library side (owner: "brightness doesn't propagate to the non working area").
  - **Source:** the thumbnail `QImage` of the library's current clip, on every page.
  - **Processing:** scale down to 32 px wide (smooth), raise saturation ×1.8 and value ×1.25 (clamped), then scale up to the field size (smooth).
  - **Cache:** keyed by clip id, thumbnail key and field size. Rebuild on current-clip change, thumbnail ready, resize and theme change.
  - **No current clip or thumbnail:** paint opaque `#1D1B28` with no glow.
  - Light never uses glass (D18-Q2a). The mpv video surface and `videoContainer` stay opaque.
- **D18-Q1c headings:** every `PanelHeader`, in Full and Lite and both themes, uses the integrated style: transparent background, no bottom rule, `lite_panel_header` height and inset, Geist semibold, title case, leading icon. `FONT_SIZES["lite_heading"]` becomes 14. Move the transparent `litePanelHeader` rule into the base stylesheet. Glyphs:
  - Library: `library`
  - Home: `folders`
  - Review Queue page and `session_header`: `list-todo`
  - Editing: `pencil`
  - Export: `package` (copy from Lucide into `resources/icons/`)
  - Games (Full page strip and `sidebar_header`): `gamepad-2`
  - Lite Game identity: `id-card` (unchanged)
  - Preview: `monitor-play`
  - Clip: `film`
  - Share: `share-2`

  CJK rules from P20 and D12 continue to apply through `font()`.
- **Q1 Game palette order** (owner: Q1a): move violet to the last slot.
  - Dark: `game_palette_1..7` = `#E37BA8`, `#E2A64E`, `#5E8FE8`, `#A9C35B`, `#D58C5C`, `#C7B08A`, `#9C82E6`.
  - Light: `#C2457F`, `#B87814`, `#3565C4`, `#6E8A1F`, `#B05E2B`, `#8C7650`, `#6F55C9`.
  - The ranking logic is unchanged.
- **D18-Q3c game color on rows and titles:**
  - **Shared palette:** one window-level palette, `window.game_palette = game_palette(window.catalogue.clips())`, refreshed wherever references refresh today. Folder cards, the Review Queue table, clip rows and titles all use it, so colors agree.
  - **Row tag:** `ClipDelegate` paints a 3 px tag in the game's color at the row's left edge (inset 8 px top and bottom, right corners 2 px) on every row whose game is in the top 7, in Browse cards and in compact rows. The tag replaces the 2 px accent selection bar; selection stays visible through the row fill. A danger selection still draws its red bar instead of the tag. Games outside the top 7 and clips without a game get no tag.
  - **Code prefix** (owner: Q2a): wherever a rich title shows the game code, it uses the game's color at weight 600 for top-7 games and stays muted for others. `title_styles()` takes the clip's game color and every caller passes it, so the library rows, Browse Clip title, Editing, Export lists, Review Queue and Games editor preview stay identical (AGENTS.md title consistency). The fullscreen on-video title keeps its player-chrome colors.
- **Lite verdict switch in the working area:** inside the working area, its track uses `work_track`, the checked Unsorted segment uses `work_active`, and Keep and Delete later keep their success and danger soft fills.

## Constraints
- No layout changes. Clip panel title editing, the verdict switch, the Share bar, splitter shares and panel geometry stay as they are, apart from header height becoming `lite_panel_header` in Full.
- Cyan stays on actions, focus, timeline and selection. Text and status colors are unchanged.
- Reuse `widget_colors()`, `stylesheet()` and `icon()`. No hard-coded colors in widgets; new values become theme tokens.
- No new user-visible strings. If any appear, wrap them and leave the zh translations empty.
- Run only the tests named per step, Dark cases, per AGENTS.md.

## Steps
- [x] S1 Tokens and edges. Add the D15, D18 and Q1 values from Decisions to `THEMES` and `LITE_SLATE`: ground, new edge, drop and `work_*` tokens, and the reordered game palette. Paint the new edges in `PanelFrame` and the per-theme drop extent in `PanelGround`. Update ground and palette expectations in tests. — check: `uv run pytest tests/test_interface_mode.py -k "dark_ground or slate"` and `uv run pytest tests/test_ui.py -k "folder_card or game_palette or session_games"` → pass.
- [x] S2 One heading style. `PanelHeader` always takes a glyph and the integrated style, `lite_heading` is 14, the base stylesheet carries the transparent header rule, every header uses the glyph map, and `package.svg` is copied in. Update tests that pin the old Full strip (height 28, uppercase, muted label) to the new style; keep their coverage. — check: the header tests found by `rg -n "panel_header|lite_heading|panelHeaderLabel|AllUppercase|litePanelHeader" tests` pass.
- [x] S3 Working-area surface. Add the `workArea` property, the per-frame `work_colors` stylesheet, re-apply on theme, mode and language change, and the Lite verdict colors. Record theme-switch timings before and after. — check: a focused test asserts that in Dark and Light, Full and Lite, a working-area frame's child `QWidget` paints `work_surface` while the library panel paints `surface_panel`, and that the frame's `QLineEdit` keeps its input colors. Run the existing Lite verdict and Browse clip tests.
- [x] S4 Frosted glass (Dark). Add the glow field, cache and paint order from the D17c decision, and transparent descendants in glass mode. — check: a focused test with a solid-color thumbnail (for example pure blue) asserts that a pixel inside the Clip frame in Dark is bluer than the opaque `#1D1B28`, that a gutter pixel between the library and the Preview equals `#0E131A`, that the Light Clip frame pixel equals `#F8F6FF`, and that with no current clip the Dark Clip frame pixel equals `#1D1B28`.
- [x] S5 Game color. Add the shared `window.game_palette`, row tags in `ClipDelegate`, and the `title_styles` game color passed by every caller listed in Context (find any others with `rg -n "title_styles\(" src`). — check: focused tests assert a top-7 clip row paints its game color in the left 3 px, a no-game row does not, a danger selection paints the red bar, and that the Browse Clip title and the library `rich_title` for the same clip contain the same prefix style. Existing folder-card and Review Queue palette tests pass.
- [x] S6 Specs. Update `specs/ui-layout-guide.md`: token tables (ground, edges, drop, `work_*`, game palette order), panel headings (one style, 14 px, glyph map), working area and glass, game tag and colored code prefix. Update `specs/dfsorter-specs-clean.md` where it describes Lite-only headings or Slate. — check: diff review; `rg -n "#07080B|uppercase" specs --glob "!specs/legacy/**"` returns nothing that describes the old behavior.
- [x] S7 Evidence. Adapt `.scratch/2026-12-16-024-one-dark-palette/capture.py` into `.scratch/2026-12-16-025-working-area/`. Capture at 1400 × 950, English:
  - Dark and Light, Full and Lite: Home, Browse and Export (Export in Full only).
  - Dark Lite Browse twice: once with a colorful fixture thumbnail and once with a muted one.

  Probe pixels for the S4 rules on the real captures. Report with `worker_done`. — check: captures and `probe.log` in that folder.

## Acceptance checks
- [x] S1–S5 test commands pass (Dark).
- [x] Dark captures: gutters, navigation strip and caption are `#0E131A` (probe), and the library panel is `#131A21`. Working-area panels are violet and frosted, tinting with the clip (colorful vs muted), with no glow outside them. Compare with D17c option b, confined.
- [x] Light captures: working-area panels are flat `#F8F6FF`, the library panel is white, edges are faint with a soft shadow, and there is no glass. Compare with D18 in the Light view.
- [x] Every panel heading in Full and Lite is 14 px title case with an icon and no strip background. Compare with D18 Q1c.
- [x] Clip rows show a 3 px game tag; the game code is colored identically in rows, the Browse Clip title and Editing. The rank-2 game is amber, not violet.
- [x] Theme-switch timings recorded before and after, under Execution notes.

## Out of scope
- Home library thumbnails, a Home hero or recent-clips strip, one button system, tabular figures, and Mica in the caption (D16 "noted for later").
- Light glass, and glass outside the working area.
- Changing accent, status or text colors.
- Updating DFDesign `art/app-themes/dfsorter.md` (the coordinator does that after review).

## Execution notes

Baseline: `25d1aed`, 2026-12-16, clean tree. Only P25's plan and index changed after `c7a0a91`. `uv run pytest tests/test_interface_mode.py -k "dark_ground or slate"` → 1 passed, 25 deselected. `uv run pytest tests/test_ui.py -k "folder_card or game_palette or session_games"` → 4 passed, 401 deselected.

- S1: `964b2e2`. Dark ground and Slate → 1 passed, 25 deselected. Folder cards, game palette and session games → 4 passed, 401 deselected.

- S2: `935b069`. Named Dark heading/layout checks → 10 passed, 22 deselected. Games sidebar → 1 passed. Chinese typography → 1 passed. The Games test had pre-existing stale geometry assertions: on an isolated `964b2e2` snapshot the header measured 28 px vs. an expected 26 px, and after correcting the old heading expectations the search inset measured 12 px vs. an expected 8 px. The sidebar test now checks the existing shared 12 px inset, alignment and non-overlap. The corrected spacing assertions also pass against the isolated baseline.

- S3: `1c7be55`. Working-area paint and inputs in both modes and themes, Lite verdicts, and Full Browse clip checks → 6 passed. Mode and language changes reapply styles at restart, through the normal window construction path.
- Theme switching, `uv run python .scratch/2026-12-16-025-working-area/timing.py` with offscreen Qt, median of six alternating switches after two warmups. Base `935b069`, Full 2352.1 ms and Lite 268.5 ms. S3 `1c7be55`, Full 4965.3 ms and Lite 507.4 ms. Timed the appearance function for the running interface plus the new per-frame styling.

- S4: `dc03bfa`. Blue-thumbnail glass, gutter, Light and no-current-clip pixel check → 1 passed. S3 paint/input check after the glass integration → 2 passed.

- S5: `950f509`. Focused row tags, danger selection, Browse and Editing prefix checks, Lite palette checks, and folder/queue checks passed in final acceptance.
- S6: `182865b`. Reviewed both specification diffs. `rg -n "#07080B|uppercase" specs --glob "!specs/legacy/**"` → eight matches for code or filename casing and zero for the superseded ground or headings.
- S7: Native 1400 × 950 English captures and probes passed. Capture review found that Full's heading icons were initially loaded only after a theme switch. Startup initialization fixed in `938b466`; six affected checks passed, and the capture script verifies visible heading pixmaps. The two reference frames come from the D17c board's existing D13 capture assets. Qt captures the live UI; the script composites an extracted fixture frame into the native mpv video rectangle. Windows minimized the last Lite Light Browse window during the first final capture run. The scoped retry restored the window and completed Lite Light.
- Owner-directed change, 2026-12-17: `afd1d97` changes D17c saturation from ×1.8 to ×0.5. Value stays ×1.25, glow opacity 0.6, and violet tint opacity 0.82. The focused test checks a changed Clip pixel, lower saturation than the blue source, and 0.5 field saturation. The UI guide records the revised processing.
- Final acceptance at `afd1d97`: `uv run pytest -q @nodes`, with `$nodes = Get-Content ".scratch/2026-12-16-025-working-area/acceptance-nodes.txt"` → 29 passed in 120.28s (0:02:00). The surface and glow checks include their required Light cases. `git diff --check c7a0a91..afd1d97` passed.
- Capture commands: `uv run python .scratch/2026-12-16-025-working-area/capture.py`, `uv run python .scratch/2026-12-16-025-working-area/capture.py lite light`, and `uv run python .scratch/2026-12-16-025-working-area/verify-captures.py`. Verified 14 captures. Dark caption, navigation and gutter probes were `#0E131A`, and library probes were `#131A21`. A probe one pixel inward from the outer gutter recorded the retained shadow at `#0E1319`. The Dark Lite Clip sample was `#222030` with VALORANT, `#272632` with muted Call of Duty, and `#1D1B28` with no current clip. Light working-area probes were `#F8F6FF` with a white library. Full Dark Browse captured the rank-two amber tag in 54 pixels along its left-edge scan line.

Evidence: `.scratch/2026-12-16-025-working-area/probe.log`, `.scratch/2026-12-16-025-working-area/acceptance-tests.log`, `.scratch/2026-12-16-025-working-area/timing-before.log`, `.scratch/2026-12-16-025-working-area/timing-after-s3.log`, and 14 PNGs in that folder. Compare `lite-dark-browse-colorful.png` and `lite-dark-browse-muted-cod.png` for the confined D17c glow, and `full-light-browse.png` and `lite-light-browse.png` for D18's flat working area and icon headings. `full-dark-editing.png` captures the matching game-code color in Editing.

Follow-ups: R1-A resolves the S3 theme-switch slowdown. The R1-C DFDesign patterns note is with the coordinator.

Blocked: None.

Summary: The library remains neutral, with a violet working area that samples the current thumbnail in Dark and uses flat lavender in Light. Shared docked headings, ranked tags and game-code prefixes apply across both interfaces. Dark glass uses the owner's revised 0.5 saturation multiplier. The measured theme-switch slowdown remains open for profiling.

### Response to R1 — 2026-12-17

- R1-A [should] fixed in `d2f79f9` with owner approval. The shared application or Lite window stylesheet declares only the alternate backgrounds for descendants of `WorkAreaFrame`. It applies the scoped rules in the normal theme pass and keeps the integrated headings transparent. The S3 and S4 checks passed (7 cases), including verdict track and checked fills, working-area paint and input fills in both modes and themes, the thumbnail glow and its confinement, and Browse clip changes. The command is recorded below. Native capture and pixel verification passed for all 14 cases in `.scratch/2026-12-16-025-working-area/r1-captures/probe.log`.
- Timing: `uv run python .scratch/2026-12-16-025-working-area/timing-r1.py` with offscreen Qt and the Windows font directory, six measured alternating switches after two warmups. The script uses the original timing scopes and deletes each temporary window before its catalog is removed. Before (`399a2a7` isolated source) → after (`4b919d1` working source): Full 2047.9 → 974.4 ms, Lite 191.6 → 93.5 ms. Direct frame stylesheet reapplication accounted for 142.0 ms in Full and 93.2 ms in Lite before the change. The fix also removes those copies from Qt's application/window stylesheet cascade, so the normal theme pass no longer recompiles their rules across the working panes. Both modes are below the pre-S3 baseline (2352.1 ms Full and 268.5 ms Lite) and meet the 20% slowdown threshold. Logs: `timing-r1-clean-before.log` and `timing-r1-clean-after.log` in the P25 scratch folder.
- R1-B [note] fixed in `4b919d1` by owner decision. Browse danger selections keep the ranked game tag and use the danger fill. Compact danger selections use the same fill and retain the full-height red bar. `uv run pytest -q tests/test_ui.py::test_clip_game_tag_and_prefix_match_across_panels tests/test_lite_browse.py::test_lite_card_verdict_glyphs` → 2 passed.
- R1-C [note] assigned to the coordinator with no repository change in this response.

R1-A verification: `uv run pytest -q tests/test_interface_mode.py::test_working_area_styles_reapply_to_frames_and_inputs tests/test_lite_browse.py::test_working_area_glow_uses_current_thumbnail_and_stays_inside_frames tests/test_lite_browse.py::test_verdict_keys_and_buttons tests/test_lite_browse.py::test_verdict_history_keeps_selected_clip "tests/test_ui.py::test_browse_panel_headings_and_filtered_library_count[dark]" tests/test_ui.py::test_completed_share_clears_after_browse_clip_change` → 7 passed. `git diff --check 399a2a7..4b919d1` passed.

## Review

### R1 — 2026-12-17
Verdict: pass
Reviewed: c7a0a91..69ebffb
Checks run:
- `git log --oneline c7a0a91..HEAD` → 9 commits, one per step plus the S2 icon fix, the owner-directed S4 change and the evidence record; `69ebffb` touches only the plan and the index (run by the reviewer).
- Search for `#07080B|#0B0E13|#111820` in `src`, `tests`, `specs` (excluding legacy) → no matches (run by the reviewer).
- Removed test assertions reviewed: 23 removed lines, all pinning the superseded strip (28 px, uppercase, 11/15 px, muted VAL prefix, strip fill and border), each replaced by assertions for the new style; the Games sidebar inset change is the pre-existing stale 8 px assertion approved during S2 (run by the reviewer).
- `uv run pytest -q @nodes` (29 acceptance nodes) → 29 passed in 120.28 s, accepted from Execution notes at `afd1d97` (only plan files changed after).
- Native captures and pixel probes (14 PNGs, `probe.log`) → gutter/caption `#0E131A`, library `#131A21`, Lite Clip `#222030` colorful / `#272632` muted / `#1D1B28` no clip, Light working area `#F8F6FF`, accepted from Execution notes at `afd1d97`; reviewer inspected Lite Dark Browse (colorful, muted, empty), Full Dark Browse, Export, Editing, Full Light Home and Lite Light Browse against D17c and D18.
- Theme-switch timing → Full 2352 → 4965 ms, Lite 269 → 507 ms (offscreen median), accepted from Execution notes.
Findings:
- **R1-A** [should] `ui.py` `apply_work_area_theme` gives every working-area frame a full `stylesheet()` copy, which more than doubles the theme switch (Full +111%, Lite +89%). Expected per the plan: record and decide. Option: a small background-only working-area sheet (the overridden surface, track and pressed rules) instead of the full sheet. Owner's call.
- **R1-B** [note] `ClipDelegate` now draws the red danger bar on Browse cards as well (previously non-Browse rows only), consistent with the Decision but a small visible change in Lite Browse delete-later selections.
- **R1-C** [note] Suggest a DFDesign `standards/patterns.md` row: "Frosted glass in Qt widgets without backdrop blur": a downscaled, processed thumbnail field painted per frame under a translucent tint, with descendants made transparent through a frame-level stylesheet (dfsorter `widgets.PanelGround.set_glow_source` / `PanelFrame.paintEvent`, P25).

### R2 — 2026-12-17
Verdict: pass
Reviewed: 399a2a7..8ccf752
Checks run:
- `git log --oneline 399a2a7..HEAD` → `d2f79f9` (R1-A), `4b919d1` (R1-B), `8ccf752` plan and index only (run by the reviewer).
- Diff review of `theme.py`: working-area rules use the `WorkAreaFrame` type selector with `.QWidget` (exact class) and named containers, so inputs and specialized controls keep their own rules; `ui.py` drops `apply_work_area_theme` and per-frame `setStyleSheet` (run by the reviewer).
- Test diff: the S3 test now also asserts no frame-level stylesheet and checks verdict fills; the R1-B test asserts the Browse tag and the compact red bar plus danger fill; nothing removed except the replaced single danger assertion (run by the reviewer).
- R1-A verification, 7 named tests → 7 passed; R1-B, 2 named tests → 2 passed; `git diff --check` passed; 14 native captures and probes passed (`r1-captures/probe.log`); all accepted from Response to R1 at `4b919d1` (only plan files after).
- Timing → Full 2047.9 → 974.4 ms, Lite 191.6 → 93.5 ms, below the pre-S3 baseline, accepted from Response to R1.
Earlier findings:
- R1-A [should] fixed (`d2f79f9`), verified by the recorded timing and the S3/S4 tests.
- R1-B [note] fixed (`4b919d1`) by owner decision, verified by `test_clip_game_tag_and_prefix_match_across_panels`.
- R1-C [note] done by the coordinator: DFDesign `standards/patterns.md` row, v1.24.2 (`db672a0`); the row is updated for the R1-A mechanism in v1.24.3.
Findings:
- **R2-A** [note] Owner, 2026-12-17, with a Full Dark Home capture: items inside the working area (folder cards, and the Games page's built-in items) keep slate raised and control colors, so they look out of place on the violet glass. Goes to a new plan (P26), not a P25 fix.
