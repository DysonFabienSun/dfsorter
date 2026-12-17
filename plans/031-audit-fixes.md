# P31 — Audit fixes: library scroll, untranslated text, narrow layout, Lite filters
<!-- File plans/031-audit-fixes.md; ID P31. IDs: DFDesign standards/ids.md. -->

Status: ready
Base: fe77b63
Created: 2026-12-17 · Approved: 2026-12-17

> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal
Fix the problems found by the 2026-12-17 app audit (owner: "Merge the recommendation with F32. Remove the projects filter in Lite."). After this plan:
- the Review Queue library is never scrolled past its content;
- Chinese shows no leftover English;
- the 1000×700 minimum window keeps the volume slider and the Editing tip usable;
- Lite has no Projects filter.

## Context
- Audit captures: Full and Lite, en and zh_CN, Dark, 1400×950 and 1000×700, in `.scratch/2026-12-17-app-audit/raw/`. The capture script `.scratch/2026-12-17-app-audit/capture.py` runs one language per process (`AUDIT_LANG=en|zh_CN`, offscreen, `QT_QPA_FONTDIR=C:/Windows/Fonts`). It registers Microsoft YaHei; keep that for zh captures.
- A1: `full-en-wide-3-review-queue.png` and `full-zh_CN-wide-3-review-queue.png` (reached from Browse). The library shows only its last row (`VAL_03`, the Browse selection) at the top, with empty space below. The scrollbar handle is at the bottom. Likely cause, not verified: a scroll offset or range kept from Browse's taller thumbnail rows, applied to the compact rows (see the scroll-restore code around `clip_library.py:205`). The narrow capture of the same page looks normal.
- A2: `ui.py:1365` sets the Editing tab count to the literal `"N/A"` when no review is running; it shows as "编辑 N/A" in zh.
- A3: `config_editor.py:1011` `Rows(["Accepted game alias"], …)` and `:1080` `Rows(["Value", "Aliases"], …)`: the column headers are not wrapped.
- A4 = F32: `mpv_backend.py:229` sends `f"Playback failed (libmpv error {data.error})"` unwrapped.
- A5: `playback.py:410–419`. The volume slider has `setMaximumWidth(100)` and no minimum. At 1000 px it shrinks to its handle on Full Browse and Export (zh) and on Lite Browse (en).
- A6: the Editing tip (`tips.py` `TipWidget`, placed in `editing.py`) is elided at 1000 px: "Press I to set the In point and O to set the O…".
- A7: the zh Home capture-folder footer leaves "目。" alone on the last line at 1000 px.
- A8: `browse_share.py` `ShareBarSummary` draws the "No title" placeholder in `mono_font()`. That font is meant for real file names.
- A9: `game_identity_pane.py` `GAME_SOURCES["config"]` shows "Fields" (zh "字段") as a game's Source and on every Games list row. "Fields" names a tab, not where a game comes from.
- A10: `clip_library.py` builds `(clips, games, projects)` filter buttons for the shared and Browse libraries in both modes. Lite has no projects, so it shows "Projects (0)".
- A11: `uv run ruff check src tests` reports only I001 in `src/dfsorter/file_ops.py`.

## Decisions
- Q1 A1: find the cause first with a failing test, then fix it at the cause. Restoring or clamping the scroll range after the rows change height is acceptable; hiding the symptom on a single page is not. Every library page reached from Browse must show rows from the top of its viewport down.
- Q2 A2: when no review is running, the Editing count shows an em dash "—" in both languages. The accessible description becomes the translated "No review in progress" (zh "无进行中的审阅").
- Q3 A3 and A4: wrap the strings for translation. zh: "Accepted game alias" → "可接受的游戏别名"; "Value" → "值"; "Aliases" → "别名"; "Playback failed (libmpv error %1)" → "播放失败（libmpv 错误 %1）". Use a `%1` argument rather than an f-string so the translation keeps the number.
- Q4 A5: give the volume slider a minimum width of 56 px and keep the maximum at 100. Nothing else in the player controls row may clip at 1000×700, in Full Browse, Editing and Export and in Lite Browse, in both languages. If the row cannot fit, stop and ask.
- Q5 A6: the decision is made by width only, never per tip. When the longest tip does not fit beside the field chips, the tip moves to its own full-width line above the chips row and wraps if needed. At widths where the longest tip fits, nothing changes. Hiding text behind a tooltip does not count as a fix.
- Q6 A7: the zh text of that footer's second sentence becomes "未关联片段是不再跟踪的文件夹中保留的片库条目。" (glossary: catalog entry → 片库条目). The English stays.
- Q7 A8: draw the "No title" placeholder in the widget's normal UI font, in a muted color. A real file name keeps `mono_font()`.
- Q8 A9: rename the `config` game source from "Fields" to "Config file" (zh "配置文件"), on the identity pane and the Games list rows. The "Fields" tab title stays.
- Q9 A10: Lite shows no Projects filter on any library (Home, Browse). Its filtering behaves as if all projects are selected. Full is unchanged. `update_minimum_width` in `clip_library.py` must count only the buttons that are shown, so Lite's library minimum may shrink.
- Q10 A11: apply the ruff import-order fix to `file_ops.py` only.
- Q11 Translations go in `i18n/dfsorter_zh_CN.ts` using the exact zh strings above. Mark any other new string you add `unfinished` and list it under Follow-ups for the planner to translate.

## Steps
- [ ] S1 A1 Review Queue scroll. Write a Dark offscreen test that selects a clip on Browse, switches to Review Queue (and Home), and asserts that the library's first visible row starts at the viewport top and that the scrollbar maximum matches the row count. It must fail first. Then fix it (Q1). — check: the new test plus the existing library scroll and restore tests (grep `verticalScrollBar` in `tests/`).
- [ ] S2 A2, A3, A4, A8, A9 text and labels (Q2, Q3, Q7, Q8, Q11). — check: the targeted tests that cover the Editing nav count, the Games editor tables, the share summary and the identity pane (grep the identifiers), run in Dark only.
- [ ] S3 A10 Lite filters (Q9). — check: the Lite library filter and minimum-width tests in `tests/test_lite_browse.py` and `tests/test_interface_mode.py`, plus a new assertion that Lite has no project filter button.
- [ ] S4 A5 and A6 narrow layout (Q4, Q5). — check: a Dark offscreen test at 1000×700 that asserts the volume slider is at least 56 px wide on Full Browse, Editing and Export and on Lite Browse, and that the Editing tip label's text is not elided. Run it in both en and zh_CN.
- [ ] S5 A7 and A11 (Q6, Q10). — check: `uv run ruff check src tests` is clean; diff review of the `.ts` entry.
- [ ] S6 Recapture. Rerun `.scratch/2026-12-17-app-audit/capture.py` for en and zh_CN into `.scratch/2026-12-17-app-audit/p31/`, adjusting the output path only. Write `p31/notes.txt`, naming the capture that shows each item A1–A10 fixed. — check: every item is named.

## Acceptance checks
- [ ] S1–S5 checks pass.
- [ ] S6 captures show A1–A10 fixed.
- [ ] Owner: a restart of DFSorter Dev in English and Chinese, at a narrow window.

## Out of scope
- F5, F26, F29, F30, F31, F34 and F35, the P27 R1-C theme-switch timing, Light captures, and any other wording changes.

## Execution notes

## Review
