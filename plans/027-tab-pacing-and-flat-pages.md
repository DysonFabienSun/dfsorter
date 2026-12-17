# P27 — Clean tab pacing again, and flat violet on non-clip pages
<!-- File plans/027-tab-pacing-and-flat-pages.md; ID P27. IDs: DFDesign standards/ids.md. -->

Status: review
Base: bab37b4
Created: 2026-12-17 · Approved: 2026-12-17

> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal
Bring tab switches and clip reveals back to the pacing the owner tuned before P25. Switching pages should not stall, and the loading covers should match the surface they hide. Home, Review Queue and Games should show a flat violet working area instead of glass sampled from an unrelated clip.

## Context
Owner report (2026-12-17): switches used to be clean but feel off since the new working-area UI. The main symptom is the video reveal falling out of step with the page. The owner also says Home transparency "doesn't make sense".

Verified at Base:
- **The transition timing code has not changed since P12.** `src/dfsorter/page_transitions.py` was last touched in `de38272`. The delays in `show_ready_video` (frame delay, 100 ms warm-up), the 1000 ms `loading_indicator_timer` (`ui.py:512`) and the cover/reveal order are the owner-tuned originals. The regression comes from P25/P26 surfaces, not from these timings.
- **Glass rebuild stall.** `PanelGround.work_glass()` (`widgets.py`) caches one field for one size. `build_work_glass` (`work_glass.py`) runs per-pixel Python loops for saturation, blur and toning, all at field-relative resolution. Measured offscreen (`.scratch/2026-12-17-tab-pacing/glass_cost.py`): 114 ms at 900×700, 140 ms at 1200×850 and 200 ms at 1600×1000, all on the GUI thread.
- **Tab switches rebuild it.** In the probe `.scratch/2026-12-17-tab-pacing/test_probe.py` (Full, Dark, 1600×1000 window, 800×950 work area), the glass is rebuilt on these switches:
  - Games→Home, Browse→Home and Export→Home each pay a full rebuild of about 75–85 ms.
  - The Browse frames measure 824 px wide against 800 px elsewhere, so the single-size cache misses.
  - Games and Export reset the glass source (rebuilt flat, 2 ms), so the next glass page rebuilds.
  - Home switches take 141–156 ms now against 62–77 ms at pre-P25 commit `964b2e2`, measured with the same probe. The other switches are unchanged (Review Queue 78→91, Games 237→235–250, Browse 109→108, Export 77→79 ms).
- **Clip-scope cover is the wrong color.** `transition_cover` (`#pageLoading`) is a child of the central widget, outside `WorkAreaFrame`. `theme.py:507` styles it `surface_workspace`, which is `#131A21` in Dark and `#FFFFFF` in Light. For `scope == "clip"` it covers `window.center` or the Export video container, which sit inside the violet working area (`work_surface` `#1D1B28` / `#F8F6FF`, or glass). Clip loads therefore flash a slate block in Dark and a white block in Light.
- **The command cover is transparent in Dark.** `command_cover` (`#commandCover`) is a child of `command_area`, which `editing.py:1317` places inside `content_panel` (a `WorkAreaFrame`). `_working_area_rules` (`theme.py:894`) sets it to `work_fill`. That is `transparent` whenever glass is active (`theme.py:479`), so during Editing clip loads the command bar shows through.
- **How the glass reaches a page.** `content_panel` is a single `WorkAreaFrame` shared by Home, Review Queue (`Session`), Editing, Export and Games (`Config`). `ui.py:459` tracks it with `browse.preview_panel`, `browse.clip_panel` and, in Lite, `browse.share_panel`. `PanelFrame.paintEvent` paints `work_surface` and then the glass. Descendants are already transparent, so skipping the glass leaves flat `work_surface`. `refresh_work_glass` (`ui.py:867`) takes its source from the Home library's current row.
- Spec: `specs/ui-layout-guide.md` § Working area (lines 370–390) describes glass on every page, and a field built at one eighth of field resolution.
- Pattern: DFDesign `standards/patterns.md` → "Frosted glass in Qt widgets without backdrop blur". It processes a 32 px thumbnail once and scales it up. P27 goes back to that shape: a fixed small seed, so per-size work is only a Qt smooth scale and the grain overlay.
- Existing tests: `tests/test_lite_browse.py::test_working_area_glass_normalizes_thumbnails_and_stays_inside_frames`, `tests/test_ui.py::test_non_video_page_switch_skips_transition_cover` and `::test_page_cover_keeps_outgoing_content_visible`.

## Decisions
- Q1 Glass pages: glass only on Browse, Editing and Export. Home, Review Queue and Games paint flat opaque `work_surface` (`#1D1B28` Dark). This applies to Full and Lite; Lite's Home is flat too (owner: Q1a). Glass sampled from a clip only makes sense where that clip is on screen.
- Q2 Pacing fix: remove the stall rather than retune delays. Process each thumbnail once into a fixed small seed, rescale it per frame size, and keep the cache across tab switches (owner: Q2a). The timings are unchanged since P12 and the measured extra cost is the rebuild.
- Q3 Symptom: the video reveal falls out of step. The owner tuned the original pacing carefully, so the tuned delays stay exactly as they are (owner: Q3, "mostly 3").
- Q4 Cover surface: a loading cover paints exactly what it hides. Over a glass frame it draws the same glass slice as the frame, aligned with `work_origin()`. Over a flat page it draws `work_surface`. The command cover is opaque in the same way (owner: Q4a, by go on the draft). Any color difference at cover show or hide reads as a flash.
- Q5 Glass look: the fixed-seed glass may differ slightly from the P26 field at window sizes other than the reference. The owner judges a side-by-side Dark capture; there is no pixel-identity requirement (owner: Q5a, by go on the draft). Pixel identity would rule out size-independent processing.
- Q6 Glass source lifetime: the source changes only when the Home library's current clip, its thumbnail or the theme changes. Page switches never clear or rebuild it. Non-glass pages skip painting it but keep the cache (repo: follows Q2).
- Q7 Seed and cache: the processed seed is one fixed size, 160 px on the long edge. Saturation, crop, blur and toning run on it once per source. Per-size fields are a smooth scale of the seed plus the veil and grain, cached by size in a small LRU of 4 entries so 800 and 824 px both stay warm (repo: follows Q2). Blur radius is expressed in seed pixels so the softness at a 1000 px field matches P26.
- Q8 Library width across tabs (added 2026-12-17 after R2): the library keeps one position on every page in Full and Lite. The workspace splitter's content minimum is the largest minimum width among all built pages, not the current page's (`ui.py:157` `CurrentPageStack.minimumSizeHint`), so a page switch never moves the splitter. Dragging and Reset Layout still work within that bound, and nothing persists across restarts (owner: "the left bar position is synced across tabs"). `ui-layout-guide.md:454` already requires "Preserve the library width as navigation changes", and spec §9.4 says the same for Lite. Measured at Base `106a769`: with a 1600×1000 window, Browse's page minimum (824 px) pushes the library from 776 to 752 px one event pass after the page is shown, and returning to Home moves it back. The other pages' minimums (382–554 px) don't bind.
- Q9 Browse minimum (added 2026-12-17 after R3): the Full Browse Share form's Output folder field can shrink to 240 px, expands to fill its row, and has no 480 px cap, as in Lite. The shared content minimum then drops to roughly Export's (~560 px), so a fresh window opens 1400 × 918 again and the window can narrow (owner: Q9a).
- Q10 Library minimum across tabs (added 2026-12-17 after R4; owner live report: "its divider still moves" on Review Queue): the library side reserves the widest library minimum of any page, in Full and Lite, the same way S6 does for the content side (owner: Q10a). Measured at `9c9e7b7` (`.scratch/2026-12-17-tab-pacing/test_library_min_probe.py`): the library panel minimum is 439 px on Home and Browse, 577 px on Review Queue (its filter row adds **Captured**), 320 px on Export and 176 px on Games. With the library at 450 px on Home, opening Review Queue moves the splitter from [450, 926] to [577, 799] one event pass after the switch, and leaving moves it back. Accepted cost: the window minimum rises from 1051 px to about 1190 px, and the library cannot be dragged narrower than 577 px. Keep the reserve current: recompute it when a filter button label changes width (Games/Projects counts, Clips selection, Captured choice), so a page switch never moves the splitter.

## Constraints
- Do not change `page_transitions.py` timing values, timer intervals, or the order of hide/show/raise/mask calls, except where S3/S4 need cover painting.
- Light never uses glass (D18-Q2a); Light covers paint `#F8F6FF` over the working area.
- The mpv video surface and `videoContainer` stay opaque. Gutters and the library keep their own surfaces.
- Theme-switch time must not regress beyond P26's measurement (1160 ms Full).

## Steps
- [x] S1 Fixed-seed glass. Split `build_work_glass` into `build_glass_seed(thumbnail, colors)`, which runs once per source at 160 px on the long edge, and `glass_field(seed, size, colors)`, which does a smooth scale plus veil and grain. `PanelGround` caches the seed per source and the fields in a size-keyed LRU of 4. — check: a focused test asserts `glass_field` at 1600×1000 takes < 15 ms with a warm seed, and that the existing `test_working_area_glass_normalizes_thumbnails_and_stays_inside_frames` still passes.
- [x] S2 Stable source. Find why Games and Export reset the glass source on switch (start at `refresh_library` in `panel()` and the `currentChanged` → `queue_work_glass` path). Make page switches leave the source unchanged (Q6). — check: the probe from `.scratch/2026-12-17-tab-pacing/test_probe.py`, promoted to a test, shows no seed builds across Home→Review Queue→Games→Home→Browse→Home→Export→Home with one selected clip.
- [x] S3 Glass only on clip pages. `PanelGround` gains a page flag set by `Window.panel()`, so frames paint glass only when `current_panel` is Browse, Editing or Export. Other pages paint flat `work_surface` (Q1). — check: in a Dark pixel test with a blue thumbnail, the Home, Review Queue and Games `content_panel` pixel equals `#1D1B28` within 3 per channel, and the Editing pixel is bluer than `#1D1B28`.
- [x] S4 Covers match what they hide. Clip-scope `transition_cover` and `command_cover` paint the working area's surface: the glass slice aligned with `work_origin()` on glass pages, `work_surface` otherwise (Q4). Page-scope covers keep the outgoing-page grab. — check: in Dark with a blue thumbnail, during a clip-scope transition on Editing, a pixel of `transition_cover` equals the same position in a `content_panel` grab taken before the transition, and a `command_cover` pixel is not transparent and equals the frame pixel beneath. In Light, both equal `#F8F6FF`.
- [x] S5 Specs. Update `specs/ui-layout-guide.md` § Working area: glass pages (Q1), the fixed seed and size LRU (Q7) replacing "one eighth of field resolution", and covers matching the surface (Q4). — check: diff review.
- [x] S6 One library position across tabs (Q8). Make the content side's minimum width the maximum over all pages in the stack, including pages not yet shown (force their layout once if their hint is not ready), so `splitter.sizes()` is identical before and after every page switch. Clamp the existing sizes once if the new minimum exceeds them. — check: a test at 1600×1000 Full Dark that visits Home→Browse→Review Queue→Games→Export→Home→Browse→Home, checks `splitter.sizes()` both synchronously after `navigate_panel` and after `processEvents()`, and finds them identical across every visit. The same test in Lite covers Home↔Browse.
- [x] S7 One library minimum across tabs (Q10). Set the library panel's minimum width to the maximum library minimum over all pages, measuring each page's filter row including buttons hidden on the current page (Captured, and the Browse filter set). Recompute it when those labels change. Reset Layout and the Lite 37% default still clamp to both minimums. — check: extend `test_library_splitter_stays_in_place_across_pages` so that, after setting the library to its narrowest allowed width on Home, visiting Home→Review Queue→Home→Browse→Export→Games→Review Queue leaves `splitter.sizes()` identical synchronously and after `processEvents()`, in Full and Lite (Lite covers Home↔Browse). Record the new window minimum and update `test_full_browse_share_folder_allows_narrow_window`'s ceiling to the measured value plus 10 px.

## Acceptance checks
- [x] The promoted probe test (S2) reports Home switch times within 10 ms of the pre-P25 figures on the same machine (62–77 ms) and zero seed builds during switches. Record the numbers in Execution notes.
- [x] `uv run pytest tests/test_lite_browse.py::test_working_area_glass_normalizes_thumbnails_and_stays_inside_frames` plus the new S1–S4 tests (Dark cases only) → pass.
- [x] `uv run pytest tests/test_ui.py -k "transition_cover or page_cover_keeps"` → pass.
- [x] Captures in Full Dark: Home, Review Queue and Games flat violet; Browse, Editing and Export glass compared side by side with a P26 capture at the same window size (Q5). Saved under `.scratch/2026-12-17-027-tab-pacing/` with `widget.grab()` only.
- [ ] S6/S7 tests from above → pass, and the library edge does not move when switching tabs live (owner check; reopened after R4 because Review Queue still moved it).
- [ ] Owner live check (desktop, Dark): Home↔Browse↔Editing↔Export switches and next/previous clip in Editing show no slate or white block and no visible command-bar flicker, and the video reveal feels as it did before P25.

## Out of scope
- Retuning any transition delay, warm-up or loading-indicator interval (Q3).
- The Games switch cost (about 235 ms both before and after P25); track it separately if wanted.
- Glass in Light, or glass outside the working area.

## Execution notes

Baseline: `d9fbaa1`, 2026-12-17. The only commit after Base adds this plan. The existing glass and transition-cover selection passed (3 tests). The original probe (`uv run --no-sync pytest -q -s -p conftest .scratch/2026-12-17-tab-pacing/test_probe.py`, `PYTHONPATH=tests`) measured Home at 154/155/140/64 ms, with 83/71/75 ms builds on the first three returns. `glass_cost.py` took 205 ms at 1600×1000. The original probe's Editing navigation stayed on Home because no review was active.

- S1: `40d7235`. Warm 1600×1000 field median 6.20 ms, existing glass check passed (2 tests total). The fixed crop uses 135×160 to match the reference 800×950 working area.
- S2: `7d6732a`. The shared library's selection model emits `currentChanged` as rows are removed even when the list widget's signals are blocked. Track the actual Home selection and ignore navigation-time changes. The promoted probe passed with zero builds and Home returns at 62/77/63/63 ms. The existing Lite glass test now selects its source on Home and retains all of its visual assertions.
- S3: `46d9b87`. The Full Dark page pixel and promoted probe checks passed (2 tests). The timing samples in this run varied with the test run, so the acceptance probe will run separately.
- S4: `2b2e457`. Both Editing covers matched the underlying frame pixel and were opaque in Dark and Light (2 tests).
- S5: `d4c3730`. Diff review passed. Updated the main specification's theme summary along with the UI Layout Guide so both describe the same pages and source.
- S1 follow-through: `77bd962`. Move seed processing to the source change so the first entry into a clip page also uses a prepared seed. The promoted probe starts on Home without pre-navigation or manual cache warming.

Acceptance at `77bd962`:

- `uv run pytest -q -s tests/test_work_glass.py::test_switching_pages_keeps_home_glass_seed` → 1 passed in 2.01 s, zero seed builds. Home returns from Games, Browse, Export and Review Queue took 62/80/61/63 ms. The original probe against `964b2e2` on the same machine took 62/77/63/63 ms. A combined test run measured 94/109/79/80 ms, so use the standalone command for comparison.
- `uv run pytest -q -s tests/test_lite_browse.py::test_working_area_glass_normalizes_thumbnails_and_stays_inside_frames tests/test_work_glass.py` → 6 passed in 15.02 s, including the explicit Light cover check. Warm 1600×1000 field median 5.75 ms.
- `uv run pytest -q tests/test_ui.py -k 'transition_cover or page_cover_keeps'` → 2 passed, 404 deselected in 2.38 s. Scoped Ruff and `git diff --check` passed.
- `uv run --no-sync python .scratch/2026-12-16-025-working-area/timing-r1.py` → native Full medians 2859.8 ms at P26 and 2870.4 ms at P27 in the final paired run, with overlapping sample ranges. The earlier native pair was 2821.5 ms at P26 and 2785.1 ms at P27. The historical 1160.4 ms P26 baseline did not reproduce, so the absolute theme-switch budget is unverified.

Evidence: `.scratch/2026-12-17-027-tab-pacing/`. The Full Dark `p27-*.png` grabs cover all six pages at 1600×1000, and `compare-browse.png`, `compare-editing.png` and `compare-export.png` pair P26 (left) with P27 (right) using the same thumbnail and playback runtime. Native video is outside the widget grab. Test and timing logs are in the same directory.

Follow-ups: Owner to judge the P26/P27 glass comparisons and perform the Dark desktop reveal and next/previous clip check.

Blocked: Absolute Full theme-switch timing cannot be signed off because the current environment also measures P26 at approximately 2.8 s. The paired samples overlap across the two versions.

Summary: The Home selection owns the Dark glass seed across tabs. Flat pages skip glass painting, and clip loading covers use the same field coordinates as the frames. Transition delays and video visibility sequencing remain as before. Review the standalone timing and Dark captures first.

### Response to R1 — 2026-12-17

- R1-A [must] fixed in `e1777a9`. Browse follows `browse_id`, Editing follows the loaded clip, and Export follows the current library row after preview selection settles. Flat pages retain the last seed and fields without requesting glass for their own selections. A missing thumbnail paints the fallback while retaining the last valid seed. `tests/test_work_glass.py::test_glass_follows_clip_on_screen` passed for all three pages. The same-clip switch probe reported zero seed builds and Home returns of 62/78/70/63 ms.
- R1-B [must] fixed in `e1777a9`. The 27 × 32 px seed uses smooth scaling for softness and retains saturation and tone processing. `test_glass_seed_builds_within_frame_budget` reported 3.20 ms median against the 10 ms limit. The warm 1600×1000 field reported 5.34 ms against the 15 ms limit. The copied reviewer probe corrected an unterminated print string and reported 3.3 ms average and the new Browse clip as the active glass source (2 passed).
- R1-C [note] remains a follow-up to re-baseline the absolute theme-switch budget.
- Checks at `e1777a9`: `uv run --no-sync pytest -q -s tests/test_work_glass.py tests/test_lite_browse.py::test_working_area_glass_normalizes_thumbnails_and_stays_inside_frames tests/test_ui.py -k 'glass or clip_covers_match or transition_cover or page_cover_keeps'` → 12 passed, 404 deselected in 23.63 s. Scoped Ruff and `git diff --check` passed.
- Evidence: refreshed the six P27 Full Dark widget grabs and three P26/P27 comparisons under `.scratch/2026-12-17-027-tab-pacing/`. Logs are in `r1-fixed/`. Owner visual comparison and the Dark desktop playback check remain pending.

### S6 execution — 2026-12-17

- Baseline at `fed4f39`: the new splitter test reproduced the Full Dark change from [788, 788] to [752, 824] after Browse's event pass. Lite passed at this window size.
- S6: `bdc757f`. Use Qt's all-pages minimum width while preserving the current page's minimum height. Polish the stack once and reserve the framed content width, including its inset, before Reset Layout applies the initial split. The content side stops at that minimum when dragged towards collapse.
- `uv run pytest -q tests/test_interface_mode.py::test_library_splitter_stays_in_place_across_pages tests/test_interface_mode.py::test_lite_workspace_layout` → 4 passed in 2.62 s. Both modes kept the same splitter sizes immediately after navigation and after processing events. The existing Lite checks covered dragging, resizing and Reset Layout. Scoped Ruff and `git diff --check` passed.
- Native Dark check with `uv run pytest --desktop -m desktop -p conftest -q -s .scratch/2026-12-17-027-tab-pacing/s6/test_native_edge.py` and `PYTHONPATH=tests` → 2 passed in 3.42 s. Actual tab clicks held the splitter handle at x=768 in Full and x=1155 in Lite at the clamped bound. Reset Layout restored the default split in both modes. Widget grabs and logs are in `.scratch/2026-12-17-027-tab-pacing/s6/`.
- Follow-ups: The separate owner Dark playback check remains open. No S6 blockers.

### Response to R3 — 2026-12-17

- Baseline at `c3f885f`: the reviewer minimum-width probe reproduced 1628 px on startup and a 1291 px minimum on Home and Browse.
- R3-A [must] fixed in `06cc842`. The Full Browse Output folder field has a 240 px minimum and expands in the existing Share row. S6's shared splitter minimum remains in effect. Fresh startup and Reset Layout restore 1400 × 918. The measured window minimum is 1051 px, within the approved 1060 px ceiling. The reviewer probe reproduced 1051 px before and after Browse navigation.
- `uv run pytest -q tests/test_interface_mode.py::test_full_browse_share_folder_allows_narrow_window tests/test_interface_mode.py::test_library_splitter_stays_in_place_across_pages tests/test_interface_mode.py::test_lite_workspace_layout tests/test_ui.py::test_browse_form_alignment_and_title_style` → 6 passed in 6.38 s. Scoped Ruff and `git diff --check` passed.
- Evidence: `.scratch/2026-12-17-027-tab-pacing/r3/full-dark-browse-1051.png` and `full-dark-browse-1400.png`. Offscreen Qt widget grabs measured 244 px and 593 px for the field. The capture and reviewer probes passed (2 tests). The native capture attempt reported different geometry after Browse navigation, so the captures use the same offscreen environment as the width regression test. The separate owner Dark playback check remains pending.

### S7 execution — 2026-12-17

- Baseline at `07562f2`: the original library-width probe moved the Full splitter from [450, 926] to [577, 799] after Review Queue settled and back to [450, 926] on Home.
- S7: `33312e4`. Reserve the widest filter layout by measuring the real controls, including hidden buttons. Full adds the row widths and spacing. Lite keeps its wrapping layout and reserves its widest control. Filter label changes refresh the reserve, including programmatic Browse changes that block selection signals.
- `uv run pytest -q` with the nodes `test_library_splitter_stays_in_place_across_pages`, `test_library_minimum_tracks_hidden_captured_filter`, `test_full_browse_share_folder_allows_narrow_window`, `test_lite_workspace_layout` in `tests/test_interface_mode.py` and `tests/test_ui.py::test_browse_form_alignment_and_title_style` → 9 passed in 5.06 s. Both splitter bounds stayed stable synchronously and after events. Scoped Ruff and `git diff --check` passed.
- The original library and minimum-width probes passed (2 tests). The Full minimum measured 1189 px, so the regression ceiling is 1199 px. Fresh Full startup still measured 1400 px wide.
- With `PYTHONPATH=tests`, `uv run pytest --desktop -m desktop -p conftest -q -s .scratch/2026-12-17-027-tab-pacing/s7/test_native_edge.py` → 2 passed in 3.30 s. Native tab clicks held the handle at x=573 in Full and x=178 in Lite at the library minimum. Reset Layout clamped Full to [573, 803] and restored Lite to [508, 864]. Full and Lite Dark grabs are saved in the same directory.
- Follow-ups: The combined S6/S7 acceptance box includes the owner's live confirmation and remains open along with the owner's Dark playback check. R1-C theme timing remains a separate follow-up. No S7 blockers.

## Review

### R1 — 2026-12-17
Verdict: fix needed
Reviewed: bab37b4..5ec592f
Checks run:
- `uv run pytest -q -s tests/test_work_glass.py::test_switching_pages_keeps_home_glass_seed` → 1 passed, Home returns 62/80/61/63 ms, zero seed builds; accepted from Execution notes at 77bd962 (5ec592f otherwise changes the plan files and reorders the `widgets` import in `ui.py`, with no behavior change).
- `uv run pytest -q -s tests/test_lite_browse.py::test_working_area_glass_normalizes_thumbnails_and_stays_inside_frames tests/test_work_glass.py` → 6 passed; warm 1600×1000 field 5.75 ms; accepted from Execution notes at 77bd962.
- `uv run pytest -q tests/test_ui.py -k 'transition_cover or page_cover_keeps'` → 2 passed; accepted from Execution notes at 77bd962.
- Reviewer probe `.scratch/2026-12-17-027-review/test_review_probe.py::test_seed_cost` → `build_glass_seed` on a 320×180 thumbnail averages 138 ms over 5 runs (run by the reviewer).
- Reviewer probe `.scratch/2026-12-17-027-review/test_review_probe.py::test_browse_follows_clip` → after going to Browse and selecting a different clip, `browse_id` = the new clip but `work_glass_clip_id` = an earlier clip (run by the reviewer).
- Reviewer probe `.scratch/2026-12-17-027-review/test_review_probe2.py` → on Home, `work_glass_clip_id` follows each selection change (run by the reviewer).
- Review sheet deferred to R2: R1-B changes how the glass is built, so the current captures will be stale.
Findings:
- **R1-A** [must] `ui.py` `update_work_glass_selection` / `refresh_work_glass` — the glass on clip pages shows the last clip selected on Home, not the clip on screen. In Browse, selecting another clip leaves the glass on the Home clip, and Editing and Export likewise ignore their own clip. Q1's reason ("glass sampled from a clip only makes sense where that clip is on screen") requires the opposite. The cause is the planner's Context and Q6, which wrongly described `self.library` as Home-only (it is the shared list), not the executor. Expected: on Browse, Editing and Export the source is the clip on screen (Browse: `browse_id`; Editing: the loaded Editing clip; Export: the current library clip, as before P27). Selection changes fired by the list rebuild during navigation stay ignored (the S2 finding). An unchanged clip keeps its seed, so a tab switch with no clip change still builds nothing. Q6 is amended to this.
- **R1-B** [must] `widgets.py` `PanelGround.set_glass_source` → `work_glass.build_glass_seed` — each source change runs per-pixel Python loops at 135×160 on the GUI thread: 138 ms, slower than P26's lazy 1/8 field (~80 ms at 800×950). It also runs eagerly on every Home selection, where the glass is never shown, so stepping through the Home list now stalls about 138 ms per step. After R1-A, Browse clip-to-clip navigation would pay the same cost. Expected: seed processing under 10 ms per source on the reference thumbnail, measured by a test like `test_glass_field_scales_warm_seed_within_frame_budget`. For example, use the `patterns.md` approach of processing a 32 px thumbnail, or Qt-only operations (smooth down/up scaling for blur, a QPainter blend for desaturation and toning). Q7's 160 px seed size is amended accordingly. Whether a seed is built while the current page is flat is left to the executor, as long as entering a clip page does not stall.
- **R1-C** [note] The absolute theme-switch budget (Constraint, 1160 ms) cannot be verified because P26 also measures about 2.8 s in this environment. Not attributable to P27; re-baseline separately if wanted.

### R2 — 2026-12-17
Verdict: pass
Reviewed: e09e774..d656de7
Checks run:
- `uv run --no-sync pytest -q -s tests/test_work_glass.py tests/test_lite_browse.py::test_working_area_glass_normalizes_thumbnails_and_stays_inside_frames tests/test_ui.py -k 'glass or clip_covers_match or transition_cover or page_cover_keeps'` → 12 passed; seed median 3.20 ms, warm 1600×1000 field 5.34 ms, same-clip switches zero seed builds, Home returns 62/78/70/63 ms. Accepted from Execution notes at e1777a9 (d656de7 changes only the plan files).
- Reviewer probes, rerun by the executor at e1777a9 (`.scratch/2026-12-17-027-review/probes/`) → seed 3.3 ms average, and the Browse clip is the active glass source.
- Diff review of e1777a9: Browse (`browse.py` clip set), Editing (`editing.py` after load) and Export (`project_workspace.py`) each queue a glass refresh, and `panel()` queues one on entry. `work_glass_clip_id` resolves the on-screen clip per page and returns None on flat pages. `refresh_work_glass` does nothing on flat pages, so Home selection no longer builds seeds. The box blur and `work_glass_blur` token are removed; the smooth upscale of the 27×32 seed supplies the softness (reviewer).
- Review sheet `.scratch/2026-12-17-027-review/sheet.html`: the P26/P27 comparisons on Browse, Editing and Export are visually very close, and Home, Review Queue and Games are flat violet (reviewer, from the executor's widget grabs).
Earlier findings:
- R1-A [must] fixed (e1777a9), verified by `test_glass_follows_clip_on_screen` and the reviewer probe.
- R1-B [must] fixed (e1777a9), verified by `test_glass_seed_builds_within_frame_budget` (3.20 ms against a 10 ms limit).
- R1-C [note] still open as a follow-up (theme-switch budget re-baseline).
Findings:
- **R2-A** [note] The `test_working_area_glass_normalizes_thumbnails…` fallback assertion now simulates a missing thumbnail instead of clearing the selection. That is equivalent under the new source model, since flat pages and no-clip states share the same paint path.
- **R2-B** [note] Suggest updating the DFDesign `patterns.md` "Frosted glass" row: process a tiny fixed seed (27×32) once per source and rely on smooth upscaling for blur. Cache fields by size in a small LRU, and make loading covers paint the same field slice so covers never flash (P27).
- Owner checks left: Q5 visual comparison on the sheet, and the live Dark tab-switch and Editing next/previous reveal check.

### R3 — 2026-12-17
Verdict: fix needed
Reviewed: fed4f39..e400e81
Checks run:
- `uv run pytest -q tests/test_interface_mode.py::test_library_splitter_stays_in_place_across_pages tests/test_interface_mode.py::test_lite_workspace_layout` → 4 passed; native Dark handle check 2 passed. Accepted from Execution notes at bdc757f (e400e81 changes only the plan files).
- Reviewer probe `.scratch/2026-12-17-tab-pacing/test_splitter_probe.py` → `splitter.sizes()` stays [776, 828] synchronously and after events on every switch (run by the reviewer).
- Reviewer probe `.scratch/2026-12-17-tab-pacing/test_minwidth_pages.py`, at fed4f39 (temporary worktree) and at e400e81 → before S6: default window 1400 wide, minimum 881 px on Home and 1287 px only on Browse (Browse pushed the window wider). After S6: default window 1628 wide, minimum 1291 px on every page; resizing to 1000 px leaves the window at 1291 (run by the reviewer).
Earlier findings:
- R1-C [note] still open (theme-switch budget re-baseline).
Findings:
- **R3-A** [must] `ui.py:557` content minimum — S6 does keep the library in one place, but it does so by applying Browse's 828 px minimum to every page. The window can no longer be narrower than 1291 px anywhere (881 px on Home before), and a fresh window opens 1628 wide, contrary to spec §9.4 ("Reset Layout restores a normal 1400 × 918 window"). The cause is Full Browse's Share form: `browse.py:299` fixes the Output folder field at 480 px, plus a 140 px Share mode box on the same row, which sets Browse's 824 px page minimum. Expected (Q9a): replace `browse.py:299` `setFixedWidth(480)` with a 240 px minimum and an expanding policy. Keep S6's all-pages minimum. A test asserts that a fresh Full window is 1400 wide and that its minimum width is at most about 1020 px (library minimum + about 560 + handle and margins), and the S6 splitter test still passes. Capture Full Dark Browse at 1000 px and 1400 px to show the Share row and the folder field.

### R4 — 2026-12-17
Verdict: pass
Reviewed: c3f885f..ab0ef89
Checks run:
- `uv run pytest -q tests/test_interface_mode.py::test_full_browse_share_folder_allows_narrow_window tests/test_interface_mode.py::test_library_splitter_stays_in_place_across_pages tests/test_interface_mode.py::test_lite_workspace_layout tests/test_ui.py::test_browse_form_alignment_and_title_style` → 6 passed. Accepted from Execution notes at 06cc842 (ab0ef89 changes only the plan files).
- `uv run pytest --desktop -m desktop -p conftest -q -s .scratch/2026-12-17-027-tab-pacing/s6/test_native_edge.py` at ab0ef89 → 2 passed. Native tab clicks held the handle at x=988 in Full and x=1155 in Lite; Reset Layout gave [435, 941] and [508, 864]. This settles the executor's unexplained native-geometry note for the splitter (run by the reviewer).
- Diff review of 06cc842: `browse.py` swaps `setFixedWidth(480)` for a 240 px minimum with an Expanding policy, and the column stretch moves from 5 to 1 so the field takes the slack. Capture `full-dark-browse-1051.png` shows the Share row intact at the minimum width (reviewer).
- The 1060 px ceiling replaced the reviewer's 1020 px estimate in R3-A, agreed with the executor; measured minimum 1051 px.
Earlier findings:
- R3-A [must] fixed (06cc842), verified by `test_full_browse_share_folder_allows_narrow_window` and the native check above.
- R1-C [note] still open (theme-switch budget re-baseline).
Findings: none new. Owner checks left: Q5 glass look on the sheet, the live library edge, and the live Dark reveal check.

### R5 — 2026-12-17
Verdict: pass
Reviewed: 07562f2..407a9a2
Checks run:
- Focused tests (9 passed), the original probes and the native Dark checks: accepted from Execution notes at 33312e4 (407a9a2 changes only the plan files).
- `.scratch/2026-12-17-tab-pacing/test_library_min_probe.py` at 407a9a2, with the library dragged to its narrowest on Home → [577, 799] stays identical synchronously and after events across Review Queue, Home, Browse, Home and Review Queue. At 9c9e7b7 it moved [450, 926] → [577, 799] → back (run by the reviewer).
- `uv run pytest --desktop -m desktop -p conftest -q -s .scratch/2026-12-17-027-tab-pacing/s6/test_native_edge.py` at 407a9a2 → 2 passed; Lite handle held at x=1155 and Reset Layout [508, 864] (run by the reviewer).
- Diff review of 33312e4: `ClipLibrary.update_minimum_width` takes the widest of the shared row (with Captured in Full) and the Browse row, and sets it as the library panel's explicit minimum. Filter buttons emit `labelChanged` and theme changes recompute it.
Earlier findings:
- R1-C [note] still open (theme-switch budget re-baseline).
Findings:
- **R5-A** [note] `ui.py:564` `setChildrenCollapsible(False)` also stops the library from being dragged fully closed, which was possible before. That is consistent with Q10's fixed minimum, but it is an unannounced change; the owner can ask for collapse back if it was used.
- **R5-B** [note] `update_minimum_width` duplicates layout math: it sums button widths, spacing and five layouts' margins. A future change to the library header or filter-row layout must keep that sum in step. The S7 test guards against drift on the current pages.
Owner checks left: Q5 glass look on the sheet, and the live checks for the library edge and the Dark video reveal, after restarting DFSorter Dev.
