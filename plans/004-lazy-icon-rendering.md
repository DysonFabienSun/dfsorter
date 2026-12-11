# P4 — Render toolbar icons on demand
<!-- File plans/004-lazy-icon-rendering.md; ID P4. IDs: DFDesign standards/ids.md. -->

Status: ready
Base: 390dacc
Created: 2026-12-11 · Approved: 2026-12-11

> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal
DFSorter opens faster, and switching theme is quicker, because each icon is drawn only in the states and sizes the screen actually shows, instead of in every state and every scale up front. Icons look exactly as they do today.

## Context
- `src/dfsorter/widgets.py` `icon(name, color=None, fill=False, size=24, y_offset=0, right_padding=0, dpr=None)` is wrapped in `@lru_cache(maxsize=128)`. For every call it eagerly renders 6 mode/state pairs (Normal/Active/Disabled × Off/On, each with its own tint) × 3 scales (1, 2, 3, or only `dpr` when given). Each render parses the SVG again with a new `QSvgRenderer`, draws it at 3× supersampling, smooth-scales it down and adds it with `QIcon.addPixmap`.
- Measured at Base (`cProfile` of `Window()`, warm, owner's machine): 45 distinct `icon()` calls → **786 `QSvgRenderer.render` calls, ~0.17 s** of a ~1.4 s `Window()`. Full launch from the Start menu shortcut is ~1.7 s warm. The profile is in the 2026-12-11 session scratchpad and is not needed to execute this plan.
- Callers: 23 `icon(` call sites in `src/dfsorter/`. `set_icon()` and `tool()` set button icons. `refresh_icons(root)` calls `icon.cache_clear()` and re-sets every button with an `iconName` property (used by theme switching). Several sites call `icon(...).pixmap(w, h)` directly: `activities.py:134`, `editing.py:1290`, `field_presentation.py:48`, `folder_preview_dialog.py:78`, `ranges.py:58`, `share_controller.py:144`, `ui.py:594`, `widgets.py:197` (heading icons), `widgets.py:531` (`success_check_icon`). `TipWidget` passes `dpr=`.
- Tests that read icon pixels or sizes (keep passing unchanged): `tests/test_ui.py::test_editing_tip_uses_widget_dpr_for_both_icons` (asserts `icon(..., size=12, dpr=1.25).availableSizes() == [QSize(15, 15)]`), `test_small_tip_icon_retains_punctuation`, `test_history_controls_availability` (Normal vs Disabled tint), `test_settings_cog_preserves_actions_without_menu_bar` (painted icon height after theme switch), `test_heading_icons_are_unbacked_centered_and_unclipped`, `test_facelift_heading_icons_share_title_centerline`.
- Pattern: DFDesign `standards/patterns.md` → "On-demand Lucide icons with the licence kept" (this `icon()` helper). AGENTS.md "Icon Assets" requires runtime loading to stay on demand through `icon()`.

## Decisions
- Q1 Approach: keep the `icon()` signature, its `lru_cache` and `refresh_icons()`. Return `QIcon(LazySvgIconEngine(...))`, a `QIconEngine` subclass that renders a mode/state pair (all of that pair's scales) only when Qt first asks for it, into a private `QIcon`, and delegates to that `QIcon` from then on (owner: P4 planning, 2026-12-11). Delegating keeps Qt's own pixmap-selection and fallback rules, so callers and tests see the same results.
- Q2 Output must be pixel-identical to today: same tints per mode/state, same 3× supersample and smooth scale, same scale set (1, 2, 3, or only `dpr`), same `fill`, `y_offset` and `right_padding` handling. Move the existing per-pixmap rendering into one module-level helper `_render_icon_pixmap(source, tint, fill, size, y_offset, right_padding, scale) -> QPixmap`, used by the engine and by the regression test's eager reference. Any visual change is a bug.
- Q3 Tints are resolved when `icon()` is called (as today), not at render time. Theme switching keeps working through `refresh_icons()` → `icon.cache_clear()`. A stale cached icon must not silently change colour later.
- Q4 Mode/state handling: the six pairs above are the table. A request for `QIcon.Mode.Selected` renders and uses the Normal pair of the same state (today `Selected` has no pixmaps and Qt falls back to Normal). Always render a pair before delegating, so the private `QIcon` never synthesises its own greyed Disabled pixmap.
- Q5 Engine methods: `pixmap`, `scaledPixmap`, `paint`, `actualSize`, `availableSizes` (renders the requested pair first, then delegates), `clone` (a new engine with the same arguments), `key` (`"dfsorter-lazy-svg"`). Read the SVG source bytes once per engine.
- Q6 Scope is icons only. Deferring the hidden pages (Config, Browse, Export ≈ 0.15 s, but 233 test references and ~100 code references depend on them existing from construction) and deferring the update-checker imports (≈ 30 ms) were measured and dropped as not worth the risk.

## Constraints
- No visual change in any theme, at 100 %, 125 % or 200 % display scaling.
- `icon()` keeps its signature, cache and behaviour for callers. Existing tests pass unmodified.
- Icons stay loaded on demand from `resources/icons` through `icon()`. No new assets.
- No new dependencies.

## Steps
- [ ] S1 Baseline: in `.scratch/2026-12-11-004/`, write `render_count.py`. It builds `Window()` offscreen (copy the setup from `launch.pyw`: `site.addsitedir` for `.venv`, `src` on `sys.path`, the PySide6 plugin path, `QApplication`, `prepare_*`), counts `QSvgRenderer.render` calls during `Window()` by wrapping the class attribute, and prints the count and `Window()` wall time (median of 3 runs). Record both under Execution notes. No commit. — check: the count is about 786
- [ ] S2 Extract `_render_icon_pixmap` from the body of `icon()` with no behaviour change. Add `tests/test_icons.py` with an eager-reference helper that builds a `QIcon` exactly as the current `icon()` does, using `_render_icon_pixmap`. — check: `uv run pytest tests/test_icons.py tests/test_ui.py -k "tip_uses_widget_dpr or tip_icon_retains_punctuation" -q` passes
- [ ] S3 Add `LazySvgIconEngine` and make `icon()` return `QIcon(LazySvgIconEngine(...))` per Q1–Q5. Extend `tests/test_icons.py`: for icons `play`, `settings`, `triangle-alert`, `undo-2`, `grip-vertical`, with argument sets (default; explicit colour; `fill=True`; `y_offset=-2`; `right_padding=4`; `dpr=1.25`), for every mode in Normal/Active/Disabled/Selected × Off/On, and requested sizes 12, 16, 24, 32 at device pixel ratios 1.0, 1.25 and 2.0: the lazy `icon().pixmap(QSize(s, s), ratio, mode, state).toImage()` equals the eager reference's image, and `availableSizes(mode, state)` lists are equal. Add one test that creating `icon("settings")` and requesting only the Normal/Off pixmap calls `_render_icon_pixmap` exactly once per scale (3 calls; monkeypatch the module function). — check: `uv run pytest tests/test_icons.py -q` passes
- [ ] S4 Run the existing pixel and size tests from Context, with Dark-mode parametrizations only where a test is theme-parametrized. — check: `uv run pytest tests/test_ui.py -q -k "tip_uses_widget_dpr or tip_icon_retains_punctuation or history_controls_availability or settings_cog_preserves_actions or (heading_icons and dark)"` passes
- [ ] S5 Re-run `.scratch/2026-12-11-004/render_count.py` and record the count and `Window()` time beside the baseline. — check: render count ≤ 250 (was ~786); `Window()` median is lower than baseline (expected about 0.1–0.15 s lower; timing is informational)

## Acceptance checks
- [ ] `uv run pytest tests/test_icons.py -q` → all pass (pixel equality of lazy vs eager across modes, states, sizes and ratios; single-pair render count)
- [ ] `uv run pytest tests/test_ui.py -q -k "tip_uses_widget_dpr or tip_icon_retains_punctuation or history_controls_availability or settings_cog_preserves_actions or (heading_icons and dark)"` → all pass
- [ ] `.scratch/2026-12-11-004/render_count.py` → `QSvgRenderer.render` calls during `Window()` ≤ 250, against a recorded baseline of about 786
- [ ] `uv run ruff check src/dfsorter/widgets.py tests/test_icons.py` → clean
- [ ] Main window, Home page, Dark theme, then toggled to Light and back: navigation strip icons (undo, redo, output jobs, theme, settings), hover state on the settings cog, and disabled undo/redo look identical to Base. Capture before/after screenshots under `.scratch/2026-12-11-004/` and compare them by pixel diff (rubric: unchanged from Base; `specs/ui-layout-guide.md` icon rules)

## Out of scope
- Building hidden pages on demand, deferring imports, font-database or Qt start-up costs (measured; see Q6).
- Changing icon artwork, sizes, tints or the supersampling factor.
- Frozen or local builds and the dev icon (P5).

## Execution notes

## Review
