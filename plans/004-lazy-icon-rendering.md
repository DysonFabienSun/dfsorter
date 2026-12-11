# P4 — Render toolbar icons on demand
<!-- File plans/004-lazy-icon-rendering.md; ID P4. IDs: DFDesign standards/ids.md. -->

Status: review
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
- [x] S1 Baseline: in `.scratch/2026-12-11-004/`, write `render_count.py`. It builds `Window()` offscreen (copy the setup from `launch.pyw`: `site.addsitedir` for `.venv`, `src` on `sys.path`, the PySide6 plugin path, `QApplication`, `prepare_*`), counts `QSvgRenderer.render` calls during `Window()` by wrapping the class attribute, and prints the count and `Window()` wall time (median of 3 runs). Record both under Execution notes. No commit. — check: the count is about 786
- [x] S2 Extract `_render_icon_pixmap` from the body of `icon()` with no behaviour change. Add `tests/test_icons.py` with an eager-reference helper that builds a `QIcon` exactly as the current `icon()` does, using `_render_icon_pixmap`. — check: `uv run pytest tests/test_icons.py tests/test_ui.py -k "tip_uses_widget_dpr or tip_icon_retains_punctuation" -q` passes
- [x] S3 Add `LazySvgIconEngine` and make `icon()` return `QIcon(LazySvgIconEngine(...))` per Q1–Q5. Extend `tests/test_icons.py`: for icons `play`, `settings`, `triangle-alert`, `undo-2`, `grip-vertical`, with argument sets (default; explicit colour; `fill=True`; `y_offset=-2`; `right_padding=4`; `dpr=1.25`), for every mode in Normal/Active/Disabled/Selected × Off/On, and requested sizes 12, 16, 24, 32 at device pixel ratios 1.0, 1.25 and 2.0: the lazy `icon().pixmap(QSize(s, s), ratio, mode, state).toImage()` equals the eager reference's image, and `availableSizes(mode, state)` lists are equal. Add one test that creating `icon("settings")` and requesting only the Normal/Off pixmap calls `_render_icon_pixmap` exactly once per scale (3 calls; monkeypatch the module function). — check: `uv run pytest tests/test_icons.py -q` passes
- [x] S4 Run the existing pixel and size tests from Context, with Dark-mode parametrizations only where a test is theme-parametrized. — check: `uv run pytest tests/test_ui.py -q -k "tip_uses_widget_dpr or tip_icon_retains_punctuation or history_controls_availability or settings_cog_preserves_actions or (heading_icons and dark)"` passes
- [x] S5 Re-run `.scratch/2026-12-11-004/render_count.py` and record the count and `Window()` time beside the baseline. — check: render count ≤ 250 (was ~786); `Window()` median is lower than baseline (expected about 0.1–0.15 s lower; timing is informational)

## Acceptance checks
- [x] `uv run pytest tests/test_icons.py -q` → all pass (pixel equality of lazy vs eager across modes, states, sizes and ratios; single-pair render count)
- [ ] `uv run pytest tests/test_ui.py -q -k "tip_uses_widget_dpr or tip_icon_retains_punctuation or history_controls_availability or settings_cog_preserves_actions or (heading_icons and dark)"` → all pass
- [x] `.scratch/2026-12-11-004/render_count.py` → `QSvgRenderer.render` calls during `Window()` ≤ 250, against a recorded baseline of about 786
- [x] `uv run ruff check src/dfsorter/widgets.py tests/test_icons.py` → clean
- [x] Main window, Home page, Dark theme, then toggled to Light and back: navigation strip icons (undo, redo, output jobs, theme, settings), hover state on the settings cog, and disabled undo/redo look identical to Base. Capture before/after screenshots under `.scratch/2026-12-11-004/` and compare them by pixel diff (rubric: unchanged from Base; `specs/ui-layout-guide.md` icon rules)

## Out of scope
- Building hidden pages on demand, deferring imports, font-database or Qt start-up costs (measured; see Q6).
- Changing icon artwork, sizes, tints or the supersampling factor.
- Frozen or local builds and the dev icon (P5).

## Execution notes

Baseline at `e6c0f9e` (2026-12-11). The application code matches `390dacc`. The working tree was clean at the start. An unrelated untracked P5 plan appeared during the baseline and was left alone.

- S1: `uv run --no-sync python -u .scratch/2026-12-11-004/render_count.py before` recorded 768 renders in each of three offscreen constructions (0.386, 0.353, 0.357 s, median 0.357 s) using isolated shipped configs and Dark mode. The harness bypasses the Windows close hook as in `tests/conftest.py`.
- Baseline UI selection: `uv run pytest tests/test_ui.py -q -k "tip_uses_widget_dpr or tip_icon_retains_punctuation or history_controls_availability or settings_cog_preserves_actions or (heading_icons and dark)"` yielded 6 passed, 2 failed, 369 deselected. `test_facelift_heading_icons_share_title_centerline[dark]` measured 3.5 px against a maximum of 2 px and failed identically in isolation. `test_history_controls_availability` saw the previous Dark tint in the combined run and passed in isolation.
- Baseline Selected mode on PySide6 6.11.2 returned an empty `availableSizes(Selected, Off)` list. Its settings pixmap differed from Normal at DPR 1, 1.25 and 2. To satisfy pixel equality while using the Normal pair as the source, render that pair and delegate the original Selected request so Qt applies the same fallback.

**Evidence**

`.scratch/2026-12-11-004/{before,after}{,-125,-200}-{dark,light,dark-return}-{rest,settings-hover}.png`. The screenshot harness clears focus to suppress a blinking text caret and verifies disabled Undo and Redo. For the recaptured baseline it loaded the original `widgets.py` from `390dacc` (verified blob `6c3288d502c22a8818aa32524e22bf85d4320e46`). The diff log is `.scratch/2026-12-11-004/screenshot-diff.txt`.

**Coordinator decision**

Proceed with the two UI acceptance exceptions if the Dark heading centerline remains at 3.5 px and the history test passes alone. For Selected, render the Normal pair and delegate with Selected to preserve Qt's selected pixels and empty size list (approved Q4 deviation in favor of Q2).

- S2 (`2c74529`): `uv run pytest tests/test_icons.py tests/test_ui.py -k "tip_uses_widget_dpr or tip_icon_retains_punctuation" -q` → 4 passed, 373 deselected.
- S3 and final icon acceptance (`6f27f58`): `uv run pytest tests/test_icons.py -q` → 31 passed. The reference matrix compares pixels, DPR and available sizes across all specified inputs. The Normal/Off probe records exactly three renders and no additional renders on repeat.
- S4 and final UI acceptance (`6f27f58`): `uv run pytest tests/test_ui.py -q -k "tip_uses_widget_dpr or tip_icon_retains_punctuation or history_controls_availability or settings_cog_preserves_actions or (heading_icons and dark)"` → 6 passed, 2 failed, 369 deselected, matching baseline. The Dark heading centerline remains 3.5 px. The combined history test still sees stale Dark tint (`#bec6cd` vs `#4f5b66`); `uv run pytest tests/test_ui.py::test_history_controls_availability -q` → 1 passed in isolation. The all-pass checkbox remains open under the approved exceptions.
- S5 and final construction acceptance (`6f27f58`): `uv run --no-sync python -u .scratch/2026-12-11-004/render_count.py after` → 20 renders on all three runs (baseline 768), with a 0.235 s median (0.274, 0.233, 0.235 s) against 0.357 s baseline.
- Final lint (`6f27f58`): `uv run ruff check src/dfsorter/widgets.py tests/test_icons.py` → all checks passed.
- Final visual comparison (`6f27f58`): `uv run --no-sync python .scratch/2026-12-11-004/compare_screenshots.py` → 0 differing pixels in each of 18 full-window pairs. Settings hover changed pixels relative to rest at every scale and theme state. Covered Home in Dark, Light and Dark after toggling back, at 100%, 125% and 200%.

**Follow-ups**

- Investigate the pre-existing 3.5 px painted Dark heading centerline offset against the 2 px test limit.
- Isolate theme-dependent icon cache state across windows in the test setup so the combined history tint test is independent of test order.

**Blocked** — None.

**Summary**

The shared icon engine renders a mode/state pair only on demand and snapshots theme tints at creation. Selected renders the Normal source pair while Qt handles Selected fallback, as approved. The visual and render-count checks passed, and the existing UI checks reproduced exactly the approved baseline exceptions.

### Response to R1 — 2026-12-11

- R1-A [must] fixed in `5aae674`. The clone transfers native ownership through Shiboken with the GIL held. Copies retain rendered pairs and pass `addPixmap` and `addFile` to the internal pixmap engine. The subprocess test covers copy, detach, mutation, cache clear, continued rendering, and collection of all 40 cloned Python wrappers.
- Reviewer probes at `5aae674`: with `$env:QT_QPA_PLATFORM='offscreen'`, `uv run --no-sync python .scratch/2026-12-11-004-review/clone_probe.py shared` exited 0 (previously `0xC0000374`). `uv run --no-sync python -X faulthandler .scratch/2026-12-11-004-review/clone_lifetime.py` exited 0 with 400 of 400 checks (previously aborted in `addPixmap`).
- `uv run pytest tests/test_icons.py -q` → 32 passed. `uv run ruff check src/dfsorter/widgets.py tests/test_icons.py` → all checks passed. Verified the ownership path on Windows with PySide6 6.11.2.
- The S4 command again reported 6 passed, 2 failed, and 369 deselected. The Dark heading offset stayed at 3.5 px and the same stale tint appeared in the combined history test. `uv run pytest tests/test_ui.py::test_history_controls_availability -q` → 1 passed.
- `uv run --no-sync python -u .scratch/2026-12-11-004/render_count.py after` → 20 renders in each run, median 0.256 s against the 0.357 s baseline. Re-captured after screenshots at 100%, 125%, and 200%. `uv run --no-sync python .scratch/2026-12-11-004/compare_screenshots.py` → 0 changed pixels in all 18 pairs, logged in `.scratch/2026-12-11-004-review/r1a-screenshot-diff.txt`.

## Review

### R1 — 2026-12-11
Verdict: fix needed
Reviewed: 390dacc..b69442c
Checks run:
- `uv run pytest tests/test_icons.py -q` → 31 passed, accepted from Execution notes at 6f27f58 (only plan-file changes since)
- `uv run pytest tests/test_ui.py -q -k "tip_uses_widget_dpr or tip_icon_retains_punctuation or history_controls_availability or settings_cog_preserves_actions or (heading_icons and dark)"` → 6 passed, 2 failed, matching baseline; approved exceptions, accepted from Execution notes at 6f27f58
- `render_count.py after` → 20 renders (baseline 768), `Window()` median 0.235 s (0.357 s), accepted from Execution notes at 6f27f58
- `compare_screenshots.py` → 0 differing pixels in 18 full-window pairs, accepted from Execution notes at 6f27f58
- `uv run ruff check src/dfsorter/widgets.py tests/test_icons.py` → clean, accepted from Execution notes at 6f27f58
- Diff review against Q1–Q5 (run by the reviewer): matches. Tints are resolved at `icon()` time, the cache and `refresh_icons()` are unchanged, and the Selected handling follows the approved deviation. No scratch was committed and no tests were weakened.
- `QT_QPA_PLATFORM=offscreen uv run --no-sync python .scratch/2026-12-11-004-review/clone_probe.py shared` (run by the reviewer) → prints "shared detach ok", then the process exits with 0xC0000374 (heap corruption). The `eager`, `clone`, `noshare` and `copyuse` cases exit 0.
- `uv run --no-sync python -X faulthandler .scratch/2026-12-11-004-review/clone_lifetime.py` (run by the reviewer) → `Fatal Python error: Aborted` at the detaching `addPixmap` call, within the 200-cycle loop
- `rg "\.(addPixmap|addFile|setIsMask|swap)\(|QIcon\(icon\(" src/dfsorter` (run by the reviewer) → no app code detaches an icon returned by `icon()` today (the two hits at `widgets.py:604–605` build a new `QIcon()`), so the crash is latent

Findings:
- **R1-A** [must] `src/dfsorter/widgets.py` `LazySvgIconEngine.clone`: detaching a shared lazy icon (copying the `QIcon`, then `addPixmap`, `addFile`, `setIsMask` and so on, which makes Qt call `clone()`) corrupts the heap. Qt takes ownership of and deletes the cloned engine, while the Python wrapper still owns it and frees it again. Before P4, the same calls on an `icon()` result were safe, so this breaks the Constraint "`icon()` keeps … behaviour for callers". Expected: ownership of the engine returned by `clone()` passes to C++ cleanly, for example via `shiboken6` ownership transfer or by keeping the Python wrapper alive so that only Qt frees it. Add a regression test to `tests/test_icons.py` that runs the copy-detach-use-collect sequence in a subprocess and asserts exit code 0, so heap corruption fails the test instead of passing silently.
- **R1-B** [note] Executor follow-ups → Ideas: the pre-existing 3.5 px Dark heading centerline offset (`test_facelift_heading_icons_share_title_centerline[dark]`), and the order-dependent stale Dark tint in `test_history_controls_availability` during combined runs.
- **R1-C** [note] DFDesign `standards/patterns.md` row "On-demand Lucide icons with the licence kept": add that `icon()` returns a lazy `QIconEngine` (`LazySvgIconEngine`), which renders each mode/state on first request. Owner's call.

### R2 — 2026-12-11
Verdict: pass
Reviewed: 390dacc..fb38e2e
Checks run:
- `uv run pytest tests/test_icons.py -q` → 32 passed (run by the reviewer at fb38e2e; the diff touched tests)
- `QT_QPA_PLATFORM=offscreen uv run --no-sync python .scratch/2026-12-11-004-review/clone_probe.py shared` → "shared detach ok", exit 0 (run by the reviewer)
- `uv run --no-sync python -X faulthandler .scratch/2026-12-11-004-review/clone_lifetime.py` → 400 of 400 clone/detach cycles ok, exit 0 (run by the reviewer)
- `uv run ruff check src/dfsorter/widgets.py tests/test_icons.py` → all checks passed (run by the reviewer)
- 20 startup renders, 18 pixel-identical screenshot pairs, and the UI selection at 6 passed / 2 failed (approved baseline exceptions; history test passes alone) → accepted from Execution notes at 5aae674
- Diff review of 5aae674 (run by the reviewer): `clone()` copies the rendered state and releases Python ownership through Shiboken's exported `Object::releaseOwnership`. `addPixmap` and `addFile` overrides keep copy mutations working. The subprocess regression test asserts exit 0 and that cloned wrappers are freed. No other changes.
Earlier findings:
- R1-A [must] fixed (5aae674), verified by the clone probe, the lifetime probe and `tests/test_icons.py::test_icon_copies_detach_and_release_their_engines`
- R1-B [note] recorded as Ideas F8 and F9
- R1-C [note] still the owner's call
Findings:
- **R2-A** [note] `src/dfsorter/widgets.py` `_shiboken_release_ownership`: the fix resolves a C++ symbol by its mangled name (MSVC `?releaseOwnership@Object@Shiboken@@YAXPEAUSbkObject@@@Z` in `shiboken6.abi3.dll`), because PySide exposes no Python API for this transfer. It runs only when an icon is detached, which no app code does today. A Shiboken change that renames or re-mangles the symbol would surface only there; `tests/test_icons.py` catches it in dev runs. P5's frozen build loads Shiboken from `_internal/`: a one-off run of the clone probe against the frozen interpreter environment would confirm the lookup there. Follow-up for P5 or later.
