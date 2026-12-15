# P18 — Queue-first Session pane

Status: review
Base: d91ef7f
Created: 2026-12-15 · Approved: 2026-12-15

> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal
With no active Session, the Session pane is built around the pending queue. The queue is drawn as a vertical stack in library order: merged game runs with counts and date spans, and a draggable First N cut line. Under the stack, a "This session" summary shows exactly which games and dates the scope will take. One readable games table replaces both the old game-bar legend and the Library overview. Game colours are clearly distinct. A capture-period filter (7 days … All time) narrows the queue itself, so recent clips can be treated first.

## Context
Verified at Base `d91ef7f`.

- **Mockup and rubric:** `.scratch/2026-12-15-session-pane-redesign/board.html`, option A (git-ignored, so copy it into this plan's scratch folder if it was pruned). Its Games-table period dropdown is superseded by Q6: the period moves to the filter row.
- **`src/dfsorter/session_page.py` (356 lines), `SessionPage`:**
  - `build()` creates three things:
    - a scrolling Library overview: `sessionOverviewScroll` / `sessionOverview`, with heading, description, segmented period buttons `window.overview_period_buttons`, `window.overview_rows`, `overview_empty` and `overview_undated`;
    - a fixed `sessionSetup` group containing `window.session_setup_states`, a `QStackedWidget` whose pages are the active Session (`SessionProgressBar`, verdict label, End session) and Create;
    - the Create page: `SessionGameBar`, a rich-text `session_game_legend`, scope buttons `window.session_choices`, `window.session_count` (QSpinBox, default 50) and Create Session.
  - Methods: `update_session_game_bar`, `set_overview_period`, `refresh_library_overview`, `add_overview_row`, `choose_session_mode`, `update_session_scope_outline`, `update_session_scope_label`, `create_session`.
- **`src/dfsorter/widgets.py` (1,875 lines):** `SessionGameBar` (≈660–708) draws one equal sliver per pending clip; `draw_session_cursor` draws the chat-bubble label. `VerdictBar` is used by the overview rows and repainted by `ui.py:729`.
- **`src/dfsorter/theme.py:300`, `game_color(game)`:** hashes the name to a hue with the fixed saturation and value of `game_segment_base`, so hues collide. Its only callers are `session_page.py:40` and `widgets.py:692`.
- **`src/dfsorter/overview.py`:**
  - `PERIOD_DAYS`, `capture_datetime` (media `created`, then filesystem ctime);
  - `library_overview(clips, media_info, period, …)` → `(total, rows, undated, unavailable, sizes)`. It covers all retained clips, regardless of library filters.
- **`src/dfsorter/clip_library.py:372`, `filtered_clips(clips, panel)`:** builds the Home/Session list and therefore the queue: search, Session exclusions, availability, then Clips/Games/Projects from `window.shared_filter_buttons` (Home and Session share one row; Browse has its own), then sorts by capture time (`window.library_newest`). The filter row is built at ≈775–800. `FilterMenuButton` (`ui_menus.py:106`) is multi-select only.
- **`window.page_strips["Session"]`:** a `PanelHeader` (`ui.py:556`). It has `.label` (used for Active / No active session) and a right-side `.summary`, already used by Home (`folder_controller.py:626`).
- **Spec:** `specs/dfsorter-specs-clean.md` §12, around lines 659–696: overview paragraphs, the "informational, does not change Session library filters" sentence, and the game bar and scope-indicator paragraphs. `specs/ui-layout-guide.md` Session section, ≈462–505.
- **Tests:** `tests/test_ui.py` has 40 references to `session_game_bar`, `session_game_legend`, `overview_*`, `SessionGameBar`, `add_overview_row` and `game_color`. `tests/test_overview.py` has 6 references to `library_overview`.
- **Lite mode** has no Session page and is unaffected.

## Decisions
- Q1 Layout: vertical stack (owner: Q1a). Top of the stack = next clip out, matching the library list beside it. The pane's height gives room for run labels.
- Q2 Library overview: merged into one games table (owner: Q2a). The separate overview block, its heading/description and its segmented period buttons are removed.
- Q3 Game colours: a fixed 7-colour palette, assigned by rank of all-time retained clip count across the whole catalogue (ties: case-folded name). Rank is unaffected by period or filters, so colours don't jump. The rest are "Other" grey; Uncategorized is a dark hatch (owner: Q3a, board default). Tokens are added to both themes in `theme.py`:

  | token | Dark | Light |
  |---|---|---|
  | `game_palette_1` | `#E37BA8` | `#C2457F` |
  | `game_palette_2` | `#9C82E6` | `#6F55C9` |
  | `game_palette_3` | `#E2A64E` | `#B87814` |
  | `game_palette_4` | `#5E8FE8` | `#3565C4` |
  | `game_palette_5` | `#A9C35B` | `#6E8A1F` |
  | `game_palette_6` | `#D58C5C` | `#B05E2B` |
  | `game_palette_7` | `#C7B08A` | `#8C7650` |
  | `game_other` | `#56616E` | `#A3ABB3` |
  | `game_uncategorized` | `#3A434E` | `#C9D0D6` |
  | `game_uncategorized_hatch` | `#2C343D` | `#DDE2E6` |

  The hatch is 45° stripes, 3 px each. `game_segment_base` is removed when nothing uses it. The Lite Slate palette needs no entries, because Lite has no Session.
- Q4 Period filter: kept, and it must narrow what gets treated first (owner, chat 2026-12-15).
- Q5 Selected scope: cyan `session_scope_outline` ticks (4 px wide, 2 px tall minimum) just right of the stack at each selected pending clip's position, with game colours kept. **Selected (count)** label at the last tick. No tint and no cut line (owner: Q5a, board default).
- Q6 Period as a library filter (owner: Q4b a). A **Captured** single-choice menu button is added as the fourth button in the shared filter row, after Projects.
  - **Text:** `Captured: All time` / `Captured: 7 days` …; options are `PERIOD_DAYS` in order.
  - **Styling:** shared filter-button styling and `CheckMenu` checks, with exactly one option checked.
  - **Effect:** in `filtered_clips(…, "Session")` it filters the library list, the queue, the scopes (Selected, First N, All, so `create_session` uses the visible list as today) and the games table.
  - **Window:** the cutoff is now minus N days, inclusive. Under a finite period, clips without a usable capture date are excluded.
  - **Disclosure:** one muted line under the games table, reusing today's `overview_undated` wording and missing/unreachable count.
- Q7 Period persistence: resets to All time on every launch. Keeps its value across page switches within a run (owner).
- Q8 Games table follows the period: Processed, GB and every count are restricted to the period (owner). The table still covers all retained catalogue clips in the period, independent of search and the Clips/Games/Projects filters (as `library_overview` does today). Otherwise Keep/Discard would vanish under the default `Clips: pending` filter.
- Q9 Home: the Captured button is shown and applied only on Session; Home hides it and ignores it. (owner: Q9a, accepted with go) Showing it on Home would filter Home's list too, which nobody asked for.
- Q10 Queue model: a pure function in a new module `src/dfsorter/session_queue.py`, so it can be tested without Qt.
  - **Input:** ordered pending clips in library order, each with `game` and `captured`.
  - **Runs:** consecutive clips of the same game form a run.
  - **Mixed groups:** runs shorter than 4 clips are grouped with adjacent short runs into one *Mixed* group. A group keeps its sub-runs for painting.
  - **Merging:** a Mixed group holding a single game merges into a neighbouring run of that game, if there is one.
  - **Output per segment:** start index, count, game (or mixed sub-runs), first and last capture date (None when undated).
- Q11 Stack widget: new `SessionQueueStack` in `src/dfsorter/session_queue.py`, not `widgets.py` (already 1,875 lines). It replaces `SessionGameBar` and the legend.
  - **Bar:** a 44 px wide column. Height is linear in clip count (no fisheye). It stretches to fill the free height, with a minimum of 160 px. A 1 px `surface_panel` gap sits between segments. Mixed groups paint each sub-run at its own height (≥ 1 px).
  - **Labels:** right of the bar, vertically centred on their segment, shown only when the segment is ≥ 13 px tall.
    - Left: **name** (13 px semibold primary) ` · count` (secondary).
    - Right-aligned: `Mon YYYY – Mon YYYY` (12 px muted), shortened to one month when both match, omitted when undated.
    - Mixed label: `Mixed · K games · count`.
  - **First N:**
    - Tint: `session_scope_outline` at ≈6 % alpha from the top to the cut, with a 2 px cyan left edge.
    - Cut line: a 2 px cyan line across the stack and labels.
    - Cut chip: a chip at its right end, styled like `draw_session_cursor`'s bubble, reading `First N (count)`.
  - **All:** the tint covers the whole stack, and the chip at the bottom reads `All (count)`.
  - **Dragging:** dragging the line or chip (cursor `SizeVerCursor`) switches the mode to First N and sets `session_count` live. Clicking anywhere on the bar does the same at that position. The value is clamped to 1…pending count.
  - **Tooltip:** a segment's tooltip gives the full game name, count and exact first/last capture dates. A Mixed group lists its games with counts.
  - **Empty results:** a neutral bar and `No pending clips in the library results.`
  - **Accessibility:** accessible name `N pending clips in queue, M in scope`.
- Q12 "This session" summary, below the stack:
  - **Heading row:** `This session · N clips` (14 px semibold), with the date span `D Mon YYYY → D Mon YYYY` right-aligned, muted.
  - **Composition bar:** a 10 px bar of the scoped clips by game, ordered by count descending.
  - **Chips:** a chip row with the top 4 games, then `+K more` with their summed count, and the full list in the tooltip.
  - **Empty scope:** `No pending clips in this scope.`
- Q13 Scope row: `Scope` label, then Selected / First N / All (N), the N spin box and **Create session (N)**, right-aligned on one row. The visible text "Choose pending clips from the library to create a session." is dropped; that hint moves into the stack's empty state.
- Q14 Games table, below a divider. **Games** heading (14 px semibold).
  - **Columns:** Game (colour swatch + name, elided with tooltip) · In session · Pending · Processed (90 × 6 px Keep/Discard bar on a pending-grey track) · % · GB.
  - **Rows:** sorted by In session desc, then Pending desc, then total desc, Uncategorized last. Rows with 0 in session are muted.
  - **Truncation:** at most 5 rows, then `+K more games`, which toggles the full list (scrolling inside the table area when needed) and becomes `Show fewer`. The toggle resets on launch.
  - **Total row:** `All games` with totals. In session is cyan semibold.
  - **Numbers:** GB uses `storage_gb` precision. Hidden rows have zero clips in the period.
  - **No clips in the period:** `No available clips captured in this period.`
- Q15 Active Session: the Session strip keeps **Active session**. The existing active block (progress bar, verdicts, End session) replaces the stack, summary and scope row. The games table stays below it, and its In session column counts the active Session's clips.
- Q16 Session strip summary (`page_strips["Session"].summary`) with no active Session: `N pending · oldest first` / `newest first`. With an active Session it is empty.

## Constraints
- Session creation semantics are unchanged: frozen ordered IDs, pending only, Selected ignores decided clips, a replacement still asks for confirmation.
- The Browse filter row, Home behaviour, Lite mode and Editing are unchanged.
- No new persistence keys. `data/settings.yaml` stays untouched.
- Painting must stay cheap: compute segments once per library refresh, not per paint. Capture dates come from `window.capture_datetime`, which is already used for sorting.
- Follow `specs/ui-layout-guide.md` tokens: no local font sizes outside `font()` / theme roles. Dark is the primary check theme; Light must also render legibly.

## Steps
- [x] S1 Palette: add the Q3 tokens; replace `game_color` with a rank-based mapping built from `catalogue.clips()` and refreshed on catalogue change; paint Uncategorized hatched in the current game bar. — check: new `tests/test_session_queue.py::test_palette_rank_stable` (7 colours by all-time count, Other beyond, unchanged when filtered) passes.
- [x] S2 Captured filter (Q6, Q7, Q9): single-choice menu button in the shared row, visible on Session only; applied in `filtered_clips` for Session; drives `library_overview`'s period; remove the segmented period buttons. — check: test that 7 days narrows the Session list and the `All (N)` count, excludes undated clips, leaves Home unchanged, and resets to All time in a new window.
- [x] S3 Queue model (Q10) in `session_queue.py`. — check: `uv run pytest tests/test_session_queue.py -k segments` (runs, Mixed grouping, single-game merge, undated spans).
- [x] S4 `SessionQueueStack` (Q5, Q11) replaces `SessionGameBar` and the legend; scope wiring is kept in `update_session_scope_outline`. — check: tests for the cut position at N, drag/click setting First N and the spin box, All covering the stack, Selected ticks; a Dark offscreen grab.
- [x] S5 "This session" summary and the one-line scope row (Q12, Q13, Q16). — check: test of summary counts, chips with `+K more`, date span, `Create session (N)` text for each mode.
- [x] S6 Games table (Q8, Q14, Q15) replaces the overview rows; disclosure line; active-Session layout. — check: tests of row order, truncation and toggle, the total row, the In session column for the scope and for an active Session, the period effect.
- [x] S7 Remove dead code (`SessionGameBar`, `add_overview_row`, the overview widgets, and `VerdictBar` plus its `ui.py:729` loop if unused); update the affected `test_ui.py` cases to the new widgets. — check: the selected Session/overview cases in `tests/test_ui.py` and `tests/test_overview.py` pass (Dark only).
- [x] S8 Spec sync: rewrite the §12 overview, game bar and scope-indicator paragraphs and add the Captured filter (fix the "informational" sentence); rewrite the layout guide's Session section. — check: diff review.

## Acceptance checks
- [x] `uv run pytest tests/test_session_queue.py` → all pass.
- [x] `uv run pytest tests/test_overview.py` → all pass.
- [x] `uv run pytest tests/test_ui.py -k "session and not light"` → all pass.
- [x] Session, no active Session, Dark, 1400×950, the owner's library or a fixture with ≥ 15 games and ≥ 250 pending clips: layout matches mockup option A (stack, summary, scope row, games table). No two of the 7 palette colours are confusable. The table shows 5 rows + `+K more games`. Nothing overlaps or is clipped. Capture under `.scratch/2026-12-15-018-session-queue/`.
- [x] Same screen: dragging the cut line updates N, the summary, In session and `Create session (N)` together; Selected shows ticks with game colours intact; All tints the whole stack.
- [x] Captured: 7 days narrows the left list, queue, summary and table together. The undated/missing disclosure appears when relevant. Restarting shows All time.
- [x] Active Session, Dark: progress block plus games table; the In session column reflects the Session.
- [x] Light theme, same screen: legible, with the palette from the Light column; one capture.

## Out of scope
- A per-game colour override on the Games page (Q3b); record it as a follow-up if wanted.
- Date markers on the stack (Q4b c), a fisheye/zoom scale, reordering the queue by dragging.
- The Browse and Home filter rows; Lite mode; localization (P14 picks up the new strings).
- Changing how a Session is created or frozen.

## Execution notes

Baseline: `4d980441202c99aac22936c7bd2b2b682d745de7`, 2026-12-15. Clean worktree. Only the plan and its index differ from Base. `uv run pytest tests/test_overview.py tests/test_ui.py -k 'overview or inactive_session_game_bar or session_all_scope_count'` → 13 passed, 1 failed. The old pinned-setup layout places active progress at y=9 instead of the asserted y>10. S6 replaces that layout and S7 replaces the check.

- S1: `36c9865`. Palette rank check passed.
- S2: `8063d34`. Captured filter and rolling boundary checks passed (2 tests).
- S3: `1b0b033`. Queue segment checks passed (2 tests).
- S4: `cc25dfd`. Dark stack test passed, including drag, click, Selected pixels and offscreen grab.
- S5: `be22404`. The summary test passed for counts, composition chips, date span and Create session labels.
- S6: `fa37f81`. The Games table test passed for sort, truncation, totals, active membership and period.
- S7: `a158c3e`. 17 focused checks passed. The old 8 px toolbar expectation also failed at the baseline commit (x=22 vs x=18). The updated check asserts the existing shared 12 px inset and Captured visibility on Session and Browse.
- S8: `22dacf4`. Reviewed the specification and layout guide diff. `git diff --check` passed.
- QA: `57e37ee`. Dragging by the chip preserves the cut position on grab. Capture dates remain clear of the chip.

**Final checks** at `57e37ee`

- `uv run pytest tests/test_session_queue.py` → 3 passed in 0.22 s.
- `uv run pytest tests/test_overview.py` → 9 passed in 0.29 s.
- `uv run pytest tests/test_ui.py -k "session and not light"` → 51 passed, 351 deselected in 78.25 s.
- `uv run python .scratch/2026-12-15-018-session-queue/capture.py` → 7 screenshots and all fixture assertions passed. The visual comparison against option A confirmed the stack, scope controls, readable labels and table order in Dark and Light.
- The Dark Browse filter smoke check ran at `22dacf4`. `uv run pytest tests/test_lite_browse.py::test_filter_labels_and_defaults` → 2 passed in 1.61 s.

**Evidence** — `.scratch/2026-12-15-018-session-queue/`

- `session-dark-first-50.png` and `session-light-first-50.png` show the option A layout at 1400×950. The fixture has 282 pending clips, 19 named games plus Uncategorized and seven distinct ranked colours. The table shows five rows and **+15 more games**. The two themes use their specified palettes.
- `session-dark-first-85.png` shows the cut dragged from 50 to 85, with the same count in the summary, All games row and Create session button. `session-dark-selected.png` shows four ticks and unchanged game fills. `session-dark-all.png` shows the full-stack tint.
- `session-dark-captured-7-days.png` shows the library and queue reduced from 282 to 26, with matching scope and table counts and both exclusions disclosed. Reopening the fixture reset Captured to All time.
- `session-dark-active.png` shows the progress block and nine frozen clips counted in the Games table.

Follow-ups: None.

Blocked: None.

**Summary** — The inactive Session pane now puts the pending queue first, with a draggable scope cut, live scope summary and one Games table beneath. The Captured menu drives the Session list and the table's rolling period. The Games table counts active membership within its available clips for the selected period. Verification used a generated catalogue fixture and offscreen Qt captures.

### Response to R1 — 2026-12-15

- R1-A [must] fixed in `cabb9ab`. Regular runs, merged runs and Mixed groups use the earliest and latest dated clips, regardless of sort order. Regression checks reproduced the missing dates before the fix. `uv run pytest tests/test_session_queue.py tests/test_ui.py::test_session_queue_matches_pending_library_order` passed all 5 cases.
- The refreshed Dark capture shows **Oct 2024 – Feb 2025** on the first run. Evidence is in `.scratch/2026-12-15-018-session-queue/r1-a/session-dark-first-50.png`.
- R1-B [should] fixed in `d578313` at the owner's request after R2. Scope chips use secondary names and semibold primary counts, including the overflow chip. `uv run pytest tests/test_ui.py::test_session_scope_summary_reflects_each_mode` passed.
- R1-C [note] fixed in `d578313` at the owner's request after R2. Both toggle labels start at the Games swatch column. `uv run pytest tests/test_ui.py::test_session_games_table_tracks_scope_period_and_active_session` passed.
- Reviewed the refreshed 1400×950 Dark captures `.scratch/2026-12-15-018-session-queue/r1-bc/session-dark-selected.png` and `.scratch/2026-12-15-018-session-queue/r1-bc/session-dark-all-expanded.png` for both chip styles and toggle states.

## Review
### R1 — 2026-12-15
Verdict: fix needed
Reviewed: d91ef7f..921a79e
Checks run:
- `uv run pytest tests/test_session_queue.py` → 3 passed; `tests/test_overview.py` → 9 passed; `tests/test_ui.py -k "session and not light"` → 51 passed. All accepted from Execution notes at 57e37ee; 921a79e changes only the plan file.
- `uv run pytest tests/test_lite_browse.py::test_filter_labels_and_defaults` → 2 passed, accepted from Execution notes at 22dacf4. No later Browse filter changes.
- Read the seven captures in `.scratch/2026-12-15-018-session-queue/` against mockup option A (run by the reviewer). Matches: layout, ranked palette in Dark and Light, cut line and tint, Selected ticks, All tint, Captured 7 days narrowing the list/queue/summary/table, disclosure line, the Session-only Captured button.
- Read the diff of `session_queue.py`, `session_games.py`, `session_page.py`, `clip_library.py`, `ui_menus.py`, `theme.py` and `editing.py` (run by the reviewer). `editing.py` only swaps two calls to the new API, so it is in scope.
Findings:
- **R1-A** [must] `src/dfsorter/session_queue.py:57`: `queue_segments` takes `dates[0]` / `dates[-1]` as a run's first and last capture dates, so a run that starts or ends with an undated clip loses that end of its label. `session-dark-first-50.png` shows "VALORANT · 63 · Feb 2025" for a run whose dated clips start in Oct 2024 (the summary above the scope row says 6 Oct 2024). Oldest-first sorting puts undated clips at the head of the queue, so the owner's library will hit this on the very first run. Expected: first/last = the earliest and latest *dated* clips in the run (or group). None only when every clip in it is undated. Add a `test_session_queue.py` case.
- **R1-B** [should] `src/dfsorter/session_page.py:163`: scope chips render `f"{name} {count}"` in one style, so "Helldivers 2 1" reads as one name (see `session-dark-selected.png`). The mockup sets the count apart in semibold primary text. Expected: name in secondary, count in semibold primary, as Q12/the mockup intend.
- **R1-C** [note] The `+15 more games` toggle row starts about 10 px right of the game-name column (`session-dark-first-50.png`). Align it with the swatch column if touched again.

### R2 — 2026-12-15
Verdict: pass
Reviewed: 921a79e..0c5401e
Checks run:
- `uv run pytest tests/test_session_queue.py -q` → 4 passed (run by the reviewer at 0c5401e; the diff touches this file).
- `uv run pytest tests/test_ui.py::test_session_queue_matches_pending_library_order` → passed, accepted from the Response to R1 at cabb9ab.
- Read `.scratch/2026-12-15-018-session-queue/r1-a/session-dark-first-50.png` (run by the reviewer). The first run reads "VALORANT · 63 · Oct 2024 – Feb 2025", consistent with the summary's 6 Oct 2024 start.
Earlier findings:
- R1-A [must] fixed (cabb9ab). `_dated_bounds` takes the earliest and latest dated clips for runs, merged runs and Mixed groups. The modified merge test still asserts the merge and adds an undated tail. The new test covers undated heads, Mixed groups and all-undated runs.
- R1-B [should] open, awaiting the owner's call.
- R1-C [note] open; goes to Ideas if not addressed.
Findings: none.

### R3 — 2026-12-15
Verdict: pass
Reviewed: 47f8f94..fa773dd
Checks run:
- Read the diff of `session_page.py`, `session_games.py`, `theme.py` and `test_ui.py` at d578313 (run by the reviewer).
- `uv run pytest tests/test_ui.py::test_session_scope_summary_reflects_each_mode` and `::test_session_games_table_tracks_scope_period_and_active_session` → passed, accepted from the Response to R2 at d578313.
- Read `.scratch/2026-12-15-018-session-queue/r1-bc/session-dark-selected.png` and `session-dark-all-expanded.png` (run by the reviewer).
Earlier findings:
- R1-B [should] fixed (d578313). Chips show the name in secondary text and the count in semibold primary ("Helldivers 2 **1**", "+16 more **70**"). The name elides around the count.
- R1-C [note] fixed (d578313). "+15 more games" and "Show fewer" start at the swatch column (x≈806).
Findings:
- **R3-A** [note] With the Games table expanded, its vertical scrollbar narrows the scrolling rows, but the header and All games rows keep their full width. The right-hand columns drift by a few px: GB reads 1358 in the rows, 1362 in the header and 1370 in the total (`session-dark-all-expanded.png`). The expansion also takes height from the stack, hiding some run labels. That is acceptable, but worth a look if the table is touched again.
