# P24 — One dark palette: Slate on black for Full and Lite

Status: done
Base: 8d67a99
Created: 2026-12-16 · Approved: 2026-12-16

> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal
Full and Lite look like one product in Dark. Both modes use the same Slate-on-black palette: a near-black window ground with Slate panels. Cyan stays on actions, position and selection, and comes off two passive elements: the clip-list scrollbar and the NVIDIA marker on Home folder cards. Today Full sits on the bluer "night" palette and Lite on a lighter Slate.

## Context
Verified at Base `8d67a99`.
- `src/dfsorter/theme.py`: `THEMES["dark"]` (`:109-197`) is Full's dark palette (DFS night, ground `#0B0E13`, panel `#11151B`). `apply_theme()` (`:846`) loads it into the app-wide `COLORS`.
- `LITE_SLATE` (`:200-237`) is `{**THEMES["dark"], ...}` with Lite's Slate overrides. `apply_lite_theme()` (`:837-843`) sets it as `window.theme_colors` for a Lite window in Dark, and `stylesheet(..., lite=True)` (`:764-814`) adds Lite's soft controls and primary fill (`lite_commit_*`). Widgets read colors through `widget_colors()` (`:242`).
- Caption: `src/dfsorter/window_chrome.py:31-32` paints the DWM caption with `surface_ground` and `caption_text`, falling back to `text_primary`. Only `LITE_SLATE` defines `caption_text` (`#C5D1DC`).
- Clip-list scrollbar: tokens `component_clip_scrollbar_track/thumb/thumb_hover`, styled at `theme.py:744-747`. They are cyan in Full Dark (`#29434A` / `#3698A3` / `#43B6C3`) and Light (`#D5E7E9` / `#3D929B` / `#087F8C`), and already neutral in `LITE_SLATE`.
- NVIDIA marker: `CaptureFolderDelegate.paint` in `src/dfsorter/widgets.py:1782-1792` paints the radar icon and "NVIDIA" in `accent_default`. It is shared by Full and Lite, Light and Dark.
- Tests that pin current values: `tests/test_interface_mode.py::test_lite_slate_dark_isolates_windows` (`:468-476`, `#111820` / `#0B0E13`) and `tests/test_ui.py::test_nvidia_marker_dark` (`:247`, icon color `COLORS["accent_default"]`). `tests/test_lite_browse.py:56-73` pins Lite text `#DCE5ED` / `#A1B1C0`, which this plan keeps. `tests/test_ui.py::test_player_volume_geometry_and_media_colors` (`:2010-2015`) only requires the clip track to differ from the timeline track and the thumb from the track.
- Specs: `specs/ui-layout-guide.md` dark token table (`:98-151`), Lite Slate paragraph (`:169`), Lite caption (`:393`); `specs/dfsorter-specs-clean.md:480` ("Slate colors only in Dark…").
- Design record: DFDesign `art/app-themes/dfsorter/FEEDBACK.md` D13 and D14; rubric board `passes/14-slate-depth/board.html`, option c.

## Decisions
- D13-Q1b / D14-Q1c palette: one dark palette for both modes, Slate on black (owner picks, 2026-12-16). Exact values in the table under S1.
- D13-Q2b passive cyan: clip-list scrollbar neutral; NVIDIA marker icon and text in `text_secondary`. Selected-row wash, links ("+N more games"), timeline, primary buttons, focus and corner ticks keep the accent.
- Q1 Text: both modes use Lite's text colors: primary `#DCE5ED`, secondary and muted `#A1B1C0`. Disabled `#626C76` is unchanged (owner: Q1a). This matches the D14 board.
- Q2 Full inputs stay sunken, darker than the panel (D1-Q1d), at `#0E1318`. Lite keeps its filled controls at `#1E2832` (D5-Q1b) (owner: Q2a).
- Q3 D13-Q2b also applies to Light: neutral clip scrollbar and the `text_secondary` NVIDIA marker in both themes (owner: Q3a).
- Q4 Naming: keep the name `LITE_SLATE` for the Lite override dict, to limit churn. It now holds only Lite's structural differences. Add a one-line comment saying so.
- Q5 Light: apart from Q3, no Light token changes.
- Q6 Tokens not listed in S1 keep their current values in both dicts: status, rating, game palette, tags, command bar, timeline, volume, player chrome and accents other than `accent_soft` / `accent_selection`.

## Constraints
- Theme structure (docked panels, header strips, ticks, soft drop, Lite soft controls, Geist headings) is unchanged. This is a color change only.
- No new tokens except `caption_text` moving into `THEMES["dark"]`.
- Reuse `widget_colors()`. No local stylesheets or hard-coded colors in widgets.
- Run only the tests named in each step (Dark cases), per AGENTS.md.

## Steps
- [x] S1 Palette tokens in `theme.py`. Set `THEMES["dark"]` and `LITE_SLATE` to the values below, and set the Light clip scrollbar per Q3. Update `test_lite_slate_dark_isolates_windows` so that it asserts Full and Lite both paint the ground `#07080B` (`panel_ground` pixel and application `Window` palette role), while Lite keeps `surface_control` `#1E2832` and Full `#0E1318`. Keep the test name or rename it to `test_dark_ground_shared_by_full_and_lite`. — check: `uv run pytest tests/test_interface_mode.py -k "slate or dark_ground"`, `uv run pytest tests/test_lite_browse.py -k slate` and `uv run pytest "tests/test_ui.py::test_player_volume_geometry_and_media_colors"` → pass.

  `THEMES["dark"]` (Full and the base for Lite):

  | Token(s) | New value |
  |---|---|
  | `surface_ground`, `surface_canvas` | `#07080B` |
  | `surface_workspace`, `surface_sidebar`, `surface_panel`, `bg_library_toolbar` | `#131A21` |
  | `surface_panel_header` | `#172029` |
  | `surface_raised`, `surface_subtle` | `#1A232D` |
  | `surface_prominent_neutral` | `#2A3744` |
  | `surface_control`, `bg_library_search` (sunken, Q2) | `#0E1318` |
  | `surface_hover` | `#222D39` |
  | `surface_pressed` | `#283542` |
  | `panel_highlight` | `#1B232C` |
  | `button_edge_light` / `button_edge_dark` | `#43525F` / `#27323D` |
  | `border_panel` | `#27323D` |
  | `border_subtle` | `#1C252E` |
  | `border_default` | `#33414E` |
  | `border_strong` | `#43525F` |
  | `text_primary` | `#DCE5ED` |
  | `text_secondary`, `text_muted` | `#A1B1C0` |
  | `caption_text` (new in base) | `#C5D1DC` |
  | `accent_selection` | `#1C343E` |
  | `component_scrollbar` / `component_scrollbar_hover` | `#43525F` / `#5A6B7B` |
  | `component_clip_scrollbar_track` | `#131A21` |
  | `component_clip_scrollbar_thumb` / `_thumb_hover` | `#43525F` / `#5A6B7B` |
  | `component_tooltip` | `#0E1318` |

  `LITE_SLATE` = `{**THEMES["dark"], ...}` with only:

  | Token(s) | Value |
  |---|---|
  | `surface_control` | `#1E2832` |
  | `bg_library_search` | `#10161C` |
  | `surface_hover` / `surface_pressed` | `#283542` / `#2C3A48` |
  | `border_default` | `#27323D` |
  | `panel_highlight` | `#131A21` |
  | `accent_soft` | `#1C343E` |
  | `focus` | `#43B6C3` |
  | `lite_commit_fill` / `_hover` / `_pressed` / `_text` | unchanged (`#32747B` / `#3D8189` / `#2B656D` / `#F1FBFB`) |

  `THEMES["light"]` clip scrollbar (Q3): `component_clip_scrollbar_track` `#FFFFFF`, `component_clip_scrollbar_thumb` `#CDD5DC`, `component_clip_scrollbar_thumb_hover` `#AEB8C1`.

- [x] S2 NVIDIA marker in `widgets.py:1784` and `:1788`: draw the radar icon and the "NVIDIA" text in `text_secondary` instead of `accent_default`. The adjacent `summary_new` text (`:1808`) keeps the accent. Update `test_nvidia_marker_dark`'s icon expectation to `COLORS["text_secondary"]`. — check: `uv run pytest "tests/test_ui.py::test_nvidia_marker_dark"` → pass.
- [x] S3 Specs. In `specs/ui-layout-guide.md`, update the dark token table (`:98-151`) to the S1 base values. Replace the Lite Slate paragraph (`:169`) with: one dark palette for both modes (Slate on black). Lite differs only in filled controls (`#1E2832`), search `#10161C`, hover and pressed values, borders and the primary fill. Scrollbars and the NVIDIA marker are neutral in both themes. Change `:393` so the muted caption text `#C5D1DC` applies to Full and Lite in Dark. In `specs/dfsorter-specs-clean.md:480`, replace "with Slate colors only in Dark and System resolved dark" with wording saying Lite shares the app's dark palette. — check: diff review; no stale `#0B0E13` / `#111820` / "night" references remain outside `specs/legacy/` (`rg -n "#0B0E13|#111820|#19222C" specs src tests` returns nothing outside legacy).
- [x] S4 Evidence captures. Adapt `.scratch/2026-12-16-theme-screens/capture.py` (fixture library, `widget.grab`, painted video frame) into `.scratch/2026-12-16-024-one-dark-palette/`. Capture Dark Full Home, Browse and Export, Dark Lite Home and Browse, and Light Full Home and Browse (clip scrollbar and NVIDIA marker), all at 1400 × 950 in English. Report with `worker_done`. — check: 7 PNGs in that folder.

## Acceptance checks
- [x] S1 and S2 test commands pass (Dark).
- [x] `rg -n "#0B0E13|#111820|#19222C" src tests specs --glob "!specs/legacy/**"` → no matches.
- [x] Dark Full and Dark Lite captures show the same near-black ground (`#07080B`) in gutters, navigation strip and caption, and the same panel color (`#131A21`). Sample with a pixel probe and note the values under Execution notes.
- [x] Dark Full: inputs sunken (`#0E1318`, darker than panel). Dark Lite: filled controls (`#1E2832`). Same text colors (`#DCE5ED` / `#A1B1C0`) in both.
- [x] Clip-list scrollbar neutral in Dark Full, Dark Lite and Light Full. NVIDIA marker in secondary text on Home folder cards in Dark and Light. The selected library row, timeline, Export / Share primary button and "+N more games" link still use cyan.
- [x] Visual rubric: DFDesign `art/app-themes/dfsorter/passes/14-slate-depth/board.html`, option c, compared against the Dark Lite Browse capture.

## Out of scope
- Light palette changes beyond Q3. Accent, status, rating and game colors (the game 7 chroma note from D13 is a separate idea).
- Full pages' internal sectoring (F24), control styling changes in Full beyond color, Chinese typography.
- Updating DFDesign `art/app-themes/dfsorter.md` (the coordinator does that after review).

## Execution notes

Baseline: `d3418cd`, 2026-12-16. Clean worktree. The only change since Base was adding this plan and its index row. Interface mode Slate selection: 1 passed. Lite Browse Slate selection: 2 passed. Player volume/media colors and NVIDIA marker: 2 passed against the previous palette. The stale-color scan found 15 lines across the theme, interface mode test and UI layout guide.

- S1 (`3e3b435`, `250fc76`): shared the dark palette, set the Light scrollbar colors and updated the palette assertions. During evidence review, found the existing DWM packing test also pinned the old values in Windows COLORREF byte order. Updated that Dark expectation and checked it directly.
- S2 (`9a905da`): used the secondary text color for the radar icon and NVIDIA label. The NVIDIA marker test passed.
- S3 (`53685b9`): reviewed the specification diff and confirmed zero stale color references outside legacy.
- S4 (application at `53685b9` and unchanged at `250fc76`): adapted the fixture script and ran `uv run python .scratch/2026-12-16-024-one-dark-palette/capture.py`. It produced seven 1400 × 950 English PNGs with a native Windows caption crop above the Qt client grab and a representative decoded frame in the preview.

Acceptance at `250fc76`:

- `uv run pytest tests/test_interface_mode.py -k "slate or dark_ground"` → 1 passed, 25 deselected.
- `uv run pytest tests/test_lite_browse.py -k slate` → 2 passed, 35 deselected.
- `uv run pytest "tests/test_ui.py::test_player_volume_geometry_and_media_colors"` → 1 passed.
- `uv run pytest "tests/test_ui.py::test_nvidia_marker_dark"` → 1 passed.
- `uv run pytest tests/test_window_chrome.py -k dark` → 1 passed, 1 deselected.
- `rg -n "#0B0E13|#111820|#19222C" src tests specs --glob "!specs/legacy/**"` → no matches (exit 1).
- `uv run python .scratch/2026-12-16-024-one-dark-palette/probe.py` confirmed `#07080B` at caption (700, 15), navigation (700, 39) and bottom gutter (700, 948), and `#131A21` at panel (1350, 865) on all five Dark captures. Browse samples confirmed `#0E1318` in Full search, `#1E2832` on Lite filter controls and `#10161C` in Lite search. The rendered Browse titles and metadata contain exact `#DCE5ED` and `#A1B1C0` pixels in both modes.
- Dark Full and Lite clip scrollbar thumb/track sampled `#43525F` / `#131A21`. Light Full sampled `#CDD5DC` / `#FFFFFF`. The NVIDIA label sampled `#A1B1C0` on both Dark Home captures and `#4F5B66` on Light Home. The Dark selection sampled `#1C343E`, and Dark timeline progress, Export, Full Share and the “+2 more games” link showed `#43B6C3`. Lite Share showed its approved `#32747B` fill.
- Compared the Dark Lite Browse capture with the rendered D14 option c. Its near-black gutters, Slate panels, filled controls, selection wash, neutral scrollbar and cyan timeline match the palette treatment. The option c mockup uses a filled search swatch, while the running app uses the separately approved inset search value from Q2/S1.

Evidence: `.scratch/2026-12-16-024-one-dark-palette/` contains `full-dark-home.png`, `full-dark-browse.png`, `full-dark-export.png`, `lite-dark-home.png`, `lite-dark-browse.png`, `full-light-home.png` and `full-light-browse.png`, plus `probe.log` and `board-option-c.jpg`.

Follow-ups: DFDesign theme record update stays with the coordinator after review, per the plan.

Blocked: None.

Summary: Full and Lite now share Slate on black in Dark, including the Windows caption. The clip scrollbar and NVIDIA marker use neutral colors in both themes. All acceptance checks passed, including seven native-window captures.

## Review

### R1 — 2026-12-16
Owner accepted P24 as complete without a formal review pass (the worker was paused after reporting all steps done). Follow-up: the near-black ground (#07080B) reads as a void around the Slate panels; revisited as D15.
