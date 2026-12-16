# P21 — Review Queue: rename Session and link it to Editing in the Full nav

Status: ready
Base: de19d59
Created: 2026-12-16 · Updated: 2026-12-16 · Approved: 2026-12-16

> **Executor:** read this whole file and `AGENTS.md` first (especially `## Localization`). The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. **S3 belongs to the coordinator (Claude):** after S2, report with `worker_done` and stop. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal
In Full mode, the Session page becomes **Review Queue** (审阅队列). In the top nav, it and Editing read as one workflow: a chevron between them, and Review Queue's underline showing queue progress. Sentences use the shorter "review" wording. Lite is unaffected (it has no Session page).

## Context
Verified at `276a468`; P20 R1 fixes landed since (re-check line numbers).
- **Nav:** `ui.py:132` `FULL_PAGES = ("Home", "Browse", "Session", "Editing", "Export", "Config")`; labels at `ui.py:343–348` (`translate("ui", "Session")`); strip titles at `ui.py:679–685` ("No active session"). Editing is already disabled without an active session.
- **Wording:** about 62 wrapped strings mention Session/session (`session_page`, `session_queue`, `session_games`, `editing`, `ui`, `clip_library`, `unavailable_dialog`, `folder_controller`, `catalogue` messages); 37 zh translations contain 批次; about 105 lines in `specs/` and `README.md`; about 175 test assertions quote "Session" text.
- **Progress:** Editing already shows `{processed}/{total}` for the session (`editing.py`, "processed/total (rejected)"); Session Games table has a Processed column.
- **Design board:** `.scratch/2026-12-16-021-review-nav/review-nav-3/board.html` (owner picks Q61b, Q63a).

## Decisions
- Q58 Name: **Review Queue** / **审阅队列** for the page tab and its headings (owner: Q58a).
- Q60 Sentences use the shorter "review" form; the full name only on the tab and headings (owner: Q60a). Examples, not exhaustive: "No active session" → "No review in progress" / 没有进行中的审阅; "Create session ({count})" → "Start review ({count})" / 开始审阅 ({count}); "End session" → "End review" / 结束审阅; "End this session? …" → "End this review? …"; "Remove from Session" → "Remove from review" / 从审阅中移除; "This session · {count} clips" → "This review · {count} clips"; "Session clips" (Editing pane) → "Review queue" / 审阅队列; "Session complete — press Shift+Enter again to end the Session." → "Review complete — press Shift+Enter again to end the review."; "In session" (Games table) → "In review" / 审阅中. Catalog/unavailable dialogs that count "{in_session} in the current session" → "in the current review".
- Q61 Nav pattern (owner: Q61b, board round 3):
  - Order unchanged: Home · Browse · Review Queue › Editing · Export · Games (zh: 主页 · 浏览 · 审阅队列 › 编辑 · 导出 · 游戏). Normal tab spacing on both sides of the separator.
  - **Review Queue underline:** open tab → the normal full cyan selection underline (as every tab). Not open and no queue → a grey rail. Not open and a queue active → a progress rail: grey track with a quieter-teal fill proportional to processed/total (full when finished). The fill colour is a new theme token, distinct from the selection cyan.
  - **Count next to Editing:** `{processed}/{total}` in the small muted count style (cyan when Editing is open). With no queue: a grey **N/A** in both languages, next to the dimmed Editing tab.
  - **Tooltip on Review Queue:** "{processed} of {total} reviewed" while a queue is active; none otherwise. Disabled Editing keeps a tooltip "Create a review queue first".
  - Same text size and weight as the other tabs; Dark and Light themes both use theme tokens.
- Q62 Count shown in the nav (owner: Q62a).
- Q63 Separator: a static chevron `›` in the muted text colour, dimmed with Editing while no queue exists (owner: Q63a).
- Q68 Scope of the rename: visible text only (English source strings, zh translations, README, README.zh-CN, specs prose). Code identifiers, panel keys (`"Session"` in `FULL_PAGES`), settings keys, database fields and file names keep "session". Tests asserting visible text change with it.

## Constraints
- English and zh behavior otherwise unchanged; Lite unchanged.
- No new dependency. Reuse theme tokens and the existing nav tab widget; the underline states and count belong in the shared nav code, not page-local styling.
- New/changed English sources get empty zh translations; the coordinator fills them in S3.

## Steps
- [ ] S1 Rename visible text per Q58/Q60/Q68 across `src/dfsorter`, `README.md` and `specs/`; update the tests that assert the old text; regenerate `i18n/dfsorter_zh_CN.ts` with `pyside6-lupdate -no-obsolete` (changed sources become empty). List every old → new English string in Execution notes. — check: `rg -n "[Ss]ession" src/dfsorter --glob '*.py'` shows only identifiers, keys and non-UI text (list exceptions); touched tests pass (Dark, narrow selection).
- [ ] S2 Nav per Q61–Q63: separator, Review Queue underline states, count / N/A, tooltips, progress token in both themes. — check: a unit test that the underline state and count follow no queue / active / finished / Review Queue open; Dark captures of the nav in the six board states (no queue on Home and on Review Queue; reviewing 30% on Editing, on Review Queue, on Home; finished on Editing) in English, compared with the board. **Then report with `worker_done` and stop.**
- [ ] S3 *(coordinator)* Translate the new/changed sources; update `README.zh-CN.md`; replace 批次 with 审阅队列 / 审阅 in AGENTS.md's glossary. — check: `pyside6-lrelease` → 0 unfinished; `rg 批次 i18n README.zh-CN.md AGENTS.md` → none.
- [ ] S4 zh-CN and Light check: the six nav states in zh-CN Dark and English Light; the Review Queue page and Editing headers in zh-CN at 1400×950 and minimum width. — check: captures under `.scratch/2026-12-16-021-review-nav/`; `uv run pytest tests/test_i18n.py tests/test_interface_mode.py` pass.

## Acceptance checks
- [ ] Full nav, English Dark: "Home · Browse · Review Queue › Editing · Export · Games"; states match the round 3 board (Q61b) including N/A with no queue.
- [ ] Same in zh-CN: 审阅队列 › 编辑, N/A, 0 unfinished translations, no 批次 left.
- [ ] Page and dialogs use "review" sentences per Q60; no visible "Session" remains in Full (`rg` check plus a capture pass).
- [ ] Lite looks and reads as before.
- [ ] Focused tests and i18n/interface tests pass.

## Out of scope
- Moving or merging the pages; changing what a queue is or how it is created.
- Internal renames (code, keys, database).

## Execution notes
