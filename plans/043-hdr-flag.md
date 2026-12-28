# P43 — Show HDR → SDR beside Share
<!-- File plans/043-hdr-flag.md; ID P43 (P43 = plans/043). IDs: DFDesign standards/ids.md. -->

Status: done
Base: 547e55c
Created: 2026-12-28 · Approved: 2026-12-28 (owner `picks`)

> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order on a `plan/043-hdr-flag` branch, one commit per step where practical, and tick each step after all its parts pass. Record split commits and checks as S2-A, S2-B under S2. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done. No AI attribution in commit messages.

## Goal
When an HDR clip is about to be shared, a yellow **HDR → SDR** capsule lights up beside Share, so the conversion is visible even with the Lite Share bar folded. The capsules beside Share then name what Share changes about a clip: its picture (P42) and its color.

## Context
- Share always converts HDR (PQ or HLG) to SDR. There is no option to turn that off, and this plan adds none.
- HDR is already known from `window.media_info[path]["hdr"]`, filled by `folder_controller.remember_media` after a scan and used by the clip list's yellow HDR label (`clip_library.py`, `widgets.py`; theme token `hdr_label`, Dark `#E8C45A`, Light `#A66A00`).
- `browse.py` `update_share` shows `color_summary`, a grey line such as "HDR → SDR: BT.2390 · Input range: Automatic", for HDR clips. In Lite it sits in the foldable body, so the folded bar shows nothing. `share_controller.py` `share()` adds the same line to the Editing and Export dialog. The text comes from `ColorPolicy.summary` and is already translated.
- `remember_media` does not refresh Browse, so a clip that is open while its scan finishes keeps its old state until another update.
- `browse_share.py`: `PictureTag` (20 px capsule, cap-height-centered text, R3 of P42) and `ShareBarHeader.fit_row`, which drops the tag's size, then compacts the range label, and hides the arrow and summary when nothing of them fits. `fit_row` acts only while the picture tag is visible.
- Full Browse: the footer in `build_full_share_form` holds the encoding line, the picture tag and Share. Dialog: a **Picture** row that `show_picture_row` shows or hides.
- Second consumer: the clip list reads the same `hdr` value and the same `hdr_label` token. Neither may change.
- Board: `.scratch/2026-12-28-043-share-info/p43-share-info/board.html`, options **Q25 a** and **Q26 c**. Mockup: `mock.py` in the same topic folder (planner's probe, not production code).
- Specs: `specs/dfsorter-specs-clean.md` §15, `specs/ui-layout-guide.md` Share bar entries.

## Decisions
- Q25 Flag: its own yellow capsule beside the picture tag (owner: Q25a).
- Q26 Grey text: keep both lines, the conversion line and the encoding line, exactly as today (owner: Q26c).

Planner's details:
- Q27 Look: 20 px tall, fully rounded, 1 px border and text in `hdr_label`, fill the same color at 14% opacity, no icon and no arrow. Text is centered on the cap height with the same baseline code as `PictureTag`; share that code rather than copying it. Colors come from the live palette, including Lite Slate and theme switches.
- Q28 Behavior: information only. It is not a button: no menu, no hover or pressed state, no Tab stop, normal cursor of its surroundings. Clicking it in the Lite header folds or unfolds the panel like the text around it. It does not dim while a Share is running.
- Q29 Text: `HDR → SDR`, short form `SDR`, the same in both languages and not translated. The tooltip and accessible description are the clip's `ColorPolicy.summary`; the accessible name is always `HDR → SDR`. No new translated strings.
- Q30 When: visible exactly when the conversion line is, from the same check. It updates with the clip, with HDR settings, and after `remember_media` when Browse has a clip open. That refresh also corrects the grey line. A clip whose HDR state is unknown shows no flag.
- Q31 Position: Lite, after the picture tag and before the arrow; with no picture tag, after the range label. Full Browse, between the picture tag and Share. Dialog, on the **Picture** row to the right of the picture tag; if the clip is HDR and has no picture choice, the row shows only the flag. The row is hidden when there is neither.
- Q32 Lite, as space runs out: (1) folder and filename shorten, (2) the picture tag drops its size, (3) the range label shows only its times, (4) the flag shortens to `SDR`, (5) the picture choice elides, with the full choice in its tooltip. The arrow and summary hide under the P42 rule. Steps 3 and 4 also apply when the flag is shown without a picture tag. Everything returns in reverse order as space allows, without flicker. A clip with neither capsule keeps today's header. The minimum window width does not grow.
- Q33 Full, as space runs out: the flag never increases the minimum width of the Browse pane or window compared with the same clip without HDR. If needed the encoding line wraps to a second line.

## Constraints
- Encoding, color policy, `media_info`, the clip list's HDR label and the `hdr_label` values do not change.
- An SDR clip looks exactly as at Base in every Share surface.
- Never write to the real `data/` or `configs/games/`. No new dependency.

## Steps
- [x] S1 Add the shared flag widget to `browse_share.py`, reusing the capsule text drawing (Q27–Q29). Show it in Browse, Lite and Full, and refresh it after `remember_media` (Q30, Q31, Q33). Check: a focused test for HDR, SDR and unknown clips, HDR state arriving while the clip is open, the tooltip after an HDR setting change, and a click on the flag folding the Lite panel.
- [x] S2 Extend `fit_row` for the flag (Q32). Check: extend the P42 narrowing and widening test with the flag alone, the flag with the picture tag, and neither.
- [x] S3 Show the flag on the dialog's Picture row (Q31). Check: HDR with and without a picture choice, SDR with and without one, in the existing `generated_share_quality` tests or beside them.
- [x] S4 Update specs §15 and the layout guide. Check: diff review.

## Acceptance checks
- [x] `uv run pytest tests/test_lite_browse.py -k share` → all pass.
- [x] `uv run pytest tests/test_ui.py -k "generated_share_quality or browse_share_color_policy or hdr_clip_card_label"` (Dark only where themed) → all pass.
- [x] `uv run pytest tests/test_i18n.py` → all pass, with no new untranslated strings.
- [x] `uv run ruff check` on the changed source files → no new findings compared with Base.
- [x] Minimum window widths in Lite, and the Browse pane minimum in Full, are the same for an HDR clip and the same clip marked SDR; record the numbers in English and zh-CN.
- [x] Captures by `widget.grab()`, Dark, 150%, English and zh-CN: Lite folded and open, Full Browse and the dialog, each for an HDR 16:9 clip, an HDR stretched clip and an SDR clip. Lite at minimum width with a selected range, HDR and stretched. One Lite capture after a live Dark → Light switch. They match board options Q25 a and Q26 c, with no overlap; the capitals have equal clear space above and below at 150%. Save under `.scratch/2026-12-28-043-hdr-flag/`.

## Out of scope
- Sharing in HDR, turning the conversion off, or changing how it looks.
- Showing Web · 1080p or other output details on the Share screen.

## Execution notes
<!-- Executor only. -->

Baseline: `8d2250e`, 2026-12-28, clean working tree. Main is the approved plan commit above the stated Base `547e55c`. The Lite Share selection passed 17 cases, the UI selection passed 9 with 2 clip-card skips, and i18n passed 10. Ruff passed for the four planned source files.

- S1: `4b45b02`, `pytest tests/test_lite_browse.py -k share_hdr_flag_refresh` → 1 passed. Unknown and SDR hide the flag, scan results update the open clip, the Hable setting updates the tooltip, and clicking the flag folds Lite Share.
- S2: `9c66aae`, `pytest tests/test_lite_browse.py -k share_picture_range_compacts` → 1 passed. Checked flag alone, both capsules, and neither across narrowing and widening, including picture elision and tooltip.
- S3: `42abf36`, `pytest tests/test_ui.py -k generated_share_quality` → 4 passed. Checked HDR and SDR with and without a picture choice, plus the existing output snapshot assertions.
- S4: `c0d7c1f`, reviewed the two specification diffs against Q25–Q33 and ran `git diff --check`.

Final checks at `c0d7c1f` (uv commands used `--offline --no-sync`):

- `uv run pytest tests/test_lite_browse.py -k share` → 18 passed.
- `uv run pytest tests/test_ui.py -k "generated_share_quality or browse_share_color_policy or hdr_clip_card_label" -rs` → 9 passed, 2 skipped because the panel does not list the clip, matching the baseline.
- `uv run pytest tests/test_i18n.py` → 10 passed, with no new translation entries.
- `uv run ruff check src/dfsorter/browse.py src/dfsorter/browse_share.py src/dfsorter/folder_controller.py src/dfsorter/share_controller.py` → all checks passed.
- `capture.py {lite,full} {en,zh_CN}` → both HDR 16:9 and HDR stretched measured the same when marked HDR or SDR. Lite minimum window widths were 655 px in English and 644 px in zh-CN. Full Browse pane minimum widths were 584 px in English and 563 px in zh-CN.
- The four offscreen runs saved 27 widget captures at 150%, registered Microsoft YaHei for zh-CN, and checked adjacent control geometry for overlap. Capsule capitals had 7 physical pixels of clearance above and below. The minimum-width Lite header showed the selected times and the short `SDR` form in both languages, with the English picture choice elided. The live Light switch used the Light HDR color. The captured positions and gray text match board choices Q25a and Q26c.

Evidence: `.scratch/2026-12-28-043-hdr-flag/` contains the captures, width JSON files, capture script, generated clips and logs.

Follow-ups: None.

Blocked: None.

Summary: Browse and the shared Editing and Export dialog show the HDR conversion flag using the existing Share color policy. Browse refreshes the flag and conversion details as scan results arrive, and Lite compacts both capsules within the existing minimum window width. The only acceptance exceptions were the two baseline clip-card skips.

### Response to R1 — 2026-12-28

- R1-A [must] fixed in `d6dc3b7`. The Share dialog parents the HDR flag before making it visible. The new Show-event assertion reproduced `HdrFlag` followed by `QDialog` before the fix. At `d6dc3b7`, `uv run --offline --no-sync pytest tests/test_ui.py -k generated_share_quality` passed all four cases, each showing only the dialog. `uv run --offline --no-sync ruff check src/dfsorter/share_controller.py` passed.
- The reviewer's `focus.py <evidence-dir> full` probe recorded only `QDialog` for all six openings. Offscreen `capture.py full en` and `capture.py full zh_CN` refreshed all six dialog captures at 150%. The refreshed PNGs matched the prior files byte for byte. The captures and Show-event trace are in `.scratch/2026-12-28-043-hdr-flag/r1-a/`.

## Review
<!-- Reviewer only. -->

### R1 — 2026-12-28
Verdict: fix needed
Reviewed: 547e55c..974c14b
Checks run:
- SDR widget captures, exported Base against HEAD, Lite open, Full geometry and dialog → Lite and stretched dialog pixel-identical; Full geometry and minimum widths equal. The plain dialog differed only in initial focus when run from the live checkout; HEAD exported to a folder has the same focus as Base (run by the reviewer)
- Lite header sweep, 1300 px down to the minimum and back, HDR + stretched + selected range → Q32 order followed, no difference between narrowing and widening; the flag stays enabled during a Share (run by the reviewer)
- Top-level window trace while opening the dialog → `HdrFlag` is shown as its own window for HDR clips, not at Base (run by the reviewer; R1-A)
- 27 captures at 150%: a selection inspected against board Q25 a and Q26 c → match, no overlap (inspected by the reviewer)
- Lite Share, UI selection, i18n and Ruff, accepted from Execution notes at c0d7c1f; only plan files changed after it
- Minimum widths, accepted from Execution notes at c0d7c1f
Findings:
- **R1-A** [must] src/dfsorter/share_controller.py:205 — `hdr_flag.set_summary(...)` calls `setVisible(True)` before the flag has a parent, so opening the dialog for an HDR clip first shows the capsule as a separate top-level window. Expected: the flag gets its parent before it is made visible, and no top-level window other than the dialog is shown. Moving the call after `picture_layout.addWidget(hdr_flag)` removed the extra window in a scratch copy. Extend the existing dialog test to guard this.

### R2 — 2026-12-28
Verdict: pass
Reviewed: 547e55c..b7710f5
Checks run:
- `uv run --no-sync pytest tests/test_ui.py -k generated_share_quality` → 4 passed (run by the reviewer)
- Top-level window trace over six dialog openings, HDR and SDR → only the dialog is shown (run by the reviewer)
- Lite Share, i18n and capture evidence, accepted as in R1; d6dc3b7 changes only the dialog code and its test
- Ruff on `share_controller.py`, accepted from the R1 response at d6dc3b7
Earlier findings:
- R1-A [must] fixed (d6dc3b7), verified by the window trace and the extended dialog test
Findings: none.
