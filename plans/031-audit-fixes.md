# P31 — Audit fixes: library scroll, untranslated text, narrow layout, Lite filters
<!-- File plans/031-audit-fixes.md; ID P31. IDs: DFDesign standards/ids.md. -->

Status: done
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
- [x] S1 A1 Review Queue scroll. Write a Dark offscreen test that selects a clip on Browse, switches to Review Queue (and Home), and asserts that the library's first visible row starts at the viewport top and that the scrollbar maximum matches the row count. It must fail first. Then fix it (Q1). — check: the new test plus the existing library scroll and restore tests (grep `verticalScrollBar` in `tests/`).
- [x] S2 A2, A3, A4, A8, A9 text and labels (Q2, Q3, Q7, Q8, Q11). — check: the targeted tests that cover the Editing nav count, the Games editor tables, the share summary and the identity pane (grep the identifiers), run in Dark only.
- [x] S3 A10 Lite filters (Q9). — check: the Lite library filter and minimum-width tests in `tests/test_lite_browse.py` and `tests/test_interface_mode.py`, plus a new assertion that Lite has no project filter button.
- [x] S4 A5 and A6 narrow layout (Q4, Q5). — check: a Dark offscreen test at 1000×700 that asserts the volume slider is at least 56 px wide on Full Browse, Editing and Export and on Lite Browse, and that the Editing tip label's text is not elided. Run it in both en and zh_CN.
- [x] S5 A7 and A11 (Q6, Q10). — check: `uv run ruff check src tests` is clean; diff review of the `.ts` entry.
- [x] S6 Recapture. Rerun `.scratch/2026-12-17-app-audit/capture.py` for en and zh_CN into `.scratch/2026-12-17-app-audit/p31/`, adjusting the output path only. Write `p31/notes.txt`, naming the capture that shows each item A1–A10 fixed. — check: every item is named.

## Acceptance checks
- [x] S1–S5 checks pass.
- [x] S6 captures show A1–A10 fixed.
- [x] Owner: a restart of DFSorter Dev in English and Chinese, at a narrow window. Accepted 2026-12-18.

## Out of scope
- F5, F26, F29, F30, F31, F34 and F35, the P27 R1-C theme-switch timing, Light captures, and any other wording changes.

## Execution notes

Baseline: `de7398a`, 2026-12-17. Clean worktree. `uv run --offline pytest -q tests/test_ui.py -k 'atomic_return_restores_origin_scroll_position or library_rebuild_keeps_viewport or navigation_keeps_selection_and_viewport_per_clip_pane or replacement_session_rearms_first_editing_position'` → 4 passed, 402 deselected. `uv run --offline ruff check src tests` → one fixable I001 in `src/dfsorter/file_ops.py`.

- S1: `86c7bf7`. The new test failed on the unpatched code with maximum 360 for eight rows that fit (expected 0). First-entry positioning explicitly raised the scrollbar maximum above Qt's content extent. Removing that override lets Qt clamp to the natural range. The new test and existing shared-library scroll checks passed (12 passed, 395 deselected).
- S2: `c10fd33`. Dark Editing navigation, Games source and table, and Lite Share summary cases passed (9 passed). The Editing accessible-description translation is disambiguated from the existing Review Queue heading.
- S3: `79621e4`. Lite defaults, Home-to-Browse widening with and without project membership, and Lite/Full splitter and filter-width checks passed (11 passed). The width calculation receives only the controls constructed for the current mode.
- S4: `31f0132`. Dark offscreen narrow playback and tip checks in en and zh_CN plus existing tip, atomic notice and bitmap cases passed (11 passed). The control row uses a 56–100 px slider, a 4 px gap between groups and a time label whose initial width matches its playback format. Editing measures the longest configured tip and moves the tip above the field chips when needed. Long text wraps in that line.
- S5: `c34a0f1`. `uv run ruff check src tests` → all checks passed. The `.ts` diff changes only the approved Chinese footer sentence and preserves the English source.
- S6: `uv run --offline python .scratch/2026-12-17-app-audit/capture_p31.py` at `e2234be` with `QT_QPA_PLATFORM=offscreen`, `QT_QPA_FONTDIR=C:/Windows/Fonts`, and `AUDIT_LANG=en` and `zh_CN` → 18 captures per language, both runs completed. The script differs from `capture.py` by the output path only. `uv run --offline python .scratch/2026-12-17-app-audit/p31_probe.py` at `fd4b4d7` with the same Qt variables and `AUDIT_LANG=zh_CN` → six direct widget captures. Checked all 10 item entries in `notes.txt`, with 21 unique named captures present among 42 PNGs.

Final code checks at `e2234be`: `uv run --offline pytest -q --tb=short tests/test_ui.py tests/test_interface_mode.py tests/test_config_editor.py tests/test_lite_browse.py -k 'compact_library_does_not_scroll or atomic_return_restores_origin_scroll_position or clip_click_keeps_list_and_viewport or clip_list_positions_only_on_first_page_open or library_rebuild_keeps_viewport or navigation_keeps_selection_and_viewport_per_clip_pane or replacement_session_rearms_first_editing_position or title_casing_settings_refresh or full_review_navigation_tracks_queue_progress or games_page_identity_source_and_rename_dark or games_page_add_fields_from_learned_game_dark or identity_panes_align_in_dark or paste_multiline_inserts_rows or table_empty_double_click_adds_editable_row or share_bar_paints_folder_and_filename_on_one_baseline or share_bar_keeps_last_folder_segment_before_eliding_name or filter_labels_and_defaults or home_opens_clip_by_widening_browse_filters or library_splitter_stays_in_place_across_pages or library_minimum_tracks_hidden_captured_filter or player_controls_at_minimum_window or editing_bottom_size_setting_updates_row_without_rotating or editing_tips_rotate_on_pane_return_but_not_clip_change or atomic_notice_replaces_rotating_tip or tip_paint_preserves_bitmap_with_parent_offset or editing_tip_uses_widget_dpr_for_both_icons'` → 43 passed, 529 deselected. `uv run ruff check src tests` → all checks passed. The compiled Qt catalog probe verified the two separate translations for “No review in progress” and the Chinese libmpv failure with `-16` substituted.

After the footer-only correction at `fd4b4d7`, `uv run --offline pytest -q 'tests/test_interface_mode.py::test_player_controls_at_minimum_window[zh_CN]' --tb=short` → 1 passed, and `uv run ruff check src tests` → all checks passed. The first Chinese recapture still left “目。” at the Full minimum, so the final Chinese sentence starts on its own line. The supplemental capture verifies all three complete lines at 1127×700.

S6 clarification: The coordinator confirmed normal offscreen playback produces the libmpv failure for A4 and approved separate scratch `widget.grab()` probes for missing states.

Deviation (S4/Q4/Q5): The coordinator approved verifying Full at the actual minimum width per language and Lite at 1000×700. The original narrow audit PNGs are 1189×700 (en) and 1142×700 (zh_CN). Before the control-row update, a probe measured minimums of 1197 px (en) and 1183 px (zh_CN) with either slider minimum. The framework adds the library (577/530 px) and content (596/629 px) minimums and 24 px for margins and the splitter handle. The final regression fixture verifies Full at 1189×700 (en) and 1127×700 (zh_CN), and Lite at 1000×700 in both languages. The Full pane constraints were not reflowed.

Evidence: `.scratch/2026-12-17-app-audit/p31/notes.txt` maps A1–A10 to screenshots. `.scratch/2026-12-18-031-audit-fixes/minimum.py` measures the original Full window and panel minimums with both slider settings.

Follow-ups: Support a true 1000 px Full layout. Update the UI Layout Guide for the approved Editing count and tip behavior and the library filter documentation for Lite. Localize the existing “Input prefix” header and help text in Games Fields outside the approved A3 translations.

Blocked: None. The owner check to restart DFSorter Dev in English and Chinese at a narrow width remains pending.

Summary: Review Queue and Home scroll within their content. The approved strings use the intended Chinese text, the Lite Share placeholder uses the UI font, and Lite omits Projects filters. Narrow playback and Editing tips were checked in both languages at the approved widths. The evidence index includes the final Chinese Home footer capture.

## Review

### R1 — 2026-12-18
Verdict: pass
Reviewed: de7398a..6f5378a
Checks run:
- The targeted tests (43 passed), the zh_CN narrow rerun and Ruff: accepted from Execution notes; no code changed after them except the footer translation.
- Diff review of `clip_library.py`, `playback.py`, `ui.py`, `mpv_backend.py`, `config_editor.py`, `game_identity_pane.py`, `browse_share.py` and the `.ts` entries against Q1–Q11 (reviewer).
- Captures in `.scratch/2026-12-17-app-audit/p31/`:
  - `full-en-wide-3-review-queue.png`: the library fills from the top, with the `VAL_03` selection at the bottom.
  - `full-zh_CN-narrow-4-editing.png`: "播放失败（libmpv 错误 -16）" is shown, the full tip sits on its own line above the chips, and the slider is usable.
  - `lite-en-narrow-2-browse.png`: only the Clips and Games filters are shown, the slider is usable, and "No title" is in the UI font.
  (reviewer)
Findings:
- **R1-A** [note] Q6 deviation: the executor added a line break before the second zh footer sentence, so it always starts its own line. This is harmless at every width, and it is accepted.
- **R1-B** [note] The A1 fix removes the scrollbar-maximum override in the first-entry positioning, so a selection near the end of the list now stops at the natural end instead of sitting two-thirds down with empty space below. That is the intended behavior; the existing positioning tests still pass.
- **R1-C** [note] The executor's follow-ups go to Ideas: F36 is the Full minimum width (about 1189 px en and 1127 px zh_CN, from the library and content minimums), F37 is the guide updates, and F38 is the "Input prefix" text.
Owner check left: DFSorter Dev in English and Chinese at a narrow window.

