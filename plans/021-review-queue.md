# P21 — Review Queue: rename Session and link it to Editing in the Full nav

Status: review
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
- [x] S1 Rename visible text per Q58/Q60/Q68 across `src/dfsorter`, `README.md` and `specs/`; update the tests that assert the old text; regenerate `i18n/dfsorter_zh_CN.ts` with `pyside6-lupdate -no-obsolete` (changed sources become empty). List every old → new English string in Execution notes. — check: `rg -n "[Ss]ession" src/dfsorter --glob '*.py'` shows only identifiers, keys and non-UI text (list exceptions); touched tests pass (Dark, narrow selection).
- [x] S2 Nav per Q61–Q63: separator, Review Queue underline states, count / N/A, tooltips, progress token in both themes. — check: a unit test that the underline state and count follow no queue / active / finished / Review Queue open; Dark captures of the nav in the six board states (no queue on Home and on Review Queue; reviewing 30% on Editing, on Review Queue, on Home; finished on Editing) in English, compared with the board. **Then report with `worker_done` and stop.**
- [x] S3 *(coordinator)* Translate the new/changed sources; update `README.zh-CN.md`; replace 批次 with 审阅队列 / 审阅 in AGENTS.md's glossary. — check: `pyside6-lrelease` → 0 unfinished; `rg 批次 i18n README.zh-CN.md AGENTS.md` → none.
- [x] S4 zh-CN and Light check: the six nav states in zh-CN Dark and English Light; the Review Queue page and Editing headers in zh-CN at 1400×950 and minimum width. — check: captures under `.scratch/2026-12-16-021-review-nav/`; `uv run pytest tests/test_i18n.py tests/test_interface_mode.py` pass.

## Acceptance checks
- [x] Full nav, English Dark: "Home · Browse · Review Queue › Editing · Export · Games"; states match the round 3 board (Q61b) including N/A with no queue.
- [ ] Same in zh-CN: 审阅队列 › 编辑, N/A, 0 unfinished translations, no 批次 left.
- [x] Page and dialogs use "review" sentences per Q60; no visible "Session" remains in Full (`rg` check plus a capture pass).
- [ ] Lite looks and reads as before.
- [ ] Focused tests and i18n/interface tests pass.

## Out of scope
- Moving or merging the pages; changing what a queue is or how it is created.
- Internal renames (code, keys, database).

## Execution notes
Baseline: `0208917`, 2026-12-16. Worktree clean; one commit after plan Base (`de19d59`) added P21 and accepted P20. The existing Full navigation and setup-scope tests passed (2 Dark cases), with the old Session label and no nav progress rail, count or separator.

- S1 (`643bf40`). Nine targeted Dark cases passed: setup-scope summary, setup and active headings, Editing header, both review-advance assertions, Full and Lite navigation/settings, and the zh catalog smoke test. The toast and mainline help use review wording. Running lupdate with both merge heuristics disabled produced 35 empty replacements among 1,173 sources. The app-source inventory leaves only identifiers, Qt translation contexts, keys/SQL, panel or data-role names, and three non-UI docstrings (activities, overview and project workspace). Scoped diff check passed. Ruff reported three pre-existing test import findings (test_ui twice and test_interface_mode once); touched app source and test_i18n lint clean.


- S2. The Dark progress test checks painted rail pixels, count and tooltip text, enabled and selected states, live verdict changes and ending a review. It passed alongside the Full and Lite navigation/settings and active Review Queue layout cases (4 passed). Scoped app Ruff and diff checks passed. Lupdate produced 1,175 sources with 37 empty replacements or additions across S1–S2. XML comparison verified the existing translations were preserved. S2 source additions are `{processed} of {total} reviewed` and `Create a review queue first`.
- Evidence. `.scratch/2026-12-16-021-review-nav/s2-en-dark/nav-states.png` and the six individual nav captures were compared with the round 3 board, option b and the chevron. The no-queue, 30% and finished rails and counts matched the board states using the app's existing tab geometry and palette. The 1400×950 Full captures show the Review Queue setup and active headings and the Editing queue header. Offscreen Editing reported a libmpv playback error, so those captures verify the header and nav only.
- Follow-ups. S3 translation and zh documentation are with the coordinator. S4 covers zh-CN Dark, English Light and minimum-width headings. Three pre-existing test import lint findings remain.
- Blocked. None for S1–S2.
#### S1 changed English sources

Long help entries show the changed lines.
`browse`

- `Permanently delete this video?\n{path}\n\nBypasses the Recycle Bin and cannot be undone. Catalog records and project/session references remain as unavailable.` → `Permanently delete this video?\n{path}\n\nBypasses the Recycle Bin and cannot be undone. Catalog records and references from projects and reviews remain as unavailable.`

`catalogue`

- `Clip is not in the active Session` → `Clip is not in the current review`
- `Clips from disabled capture folders cannot be added to a Session` → `Clips from disabled capture folders cannot be added to a review`
- `End or explicitly replace the existing session` → `End or explicitly replace the existing review`
- `Only pending clips can be added to a Session` → `Only pending clips can be added to a review`
- `Session needs a nonempty unique list of existing clips` → `A review requires at least one existing clip and no duplicates`

`deletion_dialog`

- `All discarded clips known to the library, including disabled or removed capture folders. Current filters do not apply. Only original video files are deleted; catalog records, project/session references and sidecars remain.\nPermanent deletion bypasses the Recycle Bin and cannot be undone.` → `All discarded clips known to the library, including disabled or removed capture folders. Current filters do not apply. Only original video files are deleted; catalog records, project and review references and sidecars remain.\nPermanent deletion bypasses the Recycle Bin and cannot be undone.`

`editing`

- `Active session` → `Review Queue`
- `Added to review destination — end of session.` → `Added to review destination — end of review.`
- `No active session` → `No review in progress`
- `No pending clips ahead in this session.` → `No pending clips ahead in this review.`
- `No pending clips ahead — earlier Session clips remain pending.` → `No pending clips ahead — earlier clips in this review remain pending.`
- `↑ / ↓: Previous / next session clip\nShift+Enter again after Session complete: End Session and open Session` → `↑ / ↓: Previous / next clip in the review\nShift+Enter again after review completion: End the review and open Review Queue`
- `Remove from Session` → `Remove from review`
- `Remove the current clip from the Session` → `Remove the current clip from the review`
- `Session clip counts` → `Review clip counts`
- `Session clips` → `Review queue`
- `Session complete — press Shift+Enter again to end the Session.` → `Review complete — press Shift+Enter again to end the review.`
- `Shift+Enter saves and returns in single-clip Editing, or applies the verdict and advances in session Editing. The command bar must be empty.` → `Shift+Enter saves and returns in single-clip Editing, or applies the verdict and advances within the review. The command bar must be empty.`

`folder_controller`

- `Pause scanning and exclude this folder from new sessions. Existing clips and sessions remain.` → `Pause scanning and exclude this folder from new reviews. Existing clips and reviews remain.`
- `Relink {count} catalog clips to:\n{new}\n\n{found} files found; {count_2} will be unavailable.\nKeep clip metadata, projects and session references. No files will be moved.` → `Relink {count} catalog clips to:\n{new}\n\n{found} files found; {count_2} will be unavailable.\nKeep clip metadata, projects and review references. No files will be moved.`
- `Right-click a folder to edit its settings or pause or resume scanning.\nPaused folders remain in the library but are excluded from new sessions. Unlinked clips are saved entries from folders no longer tracked.` → `Right-click a folder to edit its settings or pause or resume scanning.\nPaused folders remain in the library but are excluded from new reviews. Unlinked clips are saved entries from folders no longer tracked.`
- `{count} saved clips · {in_session} in the current session · {in_projects} in projects.\n\nRemove entries from the catalog, including their metadata and project/session references? A database backup will be saved first. Original files will stay untouched.` → `{count} saved clips · {in_session} in the current review · {in_projects} in projects.\n\nRemove entries from the catalog, including their metadata and project and review references? A database backup will be saved first. Original files will stay untouched.`

`project_workspace`

- `Project assembly preserves verdicts, metadata and original files and does not create a Session. Export copies whole files; In/Out points do not trim them.` → `Project assembly preserves verdicts, metadata and original files and does not start a review. Export copies whole files; In/Out points do not trim them.`

`session_games`

- `In session` → `In review`

`session_page`

- `Create session ({count})` → `Start review ({count})`
- `End session` → `End review`
- `End the existing session and replace its queue? Clip metadata stays unchanged.` → `End the existing review and replace its queue? Clip metadata stays unchanged.`
- `End this session? Clip metadata stays unchanged.` → `End this review? Clip metadata stays unchanged.`
- `This session · {count} clips` → `This review · {count} clips`

`ui`

- `Create a session before entering Editing` → `Start a review before entering Editing`
- `No active session` → `No review in progress`
- `Session` → `Review Queue`

`unavailable_dialog`

- `Remove {count} unavailable catalog entries, including metadata? {in_session} are in the current session and {in_projects} are in projects. A database backup will be saved first. No video files will be deleted.` → `Remove {count} unavailable catalog entries, including metadata? {in_session} are in the current review and {in_projects} are in projects. A database backup will be saved first. No video files will be deleted.`
- `{count} filenames absent · {count_2} cached size mismatches. Matched clips keep their metadata and project/session references. Unmatched clips remain at their original paths.` → `{count} filenames absent · {count_2} cached size mismatches. Matched clips keep their metadata and project and review references. Unmatched clips remain at their original paths.`

- S3 (coordinator): a17f772. Claude translated the 37 new or changed sources (`.scratch/2026-12-16-021-dispatch/p21_zh.py`: direct strings plus pre-P21 translations with 批次 → 审阅 / 审阅队列 swaps), updated `README.zh-CN.md` to match the English README, and replaced the Session glossary line in AGENTS.md. `pyside6-lrelease` → 1175 finished, 0 unfinished; no 批次 in the catalog, README.zh-CN, AGENTS.md or zh tips; `tests/test_i18n.py` 8 passed.
- S4 (coordinator, after the Codex worker hit its usage limit before starting it; owner asked the coordinator to finish). Captures from `.scratch/2026-12-16-021-review-nav/capture_s4.py` (the S2 script with language and theme arguments; zh_CN installs the real translators): `s4-zh_CN-dark/` and `s4-en-light/` hold the six nav states plus the strip `nav-states.png`; `s4-zh_CN-dark/min-session.png` and `min-editing.png` are at the minimum width. All six states match round 3 option b in both: 审阅队列 › 编辑, grey rail with N/A, 30% teal rail with 12/40, full cyan when Review Queue is open, full rail with 40/40. Light shows the same states with the Light tokens. No primary button clips at 1400×950 or the minimum width. `uv run --no-sync pytest -q tests/test_i18n.py tests/test_interface_mode.py` → 34 passed.
- S4 follow-ups: at the minimum width the Review Queue Games table drops the game-name column text (the VALORANT and 全部游戏 labels vanish; numbers stay). `mpv_backend.py:229` "Playback failed (libmpv error {error})" is not wrapped for translation (seen in the offscreen Editing capture).

## Review

### R1 — 2026-12-16
Verdict: pass
Reviewed: 0208917..HEAD
Checks run:
- Read the S1 string map and S2 description against the Decisions (run by the reviewer): every old → new English string follows Q58/Q60; panel keys, settings keys and catalog identifiers keep "session" (Q68).
- Grep of `translate(` calls for Session/session text in `src/dfsorter` → only translation contexts (`session_page`, `session_queue`, `session_games`); `specs/` mentions remain only in `specs/legacy/` (archival) (run by the reviewer).
- S1/S2 focused Dark tests (9 and 4) and the English Dark nav comparison, accepted from Execution notes at 643bf40 / 738153c.
- `uv run --no-sync pytest -q tests/test_i18n.py tests/test_interface_mode.py` → 34 passed; `pyside6-lrelease` → 1175 finished, 0 unfinished (run by the reviewer at HEAD).
- zh-CN Dark and English Light nav states and minimum-width captures (S4, run by the coordinator) compared with board round 3 option b.
Findings:
- **R1-A** [note] Minimum width: the Review Queue Games table loses its game-name labels (P18 layout; likely related to F26).
- **R1-B** [note] `mpv_backend.py:229` playback error text is not wrapped for translation.
- **R1-C** [note] The S1 worker reported three pre-existing test import lint findings (`test_ui.py` twice, `test_interface_mode.py` once).
