# P42 — Share without black bars, or stretched to 16:9
<!-- File plans/042-share-picture.md; ID P42 (P42 = plans/042). IDs: DFDesign standards/ids.md. -->

Status: done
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
- Q14 Bar rule: sample at 10, 30, 50, 70 and 90% of the duration, three frames each, with FFmpeg `cropdetect` at a limit of 24/255 of the source's full range, `round=2`, `skip=0`, `reset=0` (corrected in R1-A; the plan first said the absolute value 24, which only works for 8-bit video). Ignore samples with no visible picture; with fewer than three usable samples the result is "no bars". Take the union of the detected pictures. Per axis, the two margins count as bars only if together they are at least 2% of that side, each is at least 1%, and they differ by at most max(4 px, 1%). Otherwise that axis keeps its full size. Cut coordinates and sizes are even. The check covers the whole clip, also for a range share, so both give the same picture.
- Q15 Sizes: display dimensions, after rotation and sample aspect ratio. `stretched` keeps the picture height and sets the width to the nearest even value of height × 16/9 with square pixels (1440×1080 → 1920×1080, 1152×720 → 1280×720, 1280×960 → 1706×960). At Web · 1080p the chosen shape is then fitted by the existing Web limits, with no enlargement. The tag shows the final output size and updates when the quality setting changes.
- Q16 Processing: one filter chain: existing HDR treatment, then crop, then one scale to the final size, then the existing Web frame rate step. `no_bars` and `stretched` always re-encode with the existing encoder settings for the selected quality. `original` keeps today's path exactly, including stream copy. The finished file's dimensions are validated.
- Q17 When the check runs: in the background when a clip opens in Browse, or when the Share dialog opens. One worker; a newer clip replaces a queued one and results for a clip no longer shown only fill the cache. No tag is shown until the result is known. Nothing scans the whole library.
- Q18 Share pressed before the result is known: allowed. The job runs the check itself during "Inspecting source…" and applies Q12, with the remembered stretch state frozen at submission. A known result and choice are frozen at submission too. Later changes do not affect submitted jobs.
- Q19 Cache: new table `picture_cache` (path, size, mtime_ns, rule version, result). A row is used only when size, modified time and rule version match. "No bars" is cached as well. Failed or canceled checks are not cached.
- Q20 Failure: if the check fails, the clip is shared as Original, with a log entry and no tag or notification. A failed Share encode fails as today and never silently falls back to another picture.
- Q21 Tag look: rounded, 20 px tall, text `<choice> · <W>×<H>` with centered capitals and digits. A centered 12 px shared chevron-down icon follows with a 6 px gap and uses the tag text color (R3). `no_bars` and `stretched` use accent-soft fill with an accent outline; Original uses the neutral control fill and border. Colors come from the live palette (Lite Slate and theme switches included), not the global `COLORS`. Put it in `browse_share.py` as a shared widget. It is reachable with Tab and opens with Space, Enter or a click.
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
- [x] S1 Picture rules as pure functions in a new `src/dfsorter/share_picture.py`: bar rule, listed choices, starting choice, output size (Q11, Q12, Q14, Q15). Check: new `tests/test_share_picture.py`, table-driven with the measured cases: VALORANT, 1682×1080, 1218×720 with bars on four sides, 1920×816 letterbox, 488×1080 portrait, 4:3 in 16:9, plain 4:3, 16:10, 2560×1442; one-sided and near-miss margins; too few samples; Web sizes; non-square pixels and rotation.
- [x] S2 The check itself and `picture_cache` (Q14, Q19, Q20), cancelable, reusing `sharing.run_process` or an equivalent. Check: generated clips with top and bottom bars, side bars, no bars, all black, and one dark scene among bright ones; a changed file is checked again; a media rescan keeps the cached result.
- [x] S3 Encoding: a frozen picture request through `share_clip` and `encode_share` (Q15, Q16, Q18). Check: real encodes for `no_bars` and `stretched`, whole and range, Native and Web, one HDR case; output dimensions and duration; no remaining black edge; an unchanged command for `original`.
- [x] S4 Background check and shared tag in Browse, Lite and Full (Q12, Q13, Q17, Q21–Q23). Check: tests for the starting choice, per-game memory, reset on clip change, a late result for another clip, Share before the result, tag click not toggling the panel, and clean shutdown during a check.
- [x] S5 The Picture row in the Editing and Export dialog (Q18, Q22). Check: both entry points pass the frozen request; the row is absent for a plain 16:9 clip and appears if the result arrives while the dialog is open.
- [x] S6 zh-CN strings, specs §15 (replace "without … stretching" for Web and "Preserve source resolution", add the picture rules), layout guide, README in both languages. Check: `uv run pytest tests/test_i18n.py`; diff review.

## Acceptance checks
- [x] `uv run pytest tests/test_share_picture.py tests/test_share_quality.py tests/test_sharing.py tests/test_sharing_seek.py tests/test_i18n.py` → all pass.
- [x] `uv run pytest tests/test_lite_browse.py -k share` and the Share cases in `tests/test_ui.py` (Dark only) → all pass.
- [x] Generated 1728×1080 clip with 54 px bars, untouched settings, Native → 1728×972 output with no black edge.
- [x] Generated 1440×1080 clip → Original at first; after picking Stretched to 16:9, 1920×1080, and another clip of the same game opens as stretched while a different game does not.
- [x] Generated 4:3 picture inside 1920×1080 side bars → No black bars at first, 1440×1080; Stretched gives 1920×1080 with no bars.
- [x] Second consumers: a Batch export and a Project Export of the barred clip are byte-identical to the source (SHA-256).
- [x] A catalog containing `picture_cache` opens at Base (9df73ef) and lists its clips.
- [x] Captures by `widget.grab()`, Dark, 150%, English and zh-CN: Lite folded and open, Full Browse, the dialog; for a barred clip, a stretched clip, Original on a 4:3 clip, and a 16:9 clip with no tag. Lite also at minimum width with a selected range. They match board option d with no overlap or cut-off text. One Lite capture after a live Dark → Light switch stays legible. Save under `.scratch/2026-12-28-042-share-picture/`.

## Out of scope
- Previewing the picture in the player; other target shapes (9:16, 21:9), manual cropping, padding, blurred bars.
- Changing Project Export or Batch export; checking the whole library ahead of time.

## Execution notes
<!-- Executor only. -->
Baseline: b4f5eef, 2026-12-28, clean worktree. Share quality tests passed (7). There was no picture inspection, cache, or choice. The coordinator advanced the branch point from f05b301 to b4f5eef for the independent Start menu shortcut fix.

- S1: d944aa2. Picture and existing quality tests passed (27).
- S2: 2f86b4f. Inspection and cache checks passed (7). Cases covered five generated clip conditions, changed-file invalidation, media rescans, failure, and cancellation.
- S3: 9627a58. Real encodes verified SDR and HDR dimensions and durations, decoded edges, and unchanged Native and Web Original encode commands (9 checks). Generated 25 fps clips use a one-frame duration tolerance.
- S4: 4ff9dae. Lite picture choice and pending submission checks passed (2). The worker queue replacement and shutdown check passed.
- S5: c24dd78. Both dialog entry points verified late row visibility, absence for plain 16:9, and the frozen choice (4 cases).
- S6-A: f2df57d. i18n tests passed (10). Updated both READMEs and both specifications. Copied the supplied Q24 translations.
- S6-B: 4f97d38. Drew the disclosure triangle independently of fonts after the Chinese capture exposed a missing glyph. The native Browse range test excludes derived picture-cache insertion rows from its catalog-state comparison.

- S5-B: f4fad49. The late Picture row reserves the tag's full 20 px height and expands the dialog to its new size hint. The targeted dialog and Share-control checks passed (7).
- S6-C and S6-D: 435c8b4 and bd6e815. Added the planner-approved Q22 fallback. After the folder and filename shorten and the tag drops dimensions, a visible tag can compact the range to its timestamps. The full translated range label stays in the tooltip and accessible name. Hide the destination summary and arrow when no meaningful folder or filename text fits alongside the arrow. Restore both on widening. The resize check covers these transitions, including preserving the existing header with no tag.

Final checks:
- f2df57d. Offline pytest runs, parallel across independent groups. test_share_picture.py, test_share_quality.py and test_i18n.py → 54 passed. test_sharing.py → 23 passed. test_sharing_seek.py → 5 passed.
- 4f97d38. test_lite_browse.py -k share → 14 passed. At f2df57d the selected Share cases in test_ui.py had 14 offscreen passes and two desktop cases. Both desktop cases passed separately at 4f97d38. The fullscreen test used the scratch hidden_native.py pytest plugin to hide the main window, chrome and playback feedback while preserving all test assertions.
- f2df57d. Real encodes gave 1728×972 from 1728×1080 with 54 px bars, 1920×1080 from plain 1440×1080 with stretch, and 1440×1080 or 1920×1080 from pillarboxed 1920×1080 after choosing No black bars or stretch. Decoded edges had no black bars. The Lite choice check verified stretch preference for the same game and the default for another game.
- f2df57d. Scratch compat.py verified Batch and Project Export matched the source SHA-256 0264492879d2191046554c30cbeae70bcf7187ef691e647ae880d045022bcf6e. The 9df73ef catalog listed the clip, retained its picture cache row, and reported schema version 13.
- bd6e815. Offline test_lite_browse.py -k share → 15 passed, including narrowing and widening with and without the tag.
- bd6e815, f4fad49. The 35 offscreen widget.grab() captures at 150% cover Lite folded and open, Full Browse, and the dialog for the four cases in English and zh-CN. Microsoft YaHei was registered for Chinese. The English minimum-width capture displays 00:00–00:01 and the full Stretched to 16:9 choice at 655 px. The Chinese capture retains the full range label and choice at 644 px. Both omit dimensions and the empty destination summary and arrow. The English Dark → Light capture remained legible. Dialog tags were measured at 20 logical px in both languages. The minimum-width fixture supplies duration from FFprobe when the offscreen player has no duration.

Evidence: .scratch/2026-12-28-042-share-picture/ contains screenshots, capture and compatibility probes, logs and generated clips. The real library and personal game configs were untouched.

Follow-ups: None outside P42.

Blocked: None.

Summary: P42 is ready for review. Share removes detected bars automatically, remembers stretch per game, and uses a single frozen picture request from Browse, Editing, or Export. The compact range fallback and the late dialog row were verified in the production widgets. No release or live build was run.

### Response to R1 — 2026-12-28

- R1-A [must] fixed in `169bf57`. Inspection now uses the bit-depth-relative Q14 limit, and cache rule version 2 replaces stale results. The HDR test seeds a version 1 result, shares with inspection pending, and verifies the detected crop and decoded output pixels. Check: `uv run --offline --no-sync pytest tests/test_share_picture.py -k 'inspection or picture_cache or picture_share' -q --tb=short` → 15 passed. Before the fix, the generated 10-bit and HDR cases both missed the bars. A separate generated HEVC probe found the same 240×180 crop in 8-bit and 10-bit inputs. Results are in `.scratch/2026-12-28-042-share-picture/r1/hevc.log`.
- R1-B [must] fixed in `cf9f097`. Lite and Full update the current game on same-source reload without another inspection. Pending and automatic choices use the reassigned game, explicit choices stay in place, and preferences are written only after a selection. Both regressions failed before the fix. Checks: `uv run --offline --no-sync pytest tests/test_lite_browse.py -k share -q --tb=short` → 17 passed, and `uv run --offline --no-sync pytest tests/test_ui.py -k generated_share_quality -q` → 4 passed.
- R1-C [note] addressed as scoped in `cf9f097`. Sorted the imports in browse_share.py and picture_worker.py. `.venv/Scripts/ruff.exe check --select I src/dfsorter/browse_share.py src/dfsorter/picture_worker.py` passed.

### Response to R3 — 2026-12-28

- R3-A [must] fixed in `f093b91`. The shared tag draws text on one device-pixel-aligned baseline that centers cap height. The tag keeps its 20 logical px height and its existing placement.
- R3-B [must] fixed in `f093b91`. The tag uses the shared 12 px chevron-down with a 6 px gap. The measured icon color matched the live text color in Dark enabled, Dark disabled, and after switching to Light. The existing header fold chevron keeps its original rendering.
- Checks at `f093b91`: `uv run --offline --no-sync pytest tests/test_lite_browse.py -k share -q` → 17 passed. `uv run --offline --no-sync pytest tests/test_ui.py -k generated_share_quality -q` → 4 passed. Scoped Ruff and `git diff --check` passed.
- Evidence: `.scratch/2026-12-28-042-share-picture/r3/` contains 35 refreshed 150% captures and four additional Lite folded captures at 100% and 200%. Used the existing `capture.py` offscreen with Microsoft YaHei registered for zh-CN. The 150% minimum windows remain 655 logical px in English and 644 in zh-CN.

Measured clearance above / below the ink in device pixels, counting interior rows between the border and the first or last ink row. The folded Stretched tag supplied the English capital S and the output-size digits in both languages.

| Scale | English capitals | English digits | zh-CN digits |
| --- | --- | --- | --- |
| 100% | 5 / 4 | 5 / 4 | 5 / 4 |
| 150% | 7 / 7 | 7 / 7 | 7 / 7 |
| 200% | 9 / 10 | 9 / 10 | 9 / 10 |

## Review
<!-- Reviewer only. -->

### R1 — 2026-12-28
Verdict: fix needed
Reviewed: b4f5eef..012b7e0
Checks run:
- `uv run pytest tests/test_share_picture.py tests/test_i18n.py` → 47 passed (run by the reviewer)
- `uv run pytest tests/test_lite_browse.py -k share` → 15 passed (run by the reviewer)
- `uv run pytest tests/test_ui.py -k generated_share_quality` → 4 passed (run by the reviewer)
- Generated 4:3 picture with side bars, H.264 and HEVC, 8-bit and 10-bit → bars found in 8-bit, missed in both 10-bit files and in a copy of the HDR test's source (run by the reviewer)
- Library clips, read only: 87 of 337 readable clips are 10-bit HDR. With limit 0.0941176 none of the 87 has bars, and 12 sampled 8-bit clips give the same result as limit 24 (run by the reviewer)
- Same clip reloaded with another game in Lite, temporary test → the tag kept the old game and remembered stretch for it (run by the reviewer)
- `git diff --check` → clean (run by the reviewer)
- Sharing, seek and quality tests, the remaining Share cases in `test_ui.py`, Batch and Project Export SHA-256, and the 9df73ef catalog check, accepted from Execution notes at f2df57d and 4f97d38. Later commits do not touch that code.
- 35 captures compared with board option d in both languages → match, no overlap or cut-off text in the tag
- zh-CN wording (Q24) → accepted
Findings:
- **R1-A** [must] src/dfsorter/picture_inspection.py `_sample_picture` — `cropdetect=24` is an absolute value. Black is 64 in 10-bit video, so bars are never found in 10-bit or HDR clips. This is an error in Q14 as planned, not in its execution. Expected: a limit relative to bit depth (24/255, `cropdetect=0.0941176:2:0:0`) with unchanged 8-bit results. `test_hdr_picture_share` passes without finding the bars, because Original is also 320×180. It must assert the detected crop and that the shared picture has no black edge, and a 10-bit case belongs in `test_inspection_generated_clips`.
- **R1-B** [must] src/dfsorter/browse.py `load` — when the open clip reloads with a different game, the early return skips the tag, so `PictureTag.game` is stale and a stretch choice is remembered for the wrong game (Q13). Expected: the tag follows the clip's current game without a new check. An explicit choice for the open clip stays; the stored preferences change only when a choice is picked. A pending request uses the current game. Add a focused test.
- **R1-C** [note] Import order in `browse_share.py` and the new `picture_worker.py` fails `ruff check` (I001); `browse_share.py` was clean at b4f5eef. `catalogue.py` and `ui.py` already failed.

### R2 — 2026-12-28
Verdict: pass
Reviewed: b4f5eef..59ab953 (fixes 233c825..59ab953)
Checks run:
- `uv run pytest tests/test_share_picture.py` → 38 passed (run by the reviewer)
- `uv run pytest tests/test_lite_browse.py -k share` → 17 passed (run by the reviewer)
- `uv run pytest tests/test_ui.py -k generated_share_quality` → 4 passed (run by the reviewer)
- R1's five generated clips, H.264 and HEVC, 8-bit and 10-bit → bars found in all five (run by the reviewer)
- `uv run ruff check` on the changed source files and `test_share_picture.py` → clean (run by the reviewer)
- Everything else as recorded in R1; the fixes do not touch that code.
Earlier findings:
- R1-A [must] fixed (169bf57), verified by the generated clips and the stronger HDR test
- R1-B [must] fixed (cf9f097), verified by `test_share_picture_same_clip_updates_game` in Lite and Full
- R1-C [note] fixed (cf9f097), verified by `ruff check`
Findings: none

### R3 — 2026-12-28
Verdict: fix needed (owner feedback on the R2 sheet)
Reviewed: b4f5eef..d43617a
Checks run:
- Pixel measurement of the 150% Lite captures → capsule rows 21–50, capitals and digits rows 30–43: 8 px clear above, 6 px below. Chinese ink rows 28–45, also centered 1 px low (run by the reviewer)
Findings:
- **R3-A** [must] src/dfsorter/browse_share.py `PictureTag.paintEvent` — the text sits low in the capsule because the font's line box is centered, not its visible capitals and digits. Owner: "the text seems a tad low? the numbers less so but also a tad low". Expected: center the cap height in the capsule, to the device pixel, using one baseline for both languages, so the clear space above and below capitals and digits differs by at most 1 device px at 100%, 150% and 200%, and at 150% is equal. The capsule keeps its size and position.
- **R3-B** [must] same method — the solid triangle matches no other dropdown in the app. Owner: "the chevron is,,. odd". Expected: replace it with the shared `chevron-down` icon through `icon()`, drawn at 12 px, centered vertically in the capsule, in the tag's text color, including disabled and after a live theme switch. Keep the 6 px gap and update the reserved width to match, so nothing is cut off. This replaces `▾` in Q21; remove it from the tag text and from the layout guide.

### R4 — 2026-12-28
Verdict: pass
Reviewed: b4f5eef..36c28b2 (fixes 91ea812..36c28b2)
Checks run:
- `uv run pytest tests/test_lite_browse.py -k share` → 17 passed (run by the reviewer)
- `uv run pytest tests/test_ui.py -k generated_share_quality` → 4 passed (run by the reviewer)
- `uv run pytest tests/test_i18n.py` → 10 passed (run by the reviewer)
- `uv run ruff check src/dfsorter/browse_share.py` → clean (run by the reviewer)
- New captures enlarged: Lite Dark in both languages, Light, 100%, 150% and 200%, and the dialog → text centered, chevron outlined and centered, nothing cut off (run by the reviewer)
- Clear space above / below at each scale, accepted from Response to R3 at f093b91
Earlier findings:
- R3-A [must] fixed (f093b91), verified by the captures: 7 / 7 px at 150%, within 1 px at 100% and 200%
- R3-B [must] fixed (f093b91), verified by the captures
Findings: none
