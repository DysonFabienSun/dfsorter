# P39 — Lite switch, volume slider and Share polish
<!-- File plans/039-switch-volume-share-polish.md; ID P39 (P39 = plans/039). IDs: DFDesign standards/ids.md. -->

Status: ready
Base: b68e5ee
Created: 2026-12-20 · Approved: 2026-12-20 (owner picks on the DFDesigner board, then "Implement with codex")

> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order on a `plan/039-switch-volume-share-polish` branch, one commit per step where practical, and tick each box as it lands. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal
Fix three things the owner saw after the button-padding commits on 2026-12-20. First, the Lite verdict switch is cramped and its icons and text don't line up. Second, the working-area volume slider is cyan and competes with the timeline and the clip-tinted glass. Third, Browse's Share label now sits above the line of the codec text beside it. Every result must look right at 150% display scaling, in English and zh-CN.

## Context
- Commits `6be63fe` (button padding shifted 1 px up: 3/5 instead of 4/4), `e7fd161` (Lite switch segments sized to content) and `b1a5e7b` (working-area volume track `work_border_strong`) are on `main`. The owner's screenshots are in `.scratch/2026-12-20-button-alignment/owner/` (`5-lite-switch-after.png`, `6-share-after.png`, `4-volume.png`).
- Design board with the picked options, rendered from the real app at 150%: `.scratch/2026-12-20-button-volume-polish/board.html` (assets in `assets/`). Picks: `selections.yaml` there plus the owner's `picks` reply. The prototype script that produced the renders is `.scratch/2026-12-20-button-alignment/variants.py`. Its `ICONFIX` block is the icon-centring prototype, and `css/opt-c.css` is the picked volume colour.
- **Lite switch.** `src/dfsorter/browse.py:192-218` builds `#liteVerdictSwitch` with three `ShortcutHintButton`s (`src/dfsorter/widgets.py:628-679`). Its `paintEvent` centres the icon on `contents.center()`, then paints the label with `CE_PushButtonLabel` into a rect spanning the contents height. Qt's stylesheet style subtracts the rule's padding again for that label rect. With today's uneven `padding: 3px 6px 5px 6px` (`src/dfsorter/theme.py:868`), the text therefore rises 1 px more than the icon. Even with even padding, the 14 px star and trash icons sit high, because Segoe UI capitals sit below the box centre. `ShortcutHintButton` is used only in `browse.py:206`.
- **Volume.** `VolumeSlider` is built in `src/dfsorter/playback.py:410-424`. `controls.addWidget(self.mute)` is followed directly by the slider, then `addSpacing(12)` before `self.time` (P36). The stylesheet rules are `theme.py:804-813` (shared) and `theme.py:929` (`WorkAreaFrame QSlider#volume::groove:horizontal { background: %(work_border_strong)s; }`). Player icons are tinted `text_secondary` at rest and `text_primary` on hover (`widgets.py` `icon()`). Lite uses `LITE_SLATE = {**THEMES["dark"], ...}` (`theme.py:251`), so new dark tokens reach Lite.
- **Share.** `#browseClipDetails QPushButton { padding: 4px 9px 6px 9px; }` is at `theme.py:636`. At 150% it puts "Share" about 1 px above the writing line of the "H.264 MP4 · …" label in the same row. The owner checked the Export page's Export… button beside "29 ready · Estimated export" at the current shared padding, and it lines up, so it stays.
- Specs: `specs/ui-layout-guide.md` line 443 (button padding sentence, including "4/6 px in Browse Clip" and the Lite verdict segments), line 436 (volume remainder uses `work.borderStrong`), line 680 (Lite switch), and the P36 time-readout gap paragraph. Tests that touch this: `tests/test_interface_mode.py` around line 850-890 (player row: `56 <= volume.width() <= 100`, gap to time `>= 12`) and `test_working_area_styles_reapply_to_frames_and_inputs` (Lite verdict fills at `pixelColor(7, 5)`). `tests/test_lite_browse.py::test_verdict_keys_and_buttons`.

## Decisions
- Q1 Lite switch: even `padding: 4px 12px` on `#liteVerdictSwitch QPushButton`. `ShortcutHintButton.paintEvent` centres the icon vertically on the label's cap height, not the box centre: `cap_centre = contents.y() + contents.height()/2 - fm.height()/2 + fm.ascent() - fm.capHeight()/2`, using `QFontMetricsF(self.font())`, and icon top `round(cap_centre - icon_h/2)`. The label and hint painting are otherwise unchanged (owner: Q1a; recommendation taken, not clicked). The 3/5 padding made the label rise twice, and box-centred icons read high in Segoe UI and YaHei.
- Q2 Volume colour in the working area: the fill and handle follow the player icons. Handle `text_secondary`, handle hover `text_primary`. Fill is a new token `work_volume_fill` = `text_secondary` at 70% alpha (dark `#B3A1B1C0`, light `#B34F5B66`). The track is a new token `work_volume_track` (dark `#24FFFFFF`, 14% white as on the board; light `#2E4C3C8C`). It replaces `work_border_strong` in the `theme.py:929` rule (owner: Q2a). Cyan stays reserved for the timeline, and icon grey reads on any clip-tinted glass. Outside `WorkAreaFrame` (fullscreen chrome, non-glass contexts) the slider keeps its current colours.
- Q3 Volume spacing: 4 px extra on each side of the slider wherever the player row appears. That means `addSpacing(4)` between mute and slider, and the spacing before the time readout goes from 12 to 16 (owner: Q3b). The track no longer touches the speaker icon, and the P36 12 px gap is kept with the extra added to it.
- Q4 Share: revert `#browseClipDetails QPushButton` to even `padding: 5px 9px` (owner: Q4a; recommendation taken). This puts Share's label on the codec line. All other `6be63fe` padding stays, Export… included.
- Q5 Light theme: no separate owner pick. Light follows the tokens in Q2, and the executor captures Light for review (planner default; the board showed Dark only).

## Constraints
- Don't change any other button padding from `6be63fe`, the Lite switch hugging its content (`e7fd161`), the timeline, or fullscreen chrome styling.
- No local stylesheets: put the new tokens in `THEMES["dark"]` and `THEMES["light"]` in `theme.py`, and the rules in the shared stylesheet or `_working_area_rules`.
- English UI text and translations are unchanged.
- Smallest relevant tests only (AGENTS.md); UI checks in Dark unless the step says Light.

## Steps
- [ ] S1 Lite switch: `padding: 4px 12px` and the cap-height icon centring in `ShortcutHintButton.paintEvent` (Q1). Update `specs/ui-layout-guide.md` line 443 (drop the Lite verdict segments from the 1 px shift list) and line 680 (12 px sides, icons centred on the label's cap height). Check: `uv run pytest tests/test_lite_browse.py::test_verdict_keys_and_buttons "tests/test_interface_mode.py::test_working_area_styles_reapply_to_frames_and_inputs" -k "not light"` passes. A 150% native capture of the switch (rest and hover on Keep, en and zh-CN) matches the board's Q1a crops.
- [ ] S2 Volume colour (Q2): add the `work_volume_fill` and `work_volume_track` tokens. In the work-area rules, replace the groove rule and add `sub-page`, `handle` and `handle:hover` rules for `WorkAreaFrame QSlider#volume`. Update the layout guide line 436 and add the two tokens to the working-area token table. Check: a new focused test asserts the `WorkAreaFrame` stylesheet resolves the volume handle to `text_secondary` and the groove to `work_volume_track` in Dark, plus the 150% captures (Full Browse, Export, Lite Browse).
- [ ] S3 Volume spacing (Q3): `addSpacing(4)` before the slider, 16 before the time readout. Tighten the `test_interface_mode.py` gap assertion to `>= 16`, and assert the slider's left edge is at least 4 px from the mute button. Update the P36 gap sentence in the layout guide. Check: that player-row test, `-k` narrowed to Dark.
- [ ] S4 Share (Q4): `#browseClipDetails QPushButton { padding: 5px 9px; }`. Update the layout guide's "4/6 px in Browse Clip" wording. Check: a 150% capture of the Browse Clip action row (Share disabled and enabled) shows Share's label on the "H.264 MP4 · …" line.

## Acceptance checks
- [ ] The S1 and S3 pytest selections pass, plus the new S2 test, with counts recorded.
- [ ] At 150% (`QT_SCALE_FACTOR=1.5`, hidden native window with `WA_DontShowOnScreen`, `widget.grab()` only, no screen grabs), Dark: Lite Browse switch (rest, hover Keep; en and zh-CN), the Full Browse and Export player rows, Lite Browse player row and the Browse Clip Share row match the board's Q1a, Q2a, Q3b and Q4a crops in `.scratch/2026-12-20-button-volume-polish/assets/`. Captures go under `.scratch/2026-12-20-039-polish/`; `variants.py` in `.scratch/2026-12-20-button-alignment/` shows how to render and crop.
- [ ] The same player row and Lite switch in Light are captured, for the reviewer to judge the Q5 default.
- [ ] `git diff b68e5ee -- src/dfsorter/theme.py` shows no padding changes other than the `#liteVerdictSwitch` and `#browseClipDetails` rules.

## Out of scope
- Fullscreen chrome volume colours, the timeline, and any other button padding.
- Pre-existing failure `tests/test_ui.py::test_home_and_session_cards_show_compact_time_without_rebuilding` (fails on `b68e5ee` without these changes; relative-time assertion).

## Execution notes

## Review
