# P43 — Show HDR → SDR beside Share
<!-- File plans/043-hdr-flag.md; ID P43 (P43 = plans/043). IDs: DFDesign standards/ids.md. -->

Status: ready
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
- [ ] S1 Add the shared flag widget to `browse_share.py`, reusing the capsule text drawing (Q27–Q29). Show it in Browse, Lite and Full, and refresh it after `remember_media` (Q30, Q31, Q33). Check: a focused test for HDR, SDR and unknown clips, HDR state arriving while the clip is open, the tooltip after an HDR setting change, and a click on the flag folding the Lite panel.
- [ ] S2 Extend `fit_row` for the flag (Q32). Check: extend the P42 narrowing and widening test with the flag alone, the flag with the picture tag, and neither.
- [ ] S3 Show the flag on the dialog's Picture row (Q31). Check: HDR with and without a picture choice, SDR with and without one, in the existing `generated_share_quality` tests or beside them.
- [ ] S4 Update specs §15 and the layout guide. Check: diff review.

## Acceptance checks
- [ ] `uv run pytest tests/test_lite_browse.py -k share` → all pass.
- [ ] `uv run pytest tests/test_ui.py -k "generated_share_quality or browse_share_color_policy or hdr_clip_card_label"` (Dark only where themed) → all pass.
- [ ] `uv run pytest tests/test_i18n.py` → all pass, with no new untranslated strings.
- [ ] `uv run ruff check` on the changed source files → no new findings compared with Base.
- [ ] Minimum window widths in Lite, and the Browse pane minimum in Full, are the same for an HDR clip and the same clip marked SDR; record the numbers in English and zh-CN.
- [ ] Captures by `widget.grab()`, Dark, 150%, English and zh-CN: Lite folded and open, Full Browse and the dialog, each for an HDR 16:9 clip, an HDR stretched clip and an SDR clip. Lite at minimum width with a selected range, HDR and stretched. One Lite capture after a live Dark → Light switch. They match board options Q25 a and Q26 c, with no overlap; the capitals have equal clear space above and below at 150%. Save under `.scratch/2026-12-28-043-hdr-flag/`.

## Out of scope
- Sharing in HDR, turning the conversion off, or changing how it looks.
- Showing Web · 1080p or other output details on the Share screen.

## Execution notes
<!-- Executor only. -->

## Review
<!-- Reviewer only. -->
