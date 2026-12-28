# P42 — Share without black bars, or stretched to 16:9
<!-- File plans/042-share-picture.md; ID P42 (P42 = plans/042). IDs: DFDesign standards/ids.md. -->

Status: ready
Base: 9df73ef
Created: 2026-12-28 · Approved: 2026-12-28 (owner `picks`)

> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order on a `plan/042-share-picture` branch, one commit per step where practical, and tick each step after all its parts pass. Record split commits and checks as S3-A, S3-B under S3. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done. No AI attribution in commit messages.

## Goal
Share can fix the shape of the picture. Clips with black bars recorded into them are shared without the bars automatically. Clips whose picture is narrower than 16:9, such as a 4:3 or 16:10 game, can be stretched to 16:9, and that choice is remembered per game. A small tag beside the Share action names the result and its size, and opens a menu to change it. Ordinary 16:9 clips look and behave exactly as today.

## Context
- Share runs through `output.share_clip` → `sharing.encode_share`. Callers: `browse.py` `share()` (Browse, both modes) and `share_controller.py` `share()` (the dialog for Editing and Export). Both freeze `quality` and `color_policy` at submission; the picture choice follows the same pattern.
- `encode_share` copies the video stream for whole SDR H.264 clips at Native quality and re-encodes otherwise. `share_profiles.web_profile(video)` computes the Web 1080p size from the source stream, including sample aspect ratio and rotation.
- Lite Browse: `browse_share.ShareBarHeader` is the folded Share bar (heading, `range_label`, arrow, `summary`, Share button, chevron). Clicking anywhere except the Share button and chevron toggles the panel. Full Browse: `build_full_share_form` ends in a footer row with the info label and the Share button.
- `Window.background` runs one job at a time and reports an error when busy, so it cannot run this check. `thumbnails.ThumbnailCache` is the pattern to adapt: its own `ThreadPoolExecutor`, a queued `ready` signal, `close()` on shutdown.
- `scanning.py` and `catalogue.cache_media` rewrite whole `media_cache` rows with `INSERT OR REPLACE`. A new column there would be erased by the next scan, so results need their own table. `dismissed_problems` is the precedent for a table added with `CREATE TABLE IF NOT EXISTS` and no `user_version` bump.
- Project Export and Lite Batch export copy original files and never call `encode_share`. They are the other consumers of the clip data and must not change.
- Planner's probe of the owner's library (`.scratch/2026-12-28-042-share-stretch/detect.py`, results in `detect.json`), 338 clips: 226 were 16:9 without bars, 80 had bars, 31 filled a non-16:9 frame, 1 was unreadable. All 47 VALORANT 1728×1080 clips gave 54 px bars top and bottom and a 1728×972 picture. 17 Helldivers 2 clips gave 1682×1050 after removal, one 007 clip 1920×816, nine screen recordings 488×1080. Median 0.86 s per clip with five clips in parallel.
- Design board: `.scratch/2026-12-28-042-share-stretch/p42c-picture-control/board.html`, option **d**. Mockup code: `capture2.py` in the same topic folder.
- Specs: `specs/dfsorter-specs-clean.md` §15; `specs/ui-layout-guide.md` Share bar entries.

## Decisions
Answers from the boards and chat, 2026-12-28:
- Q1 Stretch memory: per game, off at first (owner: Q1a).
- Q2 Player preview: none; the control shows the resulting size (owner: Q2a).
- Q3–Q5 Superseded by Q6–Q10.
- Q6 Bars: removed automatically whenever they are found (owner: Q6b).
- Q7 Size without bars: the picture's own size, not enlarged (owner: Q7a).
- Q8 Placement: on an existing row, no added height (owner: Q8a). The checkbox it described is replaced by Q10.
- Q9 A clip with bars can also be stretched, once its bars are removed and only if the picture is still narrower than 16:9 (owner: Q9a).
- Q10 Control: a tag beside the Share action that opens a menu (owner: Q10d).

Planner's details:
- Q11 Three choices, stored as `original`, `no_bars`, `stretched`. Original is always listed. `no_bars` is listed only when bars are found. `stretched` is listed only when the picture (after bar removal, if any) is landscape and its display ratio is below 16:9 × 0.99. It always includes bar removal. It only widens: portrait, square and wider pictures never get it. With Original as the only choice there is no tag.
- Q12 Starting choice when a clip opens: `stretched` if it is listed and remembered for the clip's game; otherwise `no_bars` if listed; otherwise `original`.
- Q13 Memory: setting `share_stretch_games`, a list of canonical game names. Picking `stretched` adds the clip's game; picking another choice where `stretched` is listed removes it. Saved when picked. Clips without a game are not remembered. Picking Original on a clip with bars lasts until another clip is loaded, like the Lite Share name. A missing or malformed setting means an empty list.
- Q14 Bar rule: sample at 10, 30, 50, 70 and 90% of the duration, three frames each, with FFmpeg `cropdetect=24:2:0:0`. Ignore samples with no visible picture; with fewer than three usable samples the result is "no bars". Take the union of the detected pictures. Per axis, the two margins count as bars only if together they are at least 2% of that side, each is at least 1%, and they differ by at most max(4 px, 1%). Otherwise that axis keeps its full size. Cut coordinates and sizes are even. The check covers the whole clip, also for a range share, so both give the same picture.
- Q15 Sizes: display dimensions, after rotation and sample aspect ratio. `stretched` keeps the picture height and sets the width to the nearest even value of height × 16/9 with square pixels (1440×1080 → 1920×1080, 1152×720 → 1280×720, 1280×960 → 1706×960). At Web · 1080p the chosen shape is then fitted by the existing Web limits, with no enlargement. The tag shows the final output size and updates when the quality setting changes.
- Q16 Processing: one filter chain: existing HDR treatment, then crop, then one scale to the final size, then the existing Web frame rate step. `no_bars` and `stretched` always re-encode with the existing encoder settings for the selected quality. `original` keeps today's path exactly, including stream copy. The finished file's dimensions are validated.
- Q17 When the check runs: in the background when a clip opens in Browse, or when the Share dialog opens. One worker; a newer clip replaces a queued one and results for a clip no longer shown only fill the cache. No tag is shown until the result is known. Nothing scans the whole library.
- Q18 Share pressed before the result is known: allowed. The job runs the check itself during "Inspecting source…" and applies Q12, with the remembered stretch state frozen at submission. A known result and choice are frozen at submission too. Later changes do not affect submitted jobs.
- Q19 Cache: new table `picture_cache` (path, size, mtime_ns, rule version, result). A row is used only when size, modified time and rule version match. "No bars" is cached as well. Failed or canceled checks are not cached.
- Q20 Failure: if the check fails, the clip is shared as Original, with a log entry and no tag or notification. A failed Share encode fails as today and never silently falls back to another picture.
- Q21 Tag look: rounded, 20 px tall, `▾` at the end, text `<choice> · <W>×<H>`. `no_bars` and `stretched` use accent-soft fill with an accent outline; Original uses the neutral control fill and border. Colors come from the live palette (Lite Slate and theme switches included), not the global `COLORS`. Put it in `browse_share.py` as a shared widget. It is reachable with Tab and opens with Space, Enter or a click.
- Q22 Tag position: Lite, in the Share bar header after the range label and before the arrow, folded or open; clicking it does not fold or unfold the panel. Full Browse, in the footer immediately left of Share. Editing and Export dialog, a **Picture** form row under Share. In Lite the folder and filename shorten first; if that is not enough the tag drops the size, which stays in its tooltip. The minimum window width does not grow.
- Q23 Menu: one checked item per listed choice, each with its size, using the existing menu styling. The tag is disabled while the clip's Share is running.
- Q24 Text: Original 原始画面 · No black bars 去除黑边 · Stretched to 16:9 拉伸至 16:9 · Picture 画面 · tooltip "Picture of the shared clip: {choice} · {size}" 分享画面: {choice} · {size}. Claude checks the zh-CN wording in review.

## Constraints
- Originals, playback, thumbnails, Project Export and Batch export do not change.
- A clip with no tag produces the same FFmpeg command as at Base.
- No `user_version` bump; a v2.1.0 build must still open the catalog afterwards.
- Never write to the real `data/` or `configs/games/`. Tests and captures use generated media and temporary copies.
- No second FFmpeg pass and no new dependency.

## Steps
- [ ] S1 Picture rules as pure functions in a new `src/dfsorter/share_picture.py`: bar rule, listed choices, starting choice, output size (Q11, Q12, Q14, Q15). Check: new `tests/test_share_picture.py`, table-driven with the measured cases: VALORANT, 1682×1080, 1218×720 with bars on four sides, 1920×816 letterbox, 488×1080 portrait, 4:3 in 16:9, plain 4:3, 16:10, 2560×1442; one-sided and near-miss margins; too few samples; Web sizes; non-square pixels and rotation.
- [ ] S2 The check itself and `picture_cache` (Q14, Q19, Q20), cancelable, reusing `sharing.run_process` or an equivalent. Check: generated clips with top and bottom bars, side bars, no bars, all black, and one dark scene among bright ones; a changed file is checked again; a media rescan keeps the cached result.
- [ ] S3 Encoding: a frozen picture request through `share_clip` and `encode_share` (Q15, Q16, Q18). Check: real encodes for `no_bars` and `stretched`, whole and range, Native and Web, one HDR case; output dimensions and duration; no remaining black edge; an unchanged command for `original`.
- [ ] S4 Background check and shared tag in Browse, Lite and Full (Q12, Q13, Q17, Q21–Q23). Check: tests for the starting choice, per-game memory, reset on clip change, a late result for another clip, Share before the result, tag click not toggling the panel, and clean shutdown during a check.
- [ ] S5 The Picture row in the Editing and Export dialog (Q18, Q22). Check: both entry points pass the frozen request; the row is absent for a plain 16:9 clip and appears if the result arrives while the dialog is open.
- [ ] S6 zh-CN strings, specs §15 (replace "without … stretching" for Web and "Preserve source resolution", add the picture rules), layout guide, README in both languages. Check: `uv run pytest tests/test_i18n.py`; diff review.

## Acceptance checks
- [ ] `uv run pytest tests/test_share_picture.py tests/test_share_quality.py tests/test_sharing.py tests/test_sharing_seek.py tests/test_i18n.py` → all pass.
- [ ] `uv run pytest tests/test_lite_browse.py -k share` and the Share cases in `tests/test_ui.py` (Dark only) → all pass.
- [ ] Generated 1728×1080 clip with 54 px bars, untouched settings, Native → 1728×972 output with no black edge.
- [ ] Generated 1440×1080 clip → Original at first; after picking Stretched to 16:9, 1920×1080, and another clip of the same game opens as stretched while a different game does not.
- [ ] Generated 4:3 picture inside 1920×1080 side bars → No black bars at first, 1440×1080; Stretched gives 1920×1080 with no bars.
- [ ] Second consumers: a Batch export and a Project Export of the barred clip are byte-identical to the source (SHA-256).
- [ ] A catalog containing `picture_cache` opens at Base (9df73ef) and lists its clips.
- [ ] Captures by `widget.grab()`, Dark, 150%, English and zh-CN: Lite folded and open, Full Browse, the dialog; for a barred clip, a stretched clip, Original on a 4:3 clip, and a 16:9 clip with no tag. Lite also at minimum width with a selected range. They match board option d with no overlap or cut-off text. One Lite capture after a live Dark → Light switch stays legible. Save under `.scratch/2026-12-28-042-share-picture/`.

## Out of scope
- Previewing the picture in the player; other target shapes (9:16, 21:9), manual cropping, padding, blurred bars.
- Changing Project Export or Batch export; checking the whole library ahead of time.

## Execution notes
<!-- Executor only. -->

## Review
<!-- Reviewer only. -->
