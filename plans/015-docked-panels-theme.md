# P15 — Docked panels on the night ground, with a matching light palette

Status: done
Base: f1025e6
Created: 2026-12-12 · Approved: 2026-12-12

> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal
DFSorter stops looking flat and blended. The window sits on a much darker ground, and every working area (library, page, player, details) is a distinct docked panel with its own edge and a small header naming it, like Photoshop's panels. The panel being worked in is marked with the DFS corner ticks. The Windows title bar matches the ground, so caption and tabs read as one bar. Light mode gets the same structure. Layout, clip cards and the player stay as they are.

## Context
Verified at f1025e6.
- Design source: DFS art library `D:/1. Workflow/2. Resources (for Projects)/DFS/DFDesign/art/app-themes/dfsorter/`. Board `passes/01-surfaces-browse/board.html` (open in DFDesigner, or `board.html#Q1d` / `#Q1d-home` in a browser) is the visual reference. `FEEDBACK.md` → D1 holds the owner's decisions (D1-Q1d, D1-Q5b). Family tokens: `DFDesign/design/tokens.json` → `color.night`; identity rules (corner ticks, 2 px corners): `DFDesign/design/identity.md`.
- Theme: `src/dfsorter/theme.py` (615 lines). `THEMES["light"|"dark"]` hold the colour tokens; `stylesheet()` builds one global QSS from them (`QWidget { background: surface_workspace }` is the default surface); `apply_theme()` swaps `COLORS` in place and calls `application.setStyleSheet`. Custom painters read `COLORS` directly (`widgets.py:1057`, `widgets.py:1425`, `ui_menus.py:37`, `ghost_input.py:130` use `accent_selection`).
- Shell: `Window.__init__` in `src/dfsorter/ui.py:309–400`. `navigationStrip` (QSS `theme.py:398`) above a `workspace` page whose layout has margins `13, 12, 12, 12` and holds `self.splitter` (`workspaceSplitter`, handle width 5). Splitter children: the library pane `window.left` (`clipLibraryPane`, role `sidebar`, built in `clip_library.py:747`) and `self.center_column` (page stack `CurrentPageStack` plus Editing's command area). `navigate_panel` (`ui.py` around 1005–1040) toggles library toolbar, filters and margins per page.
- Library pane: `libraryToolbar` (background `bg_library_toolbar`) with search and filter row, then `library_body`.
- Section headings: `widgets.heading()` (`widgets.py:189`) used by Home `folder_controller.py:623` ("Capture folders"), Session `session_page.py:292` (dynamic text), Games `config_editor.py:792`. The Games sidebar header is `config_editor.sidebar_header` (`configSidebarHeader`), inserted into the library pane.
- Browse: `BrowsePage` (`browse.py:30`) is one `QVBoxLayout`: `Player` (stretch 1) then `self.details` (title, filename, Share form). Fullscreen (`BrowsePage._set_fullscreen`) hides navigation, library, status bar and details.
- Home folder list: `window.folders` (`QListWidget`) painted by `CaptureFolderDelegate` (`widgets.py:1370`); game counts are one run of text.
- Status: scan result string at `folder_controller.py:479–480` (`"… {warnings} warnings. "`, shown via `statusBar().showMessage(…, 12000)`).
- No DWM calls exist (`grep -r Dwm src` → none).
- Spec: `specs/ui-layout-guide.md` → "Surface and border hierarchy" ("Persistent panels and cards remain flat", no bordered section cards), "Controls and visual states" (navigation strip), "Left pane", "Clip cards" (selection), "Typography, spacing and dimensions" (22 px section headings), "Home / Capture folders". These rules are what made the app flat and are rewritten here.
- Test coupling: `tests/test_ui.py` samples surface pixels and token equality (14 references to `surface_canvas`, `surface_sidebar`, `bg_library_toolbar`, `surface_workspace`, e.g. lines 1564, 1648–1672, 3729–3769, 4066). These expectations move with the tokens; they are updated, not deleted.

## Decisions
From design pass D1 (owner, 2026-12-12, `picks` → Q1d, Q5b) and planning questions (owner: `ok` to all recommendations).
- D1-Q1d Surfaces: docked panels on the night ground for the whole app, with corner ticks on the panel holding keyboard focus.
- D1-Q5b Title bar: native Windows caption painted in the ground colour. No frameless window.
- Q1 Scope in Full: shell level (owner: Q1a). The library is one panel; each page's centre content is one panel, except Browse (both modes), which is a Preview panel plus a separate panel for the content below the player. Inner layouts of Editing, Export, Session and Games are unchanged. Finer sectoring of Full pages is follow-up F24.
- Q2 Header strips (owner: Q2a): every panel has one. Labels: Library (`Library`, right side `N clips` = visible list count), Home (`Capture folders`, right side the existing folder summary text, e.g. `3 folders · 331 clips`), Session (the current session heading text), Editing (`Editing`), Export (`Export`), Games page (`Games`), Browse Preview (`Preview`), Browse details (`Clip`). The 22 px section headings with icons on Home, Session and Games are removed from the page bodies; their text lives in the strip. On the Games page the library pane's existing `configSidebarHeader` (title and New game / Reload actions) is restyled as that panel's strip instead of adding a second one.
- Q3 Extras from the D1 mock (owner: Q3a): (1) softer selection: dark `accent_selection` becomes `#192F36` (16 % `#43B6C3` over the panel), light stays `#C9E9ED`; the Browse thumbnail keeps its cyan outline. (2) scan status as chips: the scan summary shows as small status chips in the status bar (green dot `Scan: N cached, M inspected`; amber dot `N warning(s)` only when N > 0, with correct singular/plural), cleared after the same 12 s; other status messages are unchanged text. (3) Home capture folders as cards: each folder row painted as a raised card (panel-raised fill, 1 px `border_panel`, 2 px corners, 6 px gap between cards, selected card `accent_default` border plus 7 % accent tint) and each `Game: count` as a small chip (`surface_raised` fill, 1 px border, 2 px corners, 6 px horizontal padding, `text_secondary`), eliding at the right with the full list in the tooltip.
- Q4 Light palette: specified in this plan (owner: Q4a), reviewed through the acceptance captures.
- Panel drop: painted by the ground widget behind each panel (a soft 6 px dark gradient around the panel rectangle), never with `QGraphicsEffect`, so the native mpv surface is unaffected. If S2's frame-time check shows a regression it is removed and the ticks stay (planner decision, follows D1-Q1d's "dropped if it costs too much").
- Ticks: 12 px long, 2 px thick, `accent_default`, at the top-left and bottom-right outer corners of the panel that contains `QApplication.focusWidget()`. No panel has ticks when focus is outside every panel (e.g. on the navigation strip). Ticks are painted by the panel itself and never cover the video surface (planner decision from the identity rule).
- Fullscreen Browse is unchanged: gutters, strips, borders and drop are hidden along with the rest of the chrome, and the existing fullscreen layout and overlays are pixel-for-pixel the same.

### Amendment after R2 (owner, 2026-12-12: "claustrophobic … lacking padding … things feel a bit big"; `ok` to Q10a, Q11a, Q13a, R1-B option 2)
These supersede the gutter, strip and inset values above where they differ.
- R1-B Editing library strip: on Editing the library panel's strip shows the Session header's content instead of `Library · N clips`: label = `window.session_heading` text (`Session clips`, or `Single clip` in atomic edit, `editing.py:1338`), right-side text = `window.session_position` text (`1 / 11`), action = `next_undefined_button` (22 px strip action, keeps its pulsing). The body `sessionHeader` row (`editing.py:1074–1098`) no longer shows on Editing, so the panel has one heading. Built like Games' `configSidebarHeader`: a dedicated `PanelHeader` swapped in by `navigate_panel`. Other pages keep `Library · N clips`.
- Q10a Spacing: gutters around and between panels 6 → 8 px (`SIZES["panel_gap"]`, body margins, splitter handle 8 px with the 1 px hover line centred). Header strips 26 → 28 px, 10 px side insets. Every panel body has a uniform 12 px inner padding on all sides below its strip: Browse Clip panel 6 → 12; Home, Session, Games and Export page tops 4 → 12; the library toolbar's search/filter block 8 → 12 at the sides and top, with list rows keeping their own card geometry. Rows of controls inside panels sit 8 px apart vertically (Home actions, Session setup, Games form rows, Browse details rows until P16 replaces them). Panel drop extent follows the gutter (8 px).
- Q11a Control size: neutral buttons, tool buttons and single-line inputs/combos/spin boxes become 2 px shorter app-wide through `theme.py` only — buttons `padding: 5px 9px` → `4px 8px`, inputs `4px 8px` → `3px 8px`, `role="primary"/"prominentNeutral"/"completed"` min-height 24 → 22 — target about 26 px for a standard button or input at 100 % scaling. Text sizes are unchanged. Clip cards, the player (timeline, transport, overlays), navigation-strip utility buttons, `playbackOffset` spin boxes and the Editing command line keep their current sizes.
- Q13a Verification: no new board; the full capture set is retaken and the owner judges it at review.
- Q12a (the Lite title box and Clip panel interior) belongs to P16, which replaces that area.

### Tokens
New tokens are added to both schemes in `THEMES`; existing names keep their meaning. Values (dark / light):

| Token | Dark | Light | Use |
|---|---|---|---|
| `surface_ground` (new) | `#0B0E13` | `#DCE1E6` | window ground, gutters, splitter handle, navigation strip, status bar, caption |
| `surface_canvas` | `#0B0E13` | `#DCE1E6` | QMainWindow, video letterbox (follows ground) |
| `surface_panel` | `#11151B` | `#FFFFFF` | panel body |
| `surface_workspace` | `#11151B` | `#FFFFFF` | default `QWidget` background (now the panel colour) |
| `surface_sidebar` | `#11151B` | `#FFFFFF` | library panel (same as panels) |
| `bg_library_toolbar` | `#11151B` | `#FFFFFF` | library toolbar sits on the panel, separated by a bottom `border_panel` line |
| `surface_panel_header` (new) | `#141920` | `#F3F5F7` | 26 px header strip |
| `border_panel` (new) | `#2A323D` | `#C3CCD5` | panel outline and strip bottom line |
| `panel_highlight` (new) | `#1C222B` | `#FFFFFF` | 1 px line just inside a panel's top edge |
| `panel_drop` (new) | `#000000` at 35 % | `#101820` at 12 % | drop gradient colour (alpha applied by the painter) |
| `surface_control` | `#0E1217` | `#F6F8FA` | inputs: sunken below the panel |
| `bg_library_search` | `#0E1217` | `#F6F8FA` | search input |
| `surface_subtle` | `#1E242D` | `#FFFFFF` | neutral buttons: raised |
| `button_edge_light` (new) | `#46515F` | `#C8D1D9` | top border of raised buttons (highlight) |
| `button_edge_dark` (new) | `#2A323D` | `#AEB8C1` | bottom border of raised buttons |
| `surface_raised` (new) | `#171C23` | `#F8F9FA` | Home folder cards, chips, header-strip hover |
| `surface_hover` | `#1A2029` | `#EDF1F3` | |
| `surface_pressed` | `#222933` | `#E4E9ED` | |
| `surface_prominent_neutral` | `#232A34` | `#FFFFFF` | |
| `border_default` | `#3A4552` | `#C8D1D9` | |
| `border_subtle` | `#2A323D` | `#DEE5EA` | |
| `text_primary` / `text_secondary` / `text_muted` | `#EEF2F6` / `#C4CDD6` / `#8A96A3` | unchanged | dark values from DFS night |
| `accent_selection` | `#192F36` | `#C9E9ED` | Q3 (1) |

All other tokens keep their values. Header strip type: 11 px, weight 600, uppercase, letter-spacing 0.09 em (`QFont.setLetterSpacing(PercentageSpacing, 109)` or absolute 1 px), `text_muted`; right-side text 12 px regular `text_muted`, no uppercase; strip actions are 22 px ghost tool buttons. Panels: 1 px `border_panel`, 2 px corner radius (`RADII["structural"]`). Gutters: 6 px on all sides of the body and between panels; splitter handle width 6 px painted `surface_ground` with the existing hover colour on its 1 px centre line.

## Constraints
- Keep the two-column pane system, splitter behaviour and persisted pane sizes, clip card geometry (Browse 64 px rows, 84 × 48 thumbnails; others 53 px), and the player (timeline, transport, icons, overlays).
- No change to catalogue, settings files, game configs or output behaviour. Do not touch `configs/games/` or `configs/shipped/`.
- Theme switching stays one `apply_theme` call; do not add per-widget stylesheets for colours that tokens cover (AGENTS.md style rules).
- No `QGraphicsEffect` on any ancestor of the video surface.
- Text contrast stays at least 4.5:1 for primary/secondary text on `surface_panel` and `surface_control` in both schemes.

## Steps
- [x] S1 Tokens and QSS. Add and change the tokens in the table; switch the shell surfaces to `surface_ground` (QMainWindow, `navigationStrip` without its bottom border, status bar, splitter handle 6 px); inputs use `surface_control` with `border_default`; neutral buttons use `surface_subtle` with `border-top-color: button_edge_light` and `border-bottom-color: button_edge_dark`; library toolbar gets a bottom `border_panel` line. Update the `tests/test_ui.py` surface expectations to the new tokens. — check: `uv run pytest tests/test_ui.py -k "(theme or toolbar or sidebar or surface) and not light"` passes; app starts in Dark and Light.
- [x] S2 Panels and ground. Add a shared `PanelFrame` widget in `src/dfsorter/widgets.py`: optional header strip (label, right-side text slot, action slot), body layout, 1 px `border_panel` outline with 2 px corners and the `panel_highlight` top line, and a `active` property that paints the corner ticks. Add a ground widget for the body that paints the panel drop behind its child panels. Wrap `window.left` and `center_column` in panels with 6 px gutters; Browse's centre column becomes transparent and `BrowsePage` uses two panels (Preview around `Player`, Clip around `details`). Track `QApplication.focusChanged` to set exactly one active panel (or none). Hide all panel chrome in Browse fullscreen. Measure a 30 s Browse playback before and after (frame drops reported by mpv stats or `Player` timing log) and record both; remove the drop painting if it regresses. — check: `uv run pytest tests/test_ui.py -k "fullscreen and not light"` and `uv run pytest tests/test_lite_browse.py` pass; manual: ticks follow Tab/clicks between library, Preview and Clip.
- [x] S3 Header strips. Strip labels and right-side text per Q2; remove the 22 px headings from Home, Session and Games bodies and move their text into the strips (Session strip text follows `session_setup_heading` updates); Library strip count updates with list refreshes; the Games library pane uses the restyled `configSidebarHeader` as its strip. — check: `uv run pytest tests/test_ui.py -k "heading and not light"` and `uv run pytest tests/test_config_editor.py -k "sidebar or header"` pass, with heading tests updated to read the strip.
- [x] S4 Caption colour. New module `src/dfsorter/window_chrome.py`: on Windows, call `DwmSetWindowAttribute` with `DWMWA_CAPTION_COLOR` (35) = `surface_ground`, `DWMWA_TEXT_COLOR` (36) = `text_primary`, `DWMWA_BORDER_COLOR` (34) = `surface_ground`, as COLORREF (0x00BBGGRR). Apply after the window is first shown and after every `apply_theme`. Any failure (non-Windows, Windows 10 without support, non-zero HRESULT) is logged at debug level and ignored. — check: `uv run pytest tests -k window_chrome` (new unit test with a stubbed `dwmapi` asserting attribute IDs and COLORREF packing for both schemes) passes; manual on Windows 11: caption and tabs show no seam in Dark and Light.
- [x] S5 Extras (Q3). Selection token change; scan status chips with singular/plural in `folder_controller.py`; Home folder cards and game chips in `CaptureFolderDelegate`. — check: `uv run pytest tests/test_ui.py -k "capture_folder and not light"` and a new `test_scan_status_plural` (0, 1, 2 warnings) pass.
- [x] S6 Specs. Rewrite `specs/ui-layout-guide.md` "Surface and border hierarchy" (docked panels on the ground, header strips, ticks, drop, sunken inputs, raised buttons, no flat-panel rule), the Dark and Light palette tables, navigation strip, Left pane (library panel and strip), Typography (section headings replaced by strips on Home/Session/Games), Clip cards selection value, Home / Capture folders (cards and chips), and add the caption rule. Keep every unrelated rule. — check: diff review only.
- [x] S7 Captures. Write a scratch capture script under `.scratch/2026-12-12-015-panels/` (model it on `tests/visual_design.py`) and capture the screens listed in Acceptance. — check: images present and reviewed against the board.
- [x] S8 Editing library strip (R1-B). Per the amendment. Update the Editing header tests that read `session_heading`, `session_position` or `next_undefined_button` geometry to read the strip. — check: `uv run pytest tests/test_ui.py -k "(session_header or next_undefined or atomic or heading) and not light"` passes; the Editing capture shows one heading on the library panel.
- [x] S9 Breathing room (Q10a, Q11a). Spacing and control-size values per the amendment, in `theme.py` `SIZES`/QSS and the listed layouts only; update the tests that pin the old 6 px gutter, 26 px strip, 4 px page insets or control heights to the new values (update, never delete). — check: the full Acceptance pytest selection below passes.
- [x] S10 Recapture. Retake every Acceptance capture plus Session Dark with the existing script (update its 6 px / 26 px geometry checks to 8 px / 28 px), and add a 1100 × 720 Lite Browse Dark capture to show nothing important clips at the small size. — check: images present; record measured gutter, strip height, panel padding and a standard button/input height in Execution notes.

## Acceptance checks
- [x] `uv run pytest tests/test_ui.py -k "(theme or toolbar or sidebar or surface or heading or fullscreen or capture_folder) and not light"` → all pass.
- [x] `uv run pytest tests/test_lite_browse.py` and `uv run pytest tests/test_config_editor.py -k "sidebar or header"` → all pass.
- [x] `uv run pytest tests -k "window_chrome or scan_status_plural"` → pass.
- [x] Captures at 1400 × 918 under `.scratch/2026-12-12-015-panels/`: Lite Browse Dark, Lite Browse Light, Lite Home Dark, Full Editing Dark, Full Export Dark, Games Dark, Browse fullscreen Dark. Each non-fullscreen capture shows the ground in 6 px gutters, outlined panels with header strips, and ticks on exactly one panel; Browse Dark matches board `#Q1d` apart from the below-player content (P16); Home Dark matches board `#Q1d-home`; fullscreen matches the pre-change fullscreen capture.
- [x] Theme toggle Dark ↔ Light with the window open: panels, caption and status bar all follow, with no leftover colours (manual, Windows 11).
- [x] Execution notes record the S2 playback measurement before/after and whether the drop was kept.
- [x] After S8–S10: the first pytest selection above with `or session_header or next_undefined or atomic` added passes; captures show 8 px gutters, 28 px strips, 12 px panel padding, ~26 px standard controls, and a single heading on Editing's library panel.

## Out of scope
- Lite Browse below-player changes (Clip panel content, folded Share bar, one title, verdict switch): P16.
- Sectoring inside Full pages (Editing, Export, Session, Games): F24.
- Frameless or custom title bar (D1-Q5c was not chosen).
- Moving Home's action buttons into the header strip.
- Updating the art-library palette entry `art/app-themes/dfsorter.md` (the planner does this after review).

## Execution notes

Baseline: `3765cb3`, 2026-12-12, clean `main`. Only plan documents changed since `f1025e6`. `uv run pytest tests/test_ui.py -k "(theme or toolbar or sidebar or surface or heading or fullscreen or capture_folder) and not light"` → 16 passed, 6 desktop skips, 371 deselected.

Coordinator clarification: Fullscreen uses the new shared letterbox and button colors. Compare the capture against the baseline for overlay and player geometry and controls, and verify that no gutters, strips, borders, ticks or drop appear.

- S1 (`ab6e202`): `uv run pytest tests/test_ui.py -k "(theme or toolbar or sidebar or surface) and not light"` → 9 passed, 2 desktop skips, 382 deselected. Native startup at 1400 × 918 verified in both schemes. The selection color is applied in S5, where the plan also lists it.
- S2 (`e529b1d`): `uv run pytest tests/test_ui.py -k "fullscreen and not light"` → 1 passed, 4 desktop skips, 388 deselected. `uv run pytest tests/test_lite_browse.py` → 21 passed. A native-window mouse and Tab probe reached Library, Preview and Clip in turn and verified the accent pixel of each active frame. Focusing the navigation strip cleared all ticks.
- S2 playback: The same 1920 × 1080, 60 fps H.264 fixture played in native Browse for 30 seconds of wall time in each run. `3765cb3` reported 0 render drops and 0 decoder drops (positions 1050–29167 ms). S2 reported 0 render drops and 0 decoder drops (positions 1033–30000 ms). The drop stays. `playback-before.json`, `playback-after.json`, `fullscreen-before.png` and `fullscreen-after.png` are under `.scratch/2026-12-12-015-panels/`. The recorded player, video, timeline and control-bar geometry matched on the 2560 × 1440 display.

Coordinator clarification (Q2): Session's strip shows `Active session` or `No active session`. `Library overview` stays above the verdict breakdown as an icon-free label in the shared `formHeading` role. Its description stays in place. Include Session Dark in the review captures.

- S3 (`985482d`): `uv run pytest tests/test_ui.py -k "(heading or session_overview_scrolls or config_sidebar) and not light"` → 6 passed, 387 deselected. The single Config heading check also passed after tightening its assertion. `uv run pytest tests/test_config_editor.py -k "sidebar or header"` → 1 passed, 83 deselected.
- S4 (`2f536e3`): `uv run pytest tests -k window_chrome` → 2 passed, 1126 deselected. Windows 11 build 26100, native window open: Dark → Light → Dark verified by matching pixel samples across the caption/navigation boundary and on the status bar. Inspected `caption-dark.png` and `caption-light.png` under the scratch directory.
- S5 (`ef2181b`): `uv run pytest tests/test_ui.py -k "(capture_folder or scan_status_plural or nvidia_marker_dark) and not light"` → 8 passed, 388 deselected. The scan cases cover 0/1/2 warnings, the 12-second timer and replacement by ordinary status text. Folder coverage samples card borders and the 6 px gap and checks the full game-count tooltip. Scan errors retain their text alongside the chips, with a tooltip for long details.
- S6 (`91f36b7`): Reviewed the resumed edits in both specifications against the plan, implementation, and coordinator clarifications. `git diff --check` passed. Documentation only.
- S7: `uv run python .scratch/2026-12-12-015-panels/capture_panels.py` produced all eight 1400 × 918 captures at `8f996a5`. The script checked the visible panel count, 6 px workspace gutter and splitter, and both tick pixels on exactly one panel per windowed capture. Reviewed Dark Browse and Home against the Q1d board references, and confirmed the Full captures show the prescribed shell structure, including the Session strip and Library overview. Compared fullscreen against the baseline for the title overlay, timeline, transport and action positions. The baseline and S2 geometry records match at the native 2560 × 1440 size. The 1400 × 918 capture sizes the borderless HWND after entering Browse fullscreen and keeps the fullscreen layout. Captures place the mpv fixture frame inside the real video surface bounds and include the separately rendered fullscreen overlays. Caption evidence is in the separate S4 captures.

Deviation found during S7: The first Home capture showed the scan chips stretching to about 684 px each when scan details were absent. The coordinator approved `8f996a5` to keep the chips at content width. The final Home capture measured 174 px and 76 px. The extended scan test reproduced the stretch before the fix in the zero- and one-warning cases. `uv run pytest tests/test_ui.py -k "scan_status_plural and not light"` → 3 passed, 393 deselected after the fix. The coordinator requested only this focused rerun after the sizing change.

Acceptance results at `91f36b7`, before the scan chip sizing correction:

- `uv run pytest tests/test_ui.py -k "(theme or toolbar or sidebar or surface or heading or fullscreen or capture_folder) and not light"` → 17 passed, 6 native-window cases skipped by the offscreen selection, 373 deselected.
- `uv run pytest tests/test_lite_browse.py` → 21 passed.
- `uv run pytest tests/test_config_editor.py -k "sidebar or header"` → 1 passed, 83 deselected.
- `uv run pytest tests -k "window_chrome or scan_status_plural"` → 5 passed, 1126 deselected.
- Windows 11 Dark → Light → Dark caption and status-bar pixel checks were verified at S4. The S7 Browse captures show the panels and active scan chips following the theme in the same open window.

Evidence under `.scratch/2026-12-12-015-panels/`: `lite-home-dark.png`, `lite-browse-dark.png`, `lite-browse-light.png`, `full-session-dark.png`, `full-editing-dark.png`, `full-export-dark.png`, `full-games-dark.png`, `browse-fullscreen-dark.png`, `caption-dark.png`, `caption-light.png`, `fullscreen-before.png`, `fullscreen-after.png`, `playback-before.json`, and `playback-after.json`. The capture script uses an isolated catalogue with synthetic media and seeded thumbnails of the fixture.

Follow-ups: P16 covers Browse below the player after P15 review. F24 covers inner panels on Full pages. The planner owns the art-library palette entry after review.

Summary: Docked panels, focus ticks, native caption colors, scan chips, folder cards and both palettes are implemented and captured. The panel drop stays after the 30-second playback check reported zero render and decoder drops both before and after. P15 is ready for review.

### Response to R1 — 2026-12-12

- R1-A [must] fixed in `95d806b`. `PanelHeader` enables Qt's styled background so the shared stylesheet paints the strip and bottom divider when the panel renders. The Games sidebar test now samples both pixels from the parent panel and failed on the old paint path. `uv run pytest tests/test_ui.py -k "test_config_sidebar_uses_continuous_surfaces and not light"` → 1 passed, 395 deselected. `uv run python .scratch/2026-12-12-015-review/strip_probe.py` reproduced `#11151B` at both points on `d1fd094` and measured `#141920` for the fill and `#2A323D` for the divider after the fix.
- Refreshed `lite-browse-dark.png`, `lite-browse-light.png`, and `lite-home-dark.png` at 1400 × 918 using the existing capture script's Lite routines. Pixel checks confirmed the fill and one-pixel divider on all eight visible strips across the three captures. Light uses `#F3F5F7` and `#C3CCD5`.
- R1-B [should] awaits the owner's decision. R1-C and R1-D remain review notes.

### Amendment execution — 2026-12-12

- Baseline `359a481` on clean `main`. `uv run pytest tests/test_ui.py -k "(session_header or next_undefined or atomic or heading) and not light"` → 24 passed, 372 deselected before the amendment.
- S8 (`53eb729`): Editing now uses its own library strip with the Session label, numeric position and 22 px Next pending action. Atomic Editing shows Single clip with an empty position and hidden action. The S8 selection passed (25 passed, 371 deselected), including the renamed strip geometry test. `full-editing-s8-dark.png` shows a single header on the library panel.

Coordinator clarification (Q11a): Keep the 20 px neutral-button content minimum and apply the specified 2 px reduction. At 100% scaling the standard neutral button measures 32 → 30 px and the standard input 28 → 26 px. The estimated 26 px button target assumed a 28 px baseline and was corrected by measurement.

- S9 (`4f597f2`): `uv run pytest tests/test_ui.py -k "(theme or toolbar or sidebar or surface or heading or fullscreen or capture_folder or session_header or next_undefined or atomic) and not light" --tb=short` → 38 passed, 6 native-window skips, 353 deselected. A native probe measured an 8 px splitter, 28 px strips, 12 px body margins, 26 px toolbar icons and 28 px protected player/navigation actions. The library search measures 27 px with the installed font, and its CSS minimum is 26 px. Fullscreen geometry matched the S2 baseline at 2560 × 1440. The Clip panel's existing controls and row spacing are preserved for P16, with the requested 12 px body padding applied.
- S10: `uv run python .scratch/2026-12-12-015-panels/capture_panels.py` recaptured and verified all eight 1400 × 918 views, including Session Dark, and `lite-browse-small-dark.png` at 1287 × 720. The capture checks verified 8 px gutters, 28 px strips with 10 px side insets, their fill and divider colors, and one focused panel per windowed image. Preview and Clip body margins measured 12 px on each side. Standard neutral buttons and inputs measured 30 px and 26 px. Editing shows one Session clips strip, and the small capture keeps the search, title, Share and playback controls fully visible.

Coordinator-approved S10 deviation: Capture at the actual minimum. `measure_browse_minimum.py` used the same Lite catalogue, clip fixture, Windows display and mpv runtime for both revisions. A request for 1100 × 720 produced 1283 × 720 at `3765cb3` and 1287 × 720 at `4f597f2`, an increase of 4 px in minimum width. The library/center widths at the minimum changed from 433/820 px to 439/824 px. Both revisions keep the output folder at 480 px and the Share selector at 140 px. The 1100 px capture waits for P16, which removes the fixed folder width in Lite. The two measurement records are `browse-minimum-baseline-3765cb3.json` and `browse-minimum-amended.json` under the capture directory.

### Response to R3 — 2026-12-12

- R3-A [must] fixed in `44d8999`. The shared clip delegate starts selection, hover and focus at the list viewport's left edge on Home, Browse, Session, Editing and Export. Browse thumbnails retain an 8 px inset from the card edge. The Dark regression test checks selection and hover against the search field's actual left coordinate in Browse and Home. `uv run pytest tests/test_ui.py -k "(library_card_edge_aligns_with_search or fullscreen) and not light" --tb=short` → 3 passed, 4 native-window skips, 392 deselected.
- Refreshed and inspected `lite-browse-dark.png` and `lite-home-dark.png` at 1400 × 918. Both selected-card edges and search fields start at x = 22. The Browse selected card previously started at x = 30.
- R3-B [note] remains part of P16's small-size review.

## Review

### R1 — 2026-12-12
Verdict: fix needed
Reviewed: f1025e6..1630d19 (code range 3765cb3..1630d19; clean tree)
Checks run:
- `uv run pytest tests/test_ui.py -k "(theme or toolbar or sidebar or surface or heading or fullscreen or capture_folder or scan_status_plural) and not light"` at 1630d19 → 20 passed, 6 desktop skips, 370 deselected (run by the reviewer: the recorded acceptance run was at 91f36b7, before the code change in 8f996a5)
- `uv run python .scratch/2026-12-12-015-review/strip_probe.py` → Dark: a `PanelHeader` inside a `PanelFrame`, grabbed with its parent, shows `#11151b` (panel) for the strip and `#11151b` at its bottom line; the same header grabbed alone shows `#141920` (run by the reviewer)
- Pixel samples of `lite-browse-dark.png` / `lite-browse-light.png`: strip rows y 42–74 are all `#11151B` / `#FFFFFF`, ground `#0B0E13` / `#DCE1E6`, search `#0E1217` / `#F6F8FA`, raised Share button `#1E242D` (run by the reviewer)
- `uv run pytest tests/test_lite_browse.py` → 21 passed; `uv run pytest tests/test_config_editor.py -k "sidebar or header"` → 1 passed; `uv run pytest tests -k "window_chrome or scan_status_plural"` → 5 passed, accepted from Execution notes at 91f36b7 (8f996a5 changes only the scan bar row, covered by the reviewer's run above)
- S2 playback 0/0 drops before and after, fullscreen geometry, Dark ↔ Light caption pixel checks: accepted from Execution notes (S2, S4)
- Visual: all eight captures plus `fullscreen-before/after.png` and `caption-dark/light.png` inspected against board checks `Q1d-home.png` and `Q1d-Q2c-Q4c.png`. Gutters, outlines, drop, ticks on exactly one panel, sunken inputs, raised buttons, Home cards and chips, scan chips, softer selection, Session strip with the `formHeading` Library overview, and the Games strip with its two 22 px actions all match. Fullscreen keeps its geometry and adds no chrome; only the letterbox and overlay fills changed, per the coordinator clarification. The caption has no seam with the navigation strip.
Findings:
- **R1-A** [must] `src/dfsorter/widgets.py` `PanelHeader` — the `QWidget[panelHeader="true"]` background and bottom border are never painted inside a window, because a Python `QWidget` subclass needs `Qt.WA_StyledBackground` (or a `PE_Widget` paint) for QSS backgrounds. Every header strip in every capture shows the panel colour with no divider (Dark `#11151B`, Light `#FFFFFF`), where the plan specifies `surface_panel_header` (`#141920` / `#F3F5F7`) and a 1 px `border_panel` line; the board's strips read as a distinct band. `test_config_sidebar_uses_continuous_surfaces` samples `header.grab()` alone, which fills from the palette, so it passes on broken output. Expected: strips paint their fill and bottom line in the live window; the test samples a grab of the window or panel at the strip and at its bottom line; Lite Browse Dark/Light and Lite Home Dark recaptured.
- **R1-B** [should] Editing — the library panel now shows the `LIBRARY · 11 clips` strip directly above the existing `Session clips 1 / 11` pane heading, two labels for one panel (`full-editing-dark.png`). Q2 names the strip `Library` everywhere, so this follows the plan; options are to leave it for F24, or to let the Editing strip read `Session clips` with `1 / 11` on the right and drop the body heading's title (keeping its action). Owner's call.
- **R1-C** [note] The Preview strip's right slot is empty; the board shows the playback position there (`01:19 / 01:59`). Not in Q2; candidate for P16 or an idea.
- **R1-D** [note] Suggested `standards/patterns.md` row: "Docked panels beside a native video surface: panel edges and ticks painted by the panel in its own 2 px inset, drop painted by the ground widget, no `QGraphicsEffect`; caption colour through `DwmSetWindowAttribute` 34/35/36 with silent fallback" (DFSorter P15, `widgets.py` `PanelFrame`/`PanelGround`, `window_chrome.py`).

### R2 — 2026-12-12
Verdict: pass
Reviewed: d1fd094..fd7d6a8
Checks run:
- `uv run pytest tests/test_ui.py -k "config_sidebar_uses_continuous_surfaces and not light"` at fd7d6a8 → 1 passed, 395 deselected (run by the reviewer; the test changed)
- `uv run python .scratch/2026-12-12-015-review/strip_probe.py` → strip `#141920`, bottom line `#2a323d` inside the panel grab (run by the reviewer)
- Pixel columns of the refreshed `lite-browse-dark.png` / `lite-browse-light.png` at x 300 and 900: strip rows `#141920` / `#F3F5F7` from y 42 to 66, panel body below (run by the reviewer); refreshed Browse Dark inspected against board `Q1d-Q2c-Q4c.png`
Earlier findings:
- R1-A [must] fixed (95d806b): `WA_StyledBackground` on `PanelHeader`; the test now samples fill and divider from the parent panel grab
- R1-B [should] open, owner's call (Editing library strip above the `Session clips` heading)
- R1-C [note] and R1-D [note] stand

### R3 — 2026-12-12
Verdict: fix needed
Reviewed: 359a481..ebda2ab (S8–S10)
Checks run:
- `uv run pytest tests/test_ui.py -k "(theme or toolbar or sidebar or surface or heading or fullscreen or capture_folder or session_header or next_undefined or atomic) and not light"` → 38 passed, 6 native-window skips, accepted from Execution notes at 4f597f2 (ebda2ab changes only the plan and index)
- Native measurements (8 px gutter, 28 px strips, 12 px body padding, button 32 → 30 px, input 28 → 26 px, minimum width 1283 → 1287 px): accepted from Execution notes (S9, S10)
- Pixel rows of `lite-browse-dark.png` and `lite-home-dark.png` at the search field (y 98) and Browse's selected card (y 190): search left edge x 22 on both pages; Browse selected-card fill starts at x 30, right edges both x 432 (run by the reviewer)
- Visual: refreshed captures inspected. Editing's library panel has one heading (`SESSION CLIPS · 1 / 11` with the next-pending action); gutters, strips and padding read as specified. The Browse Clip panel interior keeps its old control sizes through `#browseClipDetails` overrides, which follows the coordinator's instruction to leave that area to P16.
Findings:
- **R3-A** [must] `src/dfsorter/ui.py` `navigate_panel` `left_layout` margins / Browse library list — on Browse the clip list's selection and hover fill starts 8 px right of the search field and filter row (x 30 vs x 22 in `lite-browse-dark.png`), while the right edges match; before S9 both started at x 16. Expected: the library list's card edge aligns with the search field's left edge on every page that shows the clip list (Home, Browse, Session, Editing, Export), with a test asserting the left edges match on Browse and Home.
- **R3-B** [note] At the 1287 × 720 minimum the Browse video is about 200 px tall under the Clip panel (`lite-browse-small-dark.png`); P16's folded Share bar is expected to recover most of that height, and its small-size capture should confirm it.

### R4 — 2026-12-12
Verdict: pass
Reviewed: 595c7e0..c86ceb2
Checks run:
- `uv run pytest tests/test_ui.py -k "library_card_edge_aligns_with_search"` at c86ceb2 → 2 passed, 397 deselected (run by the reviewer; new test)
- Pixel rows of the refreshed `lite-browse-dark.png` / `lite-home-dark.png`: search field and Browse selected-card fill both start at x 22 (run by the reviewer)
- Fullscreen selection after the delegate change: accepted from the Response to R3
Earlier findings:
- R3-A [must] fixed (44d8999): `ClipDelegate` card and content start share one edge with the search and filter row on every clip-list page
- R3-B [note] stands for P16; R1-C and R1-D notes stand

### Follow-ups after acceptance — 2026-12-13
- R1-C [note] waived by owner: the playback time stays in the control bar only.
- R1-D [note] adopted: row added to DFDesign `standards/patterns.md` (DFDesign `f755848`).
