# P32 — Full fits a 1000 px window; guide and Games Fields text
<!-- File plans/032-full-1000px-and-text.md; ID P32. IDs: DFDesign standards/ids.md. -->

Status: done
Base: 0719404
Created: 2026-12-18 · Approved: 2026-12-18

> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal
Owner, 2026-12-18: "do F36-38".
- F36: in Full, the window can be narrowed to 1000 px in English and Chinese. Wide windows look unchanged, and the library divider still stays in one place on every tab.
- F37: the UI layout guide matches what P31 shipped.
- F38: the Games Fields tab shows no English in Chinese.

## Context
- Planner measurement, 2026-12-18 (`.scratch/2026-12-18-f36-width/measure.py`, offscreen, YaHei registered, `AUDIT_LANG=en|zh_CN`):

  | | en | zh_CN |
  |---|---|---|
  | Full window minimum | 1189 | 1127 |
  | library minimum | 577 | 530 |
  | content minimum | 588 | 573 |
  | margins and splitter handle | 24 | 24 |

  Per-page content minimums are listed in this table:

  | Page | en | zh_CN |
  |---|---|---|
  | Home | 378 | 371 |
  | Browse | 584 | 563 |
  | Session | 475 | 442 |
  | Editing | 553 | 569 |
  | Export | 535 | 568 |
  | Config | 446 | 338 |

  Browse is driven by `browseClipDetails` (the Output folder row, with the P27 Q9a 240 px folder field). Editing and Export are driven by `playerControlBar`.
- The library minimum comes from P27 Q10a: `clip_library.py` `update_minimum_width()` sums the filter row widths and reserves the widest page so the divider never moves. In en the row is Clips 148 + Games 96 + Projects 95 + Captured (Review Queue) 134, plus the two icon buttons and spacing. `CurrentPageStack.minimumSizeHint` takes the content minimum across all pages.
- At 1000 px the budget is 1000 − 24 = 976 px for library plus content.
- F37: P31 R1-C. The guide is `specs/ui-layout-guide.md`. P31 changed four things: the Editing count shows "—" with no review, the Editing tip moves to its own line above the chips at narrow widths, the volume slider is 56–100 px, and Lite libraries have no Projects filter.
- F38: `config_editor.py:1078–1089` has these unwrapped strings, all in the Fields tab:
  - "Input prefix"
  - "The field name already works as a prefix. Add shorter prefixes, such as wpn."
  - "Source value", "Target field" and "Target value"
  - "A source value fills another field when it is empty; explicit values take priority."

## Decisions
- Q1 F36 target: in Full, `Window.minimumSizeHint().width()` ≤ 1000 in en and zh_CN, measured like the planner's script.
- Q2 Library: all library filter rows (shared, Browse, and Review Queue with Captured) wrap onto a second line together whenever the library is narrower than the widest single-line row of any page. Because they wrap together, the list's top edge stays at the same height on every tab. The library minimum stays one value for all pages (P27 Q10a), but it now comes from the wrapped layout. Its target is ≤ 400 px, and the search field shrinks with it. At widths where one line fits, nothing changes. Use a flow layout or a two-row grid; don't elide or shorten button labels.
- Q3 Content: reduce the Browse folder field minimum (P27 Q9a, 240 px) only as far as Q1 needs, and not below 160 px. Leave the player control bar and the other pages alone. If Q1 still cannot be met after Q2 and Q3, stop and ask with the measured numbers.
- Q4 F37: document the P31 behaviors and the Q2 wrapping in `specs/ui-layout-guide.md`.
- Q5 F38: wrap the six strings with `translate("config_editor", …)`. zh:
  - "Input prefix" → "输入前缀"
  - "The field name already works as a prefix. Add shorter prefixes, such as wpn." → "字段名本身即可作为前缀。可添加更短的前缀，例如 wpn。"
  - "Source value" → "源值"
  - "Target field" → "目标字段"
  - "Target value" → "目标值"
  - "A source value fills another field when it is empty; explicit values take priority." → "目标字段为空时，由源值填入；明确填写的值优先。"

  Mark any other new string `unfinished` and list it under Follow-ups.

## Steps
- [x] S1 Library filter wrapping (Q2). — check: a Dark offscreen test that, at a library width below the one-line width, all filter rows are on two lines on Home, Browse and Review Queue, the list's top y is the same on all three, and the divider x is unchanged across those tabs. At a wide window the rows stay on one line. Also run the existing splitter and filter-width tests (`library_splitter_stays_in_place_across_pages`, `library_minimum_tracks_hidden_captured_filter`, filter label tests) in Dark only.
- [x] S2 Content and window minimum (Q1, Q3). — check: a test asserting the Full window minimum width ≤ 1000 in en and zh_CN, and `test_player_controls_at_minimum_window` in both languages, now at the new minimum.
- [x] S3 Games Fields strings (Q5). — check: a Dark offscreen zh_CN check of the Fields tab headers and hints, by test or `widget.grab()` probe, and the `.ts` diff.
- [x] S4 Guide (Q4). — check: diff review.
- [x] S5 Captures: rerun `.scratch/2026-12-17-app-audit/capture.py`, changing only the output path to `.scratch/2026-12-17-app-audit/p32/`, with the narrow size at the new Full minimum (expected 1000×700) for en and zh_CN. Write `p32/notes.txt`. — check: the narrow Full captures are 1000 px wide, and every Full page shows no clipping.

## Acceptance checks
- [x] S1–S5 checks pass; record the final minimum widths per language.
- [x] Owner: DFSorter Dev narrowed to 1000 px in Full, in English and Chinese. Accepted 2026-12-18.

## Out of scope
- Light captures, Lite layout, F5, F26, F29, F30, F31, and any other wording.

## Execution notes

Baseline: `8ff96bf`, 2026-12-18. The only commit since `0719404` adds P32. The tree was clean. The planner's offscreen `measure.py` reported window/library/content widths `1215/595/596` (en) and `1143/533/586` (zh_CN) on this machine. The existing splitter, hidden Captured width and minimum-window player checks passed (7 cases). The player fixture reported Full widths `1189` and `1127`; unlike the audit probe, it does not call `style_application`.

- S1: `5a7d844`, narrow/wide filter layout, splitter positions, hidden Captured width and filter labels → 9 passed.
- S2: `52b17c4`, `test_player_controls_at_minimum_window` → 2 passed at fixture Full minima of 937 px (en) and 909 px (zh_CN). The styled, YaHei-registered planner probe reported 955 px (en) and 923 px (zh_CN), with 335 px and 313 px library minima respectively. Q1 was met after S1, so Q3 required zero reduction to the Browse folder field.
- S3: `df551ad`, reviewed the six new `.ts` messages and ran the Dark zh_CN Fields probe → all four headers and both hints matched Q5.
- S4: `f4c2ea7`, `02e7664`, guide diff review → verified against `Window.update_review_navigation`, the Editing reflow, the playback slider bounds and the library layouts.

Final code checks at `df551ad` (run from `f4c2ea7` with the guide changes):

- `uv run --no-sync pytest -q -s tests/test_interface_mode.py tests/test_lite_browse.py::test_filter_labels_and_defaults tests/test_ui.py::test_filter_button_labels_follow_selected_options -k 'library_splitter_stays_in_place_across_pages or library_minimum_tracks_hidden_captured_filter or library_filters_wrap_together or filter_labels_and_defaults or filter_button_labels_follow_selected_options or player_controls_at_minimum_window'` → 11 passed, 36 deselected.
- The `test_ui.py` fixture in that command defaulted to Light. Repeated that one case with `PYTHONPATH` pointing to `.scratch/2026-12-18-032-full-width` and `uv run --no-sync pytest -q -p p32_dark tests/test_ui.py::test_filter_button_labels_follow_selected_options` at `67bbebf` → 1 passed in Dark. The other ten cases used Dark fixtures.
- `uv run --no-sync ruff check src/dfsorter/clip_library.py src/dfsorter/ui.py src/dfsorter/config_editor.py tests/test_interface_mode.py` → all checks passed.
- `uv run --no-sync python .scratch/2026-12-18-f36-width/measure.py` with `QT_QPA_PLATFORM=offscreen` and `AUDIT_LANG=en` / `zh_CN` → Full window/library/content `955/335/596` px (en) and `923/313/586` px (zh_CN).
- `uv run --no-sync python .scratch/2026-12-18-032-full-width/fields.py` with `QT_QPA_PLATFORM=offscreen` → verified four translated headers and two hints in Dark zh_CN.
- S5: `uv run --no-sync python .scratch/2026-12-17-app-audit/capture-p32.py` with `QT_QPA_PLATFORM=offscreen` and `AUDIT_LANG=en` / `zh_CN`, then `uv run --no-sync python .scratch/2026-12-18-032-full-width/contact_sheets.py` → 12 Full narrow captures at 1000×700. Visual review found no clipped controls on the six Full pages in either language. Wide filter rows stayed on one line. The original script's offscreen libmpv error `-16` still appears, with a fixture frame composited over the video surface.

Evidence: `.scratch/2026-12-17-app-audit/p32/notes.txt`, `p32/full-*-narrow-*.png`, `.scratch/2026-12-18-032-full-width/fields-dark-zh_CN.png` and `fields-links-dark-zh_CN.png`.

Follow-ups: Games Fields displays the existing schema tokens `enum` and `freeform` in the Type selector. Localizing their display independently of the stored values is separate from the six approved Q5 strings. No new unfinished strings.

Blocked: None. The owner's DFSorter Dev check is pending.

Summary: Full shares one filter wrap point and a stable divider across Home, Browse and Review Queue. The default wide split gives the filters room for one line. The styled Full minima reached 955 px in English and 923 px in Chinese with the existing 240 px Browse folder field. The guide covers the wrap and P31's Editing and Lite behavior. All six approved Games Fields strings are translated.

## Review

### R1 — 2026-12-18
Verdict: pass
Reviewed: 8ff96bf..c65bb44
Checks run:
- The targeted tests (11 passed, plus the Dark rerun of the filter-label case), scoped Ruff, `measure.py` (Full minimum 955 px en and 923 px zh_CN; library 335 and 313 px), and the Fields probe: accepted from Execution notes.
- Diff review:
  - `LibraryFilterLayout` wraps all filter sets at one shared point, taken from the widest single-line page row. Rows go Clips and Games first, then Projects, Captured and the actions, so the list top is the same on every page.
  - The Full default split uses `max(420, single_line_width)`. Before P32, the old 577 px minimum already clamped 420 up to that width, so wide windows open as before.
  - The Browse folder field is unchanged at 240 px; Q3 needed no reduction.
  - The six Q5 strings are wrapped with the approved zh.
  (reviewer)
- Captures `p32/full-en-narrow-3-review-queue.png` and `p32/full-zh_CN-narrow-2-browse.png` at 1000×700: the filters are on two lines, the list starts at y ≈ 198 on both pages, and nothing is clipped. A 4× crop of the checked "Review Queue" tab is identical narrow and wide (reviewer).
Findings:
- **R1-A** [note] The executor's follow-up, localizing the `enum`/`freeform` Type display labels, is recorded as F39.
Owner check left: DFSorter Dev narrowed to 1000 px in Full, in English and Chinese.

