# P34 — First run: Lite and Dark by default, a welcome window and the Lite tour
<!-- File plans/034-first-run-welcome-and-lite-tour.md; ID P34. IDs: DFDesign standards/ids.md. -->

Status: done
Base: 5aeb48d
Created: 2026-12-18 · Approved: 2026-12-18

> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal
Owner, 2026-12-18: "newly released versions should default to system language, dark mode and LITE, and the wizard should cater to that … Both wizards can be called on demand in the settings menu." A new install:
- starts in Lite and Dark, in the system language;
- shows a welcome window that adds the first capture folder;
- can then run a spotlight tour of Lite, which Settings can start again later.

Existing users notice nothing. The Full tour is the next plan (F40). This plan prepares for it so that existing Full users never get it automatically.

## Context
- Design passes (owner picks):
  - `.scratch/2026-12-18-guided-tour/board.html` (pass 1, Q5a: the callout is anchored to its target);
  - `.scratch/2026-12-18-guided-tour-2/board.html` (pass 2, Q6b: the welcome window has no header strip; Q7b: the callout is a card with a pointer and a full ring around the target);
  - `.scratch/2026-12-18-guided-tour-3/board.html` (pass 3: the welcome sizes to its text; Q8 m1 sets the folder box geometry).
- Reference renders: `.scratch/2026-12-18-guided-tour-3/assets/{en,zh}-w-m1.png` (welcome) and `{en,zh}-library-b.png`, `{en,zh}-triage-b.png` (callouts). The painting code is `welcome2` and `spot2` in `.scratch/2026-12-18-guided-tour/render3.py`. The owner's reference screenshot is `.scratch/2026-12-18-guided-tour-3/owner-welcome-zh.png`.
- Earlier owner decisions (Q1–Q4, "recommended for all"):
  - Q1: remove the Lite/Full chooser.
  - Q2: start with a welcome window that sets up a folder.
  - Q3: existing users get no automatic tour.
  - Q4: the tours are the guide; there is no written guide.
- Today:
  - `ui.py:263–271`: on a packaged first run with an empty catalog, no source override and no valid `interface_mode`, `choose_interface()` (`ui.py:584`) asks Lite or Full.
  - Theme falls back to `light` in `ui.py:257–258`, `settings_dialog.py:303` and `theme.py:458–460`.
  - Language already defaults to system (`i18n.language_preference`).
  - Spec: `specs/dfsorter-specs-clean.md` around line 484.
- NVIDIA: `window.nvidia_root` and `folder_controller.refresh_nvidia_detection` decide when the Home NVIDIA suggestion shows (the root exists, is not dismissed and overlaps no folder). Use the same rule and the existing add action for the welcome box. "Found automatically from NVIDIA App settings" is already translated (`widgets` context).
- Settings menu: `ui.py:786` `build_settings_menu`. Lite Browse triage keys U/K/D: `browse.py:671`.

## Decisions
- Q1 First run means the existing chooser condition: `choose_first_run`, an empty catalog, no source override and no valid `interface_mode`. On first run:
  - write `interface_mode: lite`;
  - write `theme: dark` unless a theme is already saved;
  - leave `language` unset, so the system language applies;
  - delete `choose_interface()` and its strings;
  - show the welcome window once the main window is shown.

  Outside first run, nothing about defaults changes. The `light` fallbacks stay as they are, so existing settings files without a theme key keep their current look.
- Q2 Tour state lives in settings as `tour_lite_seen` and `tour_full_seen` (bools). On any startup that is not a first run, set both missing keys to `true` and save. That is how existing users never get an automatic tour, now or after the Full tour lands. On first run both stay unset until set by Q4 or Q6.
- Q3 Welcome window (pass 2 Q6b, pass 3 m1). It is a frameless modal card centered on the window, over a black dim at alpha 150/255.
  - Card: `surface_panel` fill, a 1 px `#1EFFFFFF`-style panel edge with 2 px corners, and the 12×2 px `accent.default` corner ticks at top left and bottom right. Width 520 px. All insets 16 px. Height fits the text, with no fixed blank rows.
  - From the top, with the gap before each item:
    1. title: 17 px semibold `text_primary`;
    2. description, after 10 px: 13 px `text_secondary`, wrapping;
    3. folder box, after 14 px;
    4. "Add another folder…" link, after 12 px: 13 px accent;
    5. note, after 8 px: 12 px secondary;
    6. button row, after 18 px: "Skip setup" as a text button on the left and "Start the tour" as the primary button on the right.
  - Folder box: it reaches 6 px past the text column on each side, with 12 px inner padding, a darker inset fill (`surface_control`), and the same 1 px edge and 2 px corners. Its contents:
    - When an NVIDIA root qualifies: the path (13 px semibold), an "NVIDIA" accent label, and "Found automatically from NVIDIA App settings" below. The primary "Add folder" button on the right adds it through the existing NVIDIA add path. After adding, the button becomes a disabled "Added".
    - With no NVIDIA root: the text "Choose the folder where recordings are saved." and a primary "Choose folder…" button that opens the standard add-folder flow. After adding, the box shows the added path and a disabled "Added".
  - "Add another folder…" opens the standard add-folder flow. Folder dialogs open above the welcome window.
  - "Skip setup" or Esc closes the window and sets `tour_lite_seen: true`. "Start the tour" closes it and starts the Lite tour at step 1.
- Q4 Tour engine (pass 1 Q5a and pass 2 Q7b). It is one reusable overlay widget over the main window, driven by step definitions. Each step names a page (it calls `navigate_panel`), a target-widget getter, a title and a body.
  - Dim layer: black at alpha 150, with a hole of the target's rect grown by 4 px and 2 px corners. A 2 px `accent.default` ring goes around the hole.
  - Callout card: the same card as Q3, 380–420 px wide.
    - Header strip: `surface_panel_header`, 32 px, with the title at 14 px semibold and "{n} / {total}" at 12 px secondary, right-aligned.
    - Body: 13 px secondary, wrapping.
    - Button row: "Skip tour" as a text button on the left; "Back" (neutral) and "Next" (primary) on the right. "Next" reads "Done" on the last step. Back is disabled on step 1.
    - Pointer: an 8 px triangle toward the target.
  - Placement: right of the target if it fits, else above, else below, else left. Keep a 12 px margin inside the window, and clamp the pointer to the card edge.
  - The overlay follows window resizes and page changes. Steps whose target is hidden or 0 × 0 are skipped.
  - Keys: Esc = Skip tour; Enter or Right = Next; Left = Back. Clicks outside the card do nothing. The app underneath is not interactive while the tour runs.
  - Finishing or skipping sets `tour_lite_seen: true` (or `tour_full_seen` later). Nothing else restarts a tour automatically.
- Q5 Lite tour steps. The text is impersonal (AGENTS: no "you"). Each step lists its title, then its body.
  1. Home, the library panel.
     - en: "Library". "Every clip from the capture folders appears here. Filter by verdict and game, or search by name."
     - zh: "片库". "录制文件夹中的所有片段都会显示在这里。可按结论和游戏筛选，或按名称搜索。"
  2. Browse, the preview panel.
     - en: "Preview". "Select a clip to play it here. Space plays and pauses."
     - zh: "预览". "选择片段即可在此播放。按空格键播放或暂停。"
  3. Browse, the Unsorted / Keep / Delete later control.
     - en: "Sort as clips play". "Press U, K or D: Unsorted, Keep or Delete later. Marked clips are deleted only after Delete marked… is confirmed."
     - zh: "边看边整理". "按 U、K 或 D：未整理、保留或稍后删除。已标记的片段只有在确认“删除已标记片段…”后才会删除。"
  4. Browse, the Share bar.
     - en: "Share". "Share saves the clip as an MP4 ready to post, named after its title."
     - zh: "分享". "分享会将片段保存为可直接发布的 MP4，并以标题命名。"
  5. The Games navigation tab.
     - en: "Games". "Games lists the recognized games with their codes and aliases. A clip's game sets its prefix, such as VAL."
     - zh: "游戏". "游戏页列出已识别的游戏及其代号和别名。片段的游戏决定其前缀，例如 VAL。"
  6. The FULL/LITE switch.
     - en: "More in Full". "Full adds the Review Queue, the Editing command bar and Export projects. Switch here at any time."
     - zh: "FULL 模式中的更多功能". "FULL 模式提供审阅队列、编辑命令栏和导出项目。可随时在这里切换。"

  The tour ends on Home.
- Q6 Settings menu: in Lite, add "Guided tour" (zh "功能导览") just above "Reset window and panes". It starts the Lite tour at step 1, without the welcome window, and sets `tour_lite_seen: true` when finished or skipped. In Full the entry is absent until the Full tour exists (F40).
- Q7 Other strings (zh):
  - "Welcome to DFSorter" → "欢迎使用 DFSorter"
  - "Add the folder where recordings are saved. Clips are read in place; source files are never modified." → "添加存放录像的文件夹。片段在原位置读取，源文件不会被修改。"
  - "Add folder" → "添加文件夹"
  - "Added" → "已添加"
  - "Choose the folder where recordings are saved." → "选择存放录像的文件夹。"
  - "Choose folder…" → "选择文件夹…"
  - "Add another folder…" → "添加其他文件夹…"
  - "Language, theme and Full mode can be changed later in Settings." → "语言、主题和 FULL 模式可稍后在设置中更改。"
  - "Skip setup" → "跳过设置"
  - "Start the tour" → "开始导览"
  - "Skip tour" → "跳过导览"
  - "Back" → "上一步"
  - "Next" → "下一步"
  - "Done" → "完成"
  - "{n} / {total}" stays untranslated.

  Reuse existing translations where the source and context already match. Mark any other new string `unfinished` and list it under Follow-ups.

## Steps
- [x] S1 Defaults and state (Q1, Q2). Remove the chooser. — check: offscreen tests (Dark) covering these cases:
  - first run writes `interface_mode: lite` and `theme: dark` with no language key, and requests the welcome window;
  - a first run with a saved theme keeps that theme;
  - a populated catalog or a valid mode gets no welcome and has both tour keys set to `true`;
  - a source override gets no welcome.

  Update or remove the chooser tests (grep `choose_interface`).
- [x] S2 Tour engine (Q4). — check: tests on a stub window with three steps cover:
  - Next, Back, Skip and Done, and the keys;
  - a skipped hidden target;
  - each placement fallback (right, above, below, left) staying inside the window;
  - the hole following a resize;
  - `tour_*_seen` written on finish and on skip.
- [x] S3 Welcome window (Q3). — check: tests for the NVIDIA box (add → "Added"), the no-NVIDIA box, "Add another folder…", Esc and Skip (no tour, seen set), and Start (the tour begins at step 1). A Dark `widget.grab()` of both variants in en and zh_CN, compared with the m1 reference renders: same structure, insets and alignment.
- [x] S4 Lite tour and Settings entry (Q5, Q6). — check: a test that walks all six steps on a populated Lite window, asserting the page and that the target is ringed. Another walks them on an empty library and asserts that no step crashes, skipping hidden targets. A test that the Settings entry exists only in Lite.
- [x] S5 Translations (Q5, Q7). — check: the `.ts` diff; a zh_CN capture of the welcome window and of steps 1, 3 and 6.
- [x] S6 Spec and guide. Rewrite the first-run paragraph in `specs/dfsorter-specs-clean.md` (around line 484), and add the welcome window and tour overlay to `specs/ui-layout-guide.md`. — check: diff review.
- [x] S7 Evidence. Dark captures of the welcome window (NVIDIA and plain) and all six steps, in en and zh_CN, at 1400×950 and 1000×700, in `.scratch/2026-12-18-034-tour/`, with `notes.txt`. Use `widget.grab()` only. — check: no clipped text, and every callout is inside the window.

## Acceptance checks
- [x] S1–S7 checks pass.
- [x] Owner: a fresh first run of DFSorter Dev (an empty temporary root; `DFSORTER_INTERFACE` unset) in English and Chinese, then the Guided tour from Settings. Accepted 2026-12-18.

## Out of scope
- The Full tour and its first-open trigger (F40), a written guide, Light-mode tuning of the overlay, and any change for existing users other than Q2's flags.

## Execution notes

Baseline: 8f0ec59, 2026-12-18. Worktree clean; only plan and index differ from 5aeb48d. `uv run pytest tests/test_interface_mode.py -k 'first_run or chooser' -q` → 2 passed, 42 deselected. Welcome and tour do not exist at baseline.
- S1: d2fb7bc, `uv run pytest tests/test_interface_mode.py -k 'first_run or startup_migrates or source_override_is_not_saved' -q` → 6 passed, 41 deselected.
- S2: cf49222, `uv run pytest tests/test_onboarding.py -q` → 8 passed.
- S3: 1d41e48, `uv run pytest tests/test_onboarding.py -k welcome -q` → 5 passed, 8 deselected. The bilingual reference comparison is recorded with S7 after the translations land.
- S4: 45b4646, `uv run pytest tests/test_onboarding.py tests/test_interface_mode.py -k 'onboarding or first_run or startup_migrates or source_override_is_not_saved' -q -x` → 23 passed, 41 deselected.
- S5: ec40dac, reviewed TS changes and compiled the catalog with Qt lrelease. Chinese native widget grabs verified the welcome and steps 1, 3, and 6; final paths are under Evidence.
- S6: 14c5167, reviewed both specification diffs and ran `git diff --check` successfully.
- S7: 9d1574f, native `uv run python .scratch/2026-12-18-034-tour/capture.py <en|zh_CN> --native [--small]` produced 32 Dark grabs across both languages and sizes with no clipping or out-of-window cards.

Final acceptance at 9d1574f: `uv run pytest tests/test_onboarding.py tests/test_interface_mode.py tests/test_ui.py -k 'onboarding or first_run or startup_migrates or source_override_is_not_saved or nvidia_home_add_dark or nvidia_home_dismiss_persists_dark or nvidia_home_migration_overlap_and_moved_root_dark or folder_mapping_save_add_dark' -q` → 28 passed, 443 deselected. `git diff --check 5aeb48d..HEAD` → no whitespace errors. Chooser source/test/TS search → no matches.
Evidence: `.scratch/2026-12-18-034-tour/notes.txt` and `{en,zh_CN}-{1400x950,1000x700}-{welcome-nvidia,welcome-plain,step-1…step-6}.png` in the same directory.
Follow-ups: The owner’s English and Chinese DFSorter Dev acceptance walkthrough is pending.
Blocked: None.
Summary: First-run defaults, the welcome capture-folder flow, the reusable spotlight and the Lite Settings action are implemented. The bilingual reference comparison ran after S5 so the native captures used the final strings. Native grabs supplied Chinese font rendering and real playback, while focused offscreen tests covered behavior and settings persistence.

### Response to R1 — 2026-12-18
- R1-A [must] fixed in b0ee08b. The welcome and tour cards share the panel painter for both arms of each outer-corner tick. Check: `uv run pytest tests/test_onboarding.py -k accent_ticks -q` → 2 passed, 17 deselected. Both cases failed before the fix.
- Evidence: refreshed both welcome variants and all six steps at 1400×950 in English and Chinese, plus the cited 1000×700 English walkthrough, under `.scratch/2026-12-18-034-tour/`. The native `capture.py` runs passed their card bounds and text fit checks.

### Response to R3 — 2026-12-18
- R3-A [must] fixed in 2fb4fc4. Both welcome path states reuse Home's `FolderPathLabel` for one-line middle elision, a visible folder name, and the full-path tooltip. The NVIDIA badge follows the path on the same line. `uv run pytest tests/test_onboarding.py -k welcome_folder -q` → 4 passed, 17 deselected.
- R3-B [must] fixed in dd47051. Updated the Games step in English and Simplified Chinese. The specs did not quote the old body. `uv run pytest tests/test_onboarding.py -k 'welcome or walks_real_pages' -q` → 10 passed, 11 deselected.
- Evidence: `uv run python .scratch/2026-12-18-034-tour/capture_r3.py <en|zh_CN> --native [--small]` → 10 native Dark grabs. The `r3-*` images show the NVIDIA and added-folder paths at both sizes and the updated Games step at 1400×950 in both languages. The probe checked one-line path height, elision, final folder name, full tooltip, translated Games copy, and text fit.

### Response to R5 — 2026-12-18
- R5-A [must] and addendum fixed in eef14b0. A native probe followed the fresh-root setup from the owner walkthrough with an isolated catalog and a generated clip. In the same Dark Lite window, mpv reported LoadedMedia and returned a 640×360 frame both during and after the tour. The native window capture was blank in the spotlight and showed the frame in ordinary Browse. The overlay covered the native child surface. The tour now composites mpv's actual paused frame at the video surface geometry, waits for the selected clip's load before presenting the preview step, and keeps the normal empty preview for an empty library. `uv run pytest --desktop -m desktop tests/test_ui.py -k lite_tour_composites_rendered_browse_frame -q` → 1 passed, 407 deselected, including comparisons of the painted pixels to the video frame.
- R5-B [must] fixed in 9a5e02f. Added Lite's Built in source label, title-field note and Games tooltip in both languages, with Full retaining Config file. Updated the main spec and UI layout guide. `uv run pytest tests/test_interface_mode.py -k 'lite_game_identities or full_game_config_source' -q` → 2 passed, 46 deselected.
- R5-C [must] fixed in eef14b0. The tour note follows whether the thumbnail cache has queued or running work and appears on library or Browse steps. `uv run pytest tests/test_onboarding.py tests/test_thumbnails.py -k 'onboarding or queue_prioritizes' -q` → 23 passed, 8 deselected.
- Evidence under `.scratch/2026-12-18-034-tour/`: `r5-tour.png` and `r5-no-tour.png` show the baseline comparison. The native Chinese probe saved and checked `r5-zh_CN-step-2-frame.png`, `r5-zh_CN-lite-games.png` and `r5-zh_CN-step-1-thumbnails.png` before returning exit code 1 during shutdown without a diagnostic.

## Review

### R1 — 2026-12-18
Verdict: fix needed
Reviewed: 8f0ec59..f931df4
Checks run:
- The focused tests (28 passed), the lrelease compile, `git diff --check` and the chooser search: accepted from Execution notes.
- Diff review of `ui.py` against Q1, Q2 and Q6. First run writes `lite`, leaves an existing theme in place and writes `dark` otherwise. Other starts set any missing `tour_*_seen` keys to `true`. The `light` fallback still applies afterwards. The chooser is gone. "Guided tour" is added in Lite only (reviewer).
- Diff review of `folder_controller.py`: `suggested_nvidia_root` factors out the existing rule, and `add_folder` takes `dialog_parent` and `on_added` (reviewer).
- Captures `zh_CN-1400x950-welcome-nvidia.png`, `en-1400x950-welcome-plain.png`, `en-1000x700-step-3.png` and `zh_CN-1400x950-step-6.png` match the pass 2 and 3 references:
  - the folder box text starts 6 px in from the paragraph column;
  - the title gap and the text-fitted height are right;
  - the callout carries a pointer and the target a ring, and the callout stays inside the window at 1000×700.
  (reviewer)
Findings:
- **R1-A** [must] `onboarding.py:48–49`: the card draws only the horizontal arm of each corner tick, inset 1 px (`fillRect(1, 1, 12, 2)` and `fillRect(w - 13, h - 3, 12, 2)`). Q3 and Q4 require the panel's L-shaped ticks: 12×2 plus 2×12 at the top-left and bottom-right outer corners, exactly as in `widgets.py:359–362`. That is the cyan-corner look the owner asked for. A 4× crop of `en-1400x950-welcome-plain.png` at the top-left shows a lone 12 px bar. Reuse the panel's drawing, through a shared helper if practical, for the welcome card and the tour callout. Check: add a pixel assertion on a grabbed card that both arms are accent-colored at each corner, then recapture the welcome (both variants) and one step per language at 1400×950.

### R2 — 2026-12-18
Verdict: pass
Reviewed: 1ae292b..8b18131
Checks run:
- The two Dark pixel cases (failing before the fix, passing after it) and the 24 refreshed native grabs: accepted from Execution notes.
- Diff review: `paint_panel_corner_ticks` in `widgets.py` is now shared by `PanelFrame` and `OnboardingCard`. It draws 12×2 and 2×12 at the outer top-left and bottom-right corners with antialiasing off. The panels' own drawing is unchanged (reviewer).
- A 6× crop of `en-1400x950-welcome-plain.png` shows the L-shaped tick at the corner. `zh_CN-1400x950-step-1.png` shows both L ticks on the callout and the ring around the library (reviewer).
Earlier findings:
- R1-A [must] fixed (b0ee08b).
Findings: none new. Owner check left: a fresh first run in English and Chinese, then the Guided tour from Settings.

### R3 — 2026-12-18 (owner walkthrough)
Verdict: fix needed
Reviewed: the owner's first-run walkthrough (`.scratch/2026-12-18-first-run/first_run.py`); screenshot `.scratch/2026-12-18-first-run/owner-welcome-wrap.png`
Findings:
- **R3-A** [must] The welcome folder box wraps the NVIDIA path at spaces: "E:\2. Library\Recordings\NVIDIA" breaks after "2.", which pushes the NVIDIA tag down. The owner accepted this fix:
  - keep the path on one line;
  - when it doesn't fit, elide it from the middle and keep the final folder name, reusing Home's `FolderPathLabel` behavior;
  - put the full path in the tooltip;
  - keep the NVIDIA tag directly after the path on the same line;
  - apply the same one-line rule to the added-folder path in the no-NVIDIA variant.

  Check: a Dark test with a long multi-space path asserts one text line (label height equals one line) and that the final component is visible. Recapture both welcome variants in en and zh_CN at 1400×950 and 1000×700 with that path.
- **R3-B** [must] Owner decision, option a: keep the Games tab and the step, and rewrite step 5's body. It replaces Q5 step 5. The title stays "Games" / "游戏".
  - en: "Games lists every game DFSorter recognizes, built in or learned from capture folders. A game's code is the prefix on its clips, such as VAL. A learned game's code can be changed, or the game merged into another."
  - zh: "游戏页列出 DFSorter 识别的所有游戏，包括内置游戏和从录制文件夹中识别的游戏。游戏代号是其片段的前缀，例如 VAL。识别出的游戏可以修改代号，或合并到其他游戏。"

  Update the `.ts` entry, and the spec text if it quotes the old body. Check: recapture step 5 in en and zh_CN at 1400×950.

### R4 — 2026-12-18
Verdict: pass
Reviewed: 7ee299b..04d7a1f
Checks run:
- The ten focused tests and the ten native Dark captures: accepted from Execution notes.
- Diff review: the welcome path now uses `FolderPathLabel` (one line, elided from the middle, full path in the tooltip, width capped at its natural text width) with the NVIDIA tag beside it. The no-NVIDIA prompt is a separate wrapping label that is hidden once a path is set. Step 5's body and `.ts` entry carry the owner's text (reviewer).
- `r3-en-1400x950-welcome-nvidia.png` and `r3-zh_CN-1000x700-welcome-nvidia.png`: the long multi-space path stays on one line ("E:\2. Library\Game Recor…r Capture Folders\NVIDIA"), with the final folder name and the NVIDIA tag on the same row. `r3-zh_CN-1400x950-step-5.png` shows the new Games text with the tab ringed (reviewer).
Earlier findings:
- R3-A [must] fixed (2fb4fc4).
- R3-B [must] fixed (dd47051).
Findings: none new. Owner check left: rerun `.scratch/2026-12-18-first-run/first_run.py` (en, zh_CN) and the Guided tour.

### R5 — 2026-12-18 (owner walkthrough 2)
Verdict: fix needed
Reviewed: the owner's second first-run walkthrough (zh_CN). Screenshot: `.scratch/2026-12-18-first-run/owner-tour-no-video.png`
Findings:
- **R5-A** [must] During the Lite tour, the Browse preview never shows video. Step 2 rings the preview, a clip is selected and the time reads 01:19 / 01:59, but the surface shows only the working-area glass. Library thumbnails load normally. First find the cause, and record whether the video also fails with no tour running in the same fresh-root window (`.scratch/2026-12-18-first-run/first_run.py`):
  - if the native mpv surface is covered or hidden by the overlay, keep it visible inside the hole and dim the rest without hiding it;
  - if the overlay's input blocking or event filter stops the player from loading, let player and timer events through and block only user input.

  Check: a desktop test (`uv run pytest --desktop -m desktop`, Dark) that starts the tour on a populated Lite window with a real fixture video, reaches step 2, and asserts that the player reports a loaded, rendered frame (the same signal the existing desktop playback tests use). Add a native capture of step 2 showing the frame.
- **R5-A addendum** (owner): at step 2 the preview must look the way real Browse does when it opens a clip. A paused first frame, or the current frame, of the selected clip is enough; it does not have to play. It must never be the bare working-area glass while a clip is selected. With an empty library there is no clip, and the empty preview is correct.
- **R5-B** [must] Owner decision, option a: plain wording for the Lite Games page. Lite only; Full keeps "Config file".
  - The `config` game source reads "Built in" (zh "内置") in Lite, both in the Games list row tags and in the identity pane's Source row. NVIDIA and Folder are unchanged.
  - In Lite, the note on YAML-backed games, "Game fields are edited in Full mode.", becomes "Built-in games include title fields, which are edited in Full mode." (zh "内置游戏包含标题字段，可在 FULL 模式下编辑。").
  - The Lite Games navigation tab gets the tooltip "Every game DFSorter recognizes. Built-in games are edited in Full mode." (zh "DFSorter 识别的所有游戏。内置游戏可在 FULL 模式下编辑。").
  - Update the spec's Lite Games paragraph (`specs/dfsorter-specs-clean.md`, around line 510).

  Check: a Dark Lite test of the three strings, the Full source still reading "Config file", and a zh_CN capture of Lite Games.
- **R5-C** [must] Thumbnails on a fresh library generate one at a time, so during the tour the library and preview look unfinished. Owner: either show a frozen stand-in or put a note in the area. Decision: a note. While thumbnail generation is still pending (the thumbnail cache has queued or running work) on a tour step that targets the library or Browse, the callout body gets one more muted line: "Thumbnails are still being generated and appear one by one." (zh "缩略图仍在生成，会逐个显示。"). The line disappears on later steps once nothing is pending. No fake content. Check: tests with the cache pending and idle, and a zh_CN capture of step 1 with the line.

### R6 — 2026-12-18
Verdict: pass
Reviewed: 984b0b8..6b938bd
Checks run:
- The desktop pixel test for the composited frame, the two wording tests and the 23 tour and thumbnail checks: accepted from Execution notes.
- Diff review of `onboarding.py`: the overlay covers the native mpv window, so step 2 now waits for the selected clip's load and paints mpv's real paused frame (`media.frame_image()`) at the video surface before dimming. An empty library keeps the empty preview. Playback errors and load timeouts clear `awaiting_frame` and emit `loading_finished` (`playback.py:876–883`), so the step cannot hang. The thumbnail note follows `thumbnails.pending` on library and Browse steps (reviewer).
- Captures:
  - `r5-zh_CN-step-2-frame.png`: the video frame shows inside the ring, and the note is in the callout;
  - `r5-zh_CN-step-1-thumbnails.png`: the note is on step 1;
  - `r5-zh_CN-lite-games.png`: the list tags and the Source row read 内置, with the new note.
  (reviewer)
Earlier findings:
- R5-A and its addendum [must] fixed (eef14b0).
- R5-B [must] fixed (9a5e02f).
- R5-C [must] fixed (eef14b0).
Findings:
- **R6-A** [note] The scratch capture probe exited with code 1 during shutdown, after saving and checking its images. It is a scratch-only script and has no effect on the app.
Owner check left: rerun `.scratch/2026-12-18-first-run/first_run.py` (en, zh_CN) and the Guided tour.
