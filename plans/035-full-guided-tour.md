# P35 — The Full guided tour
<!-- File plans/035-full-guided-tour.md; ID P35. IDs: DFDesign standards/ids.md. -->

Status: done
Base: a237896
Created: 2026-12-18 · Approved: 2026-12-18

> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal
Owner, 2026-12-18: "The FULL version, when first opened, should open the FULL wizard. Both wizards can be called on demand in the settings menu." and "after this one finishes and is accepted, go for it."
- The first time Full opens on an install that has not seen it, a 6-step spotlight tour of Full starts on its own.
- Full's Settings menu offers "Guided tour" to run it again.
- Existing users never get it automatically, because P34 Q2 already marked their tours as seen.

## Context
- The P34 engine (`src/dfsorter/onboarding.py`, done and accepted):
  - `TourStep(page, target getter, title, body)`, `TourOverlay(window, steps, mode=..., end_page=...)` and `lite_tour_steps`;
  - the callout card (Q7b), placement, keys, and target skipping;
  - the thumbnail note (`thumbnails.pending`);
  - the Browse preview frame compositing from P34 R5-A: the overlay covers the native mpv window, so the tour paints mpv's paused frame (`media.frame_image()`) at the video surface.
- P34 Q2: `tour_full_seen` stays unset on first run and is `true` for existing installs. `Window.start_lite_tour` and the Lite-only Settings entry are in `ui.py` (`build_settings_menu`).
- Full targets:
  - Review Queue page: the content panel and `window.session_create_button` ("Start review (N)", `session_page.py:336`). With a review running, the "End review" button (`session_page.py:286`) takes its place.
  - Editing page: the command bar with its field chips, and the Keep / Discard / Pending buttons. The Editing tab is unavailable with no review.
  - Export page: the project selector and `export_button` ("Export…", `project_workspace.py:426`).
  - Games page: the Config editor's "Fields" tab (`config_editor.py:1111`).
- The P34 boards set the look: `.scratch/2026-12-18-guided-tour/assets/{en,zh}-full-3-command.png` is the pass 1 mock of the Full command-bar step (its callout style is superseded by Q7b).

## Decisions
- Q1 Trigger. After the main window is shown in Full, start the Full tour once when all of these hold:
  - `tour_full_seen` is unset;
  - this is not a P34 first run (Lite);
  - there is no `DFSORTER_INTERFACE` source override;
  - no other tour or welcome is open.

  No welcome window. Finishing or skipping writes `tour_full_seen: true` (P34 Q4). For a fresh install this means the first switch to Full shows it after the restart.
- Q2 Settings: in Full, add "Guided tour" (zh "功能导览") just above "Reset window and panes", as in Lite. It starts the Full tour at step 1. Each mode offers only its own tour.
- Q3 Steps. The text is impersonal. The tour ends on Home. Each step lists its title, then its body.
  1. Review Queue page, the content panel.
     - en: "Review Queue". "Review Queue shows progress for each game. The library filters on the left choose which clips go into the next review."
     - zh: "审阅队列". "审阅队列按游戏显示进度。左侧的片库筛选决定哪些片段加入下一次审阅。"
  2. Review Queue page, `session_create_button`, or the End review button when a review is running.
     - en: "Start a review". "Start review sends the filtered clips to Editing, one at a time. End review closes the queue; verdicts already given are kept."
     - zh: "开始审阅". "开始审阅会将筛选出的片段逐个送入编辑。结束审阅会关闭队列；已给出的结论会保留。"
  3. Editing page, the command bar and field chips together, as one ring around both rows.
     - en: "Command bar". "Type fields and a title in one line, for example 1v4 3k jett vandal -- mainline. The chips below show which fields are still missing."
     - zh: "命令栏". "在一行中输入标注和标题，例如 1v4 3k jett vandal -- mainline。下方的标签显示仍缺少的字段。"
     - With no review running, the step instead targets the Editing navigation tab on the Review Queue page.
       - en: "Editing opens once a review starts. Its command bar takes fields and a title in one line."
       - zh: "开始审阅后即可使用编辑页。其命令栏可在一行中输入标注和标题。"
  4. Editing page, the Keep / Discard / Pending buttons. The step is skipped when no review is running.
     - en: "Verdicts". "Keep, Discard or Pending sets the verdict. Shift+Enter applies it and moves to the next clip."
     - zh: "结论". "保留、舍弃或待定用于设置结论。按 Shift+Enter 应用结论并进入下一个片段。"
  5. Export page, the project selector and Export… together.
     - en: "Export". "Export copies a project's clips into its folder, named after their titles. Choose a project here, then Export…."
     - zh: "导出". "导出会将项目中的片段复制到其文件夹，并以标题命名。在此选择项目，然后点击“导出…”。"
  6. Games page, the "Fields" tab of the Config editor.
     - en: "Game fields". "Each game's fields set what the command bar accepts, such as agent or map, with their values and short prefixes. They are edited here and saved in configs/games."
     - zh: "游戏字段". "每个游戏的字段决定命令栏接受的内容，例如 agent 或 map，以及对应的值和简短前缀。可在此编辑，并保存在 configs/games 中。"

  Reuse existing translations where the source and context match ("Review Queue", "Export"). Mark any other new string `unfinished` and list it under Follow-ups.
- Q4 Native video. Generalize the P34 R5-A compositing. On every step, the overlay paints the current paused frame of every visible player (Browse, Editing, Export) at its video surface, both inside the hole and under the dim. A selected clip's video area therefore never shows as blank glass during the tour. Steps whose page shows a player wait for its load, as Browse step 2 already does; errors and timeouts still advance. An empty library keeps the empty player.
- Q5 Multi-widget targets (steps 3 and 5): the hole is the united rect of the listed widgets, using the same 4 px margin and ring. Add this to the engine in general form: a step target may return a list of widgets.

## Steps
- [x] S1 Engine: multi-widget targets (Q5) and all-player frame compositing (Q4). — check: unit tests for the united hole, and a desktop test (`uv run pytest --desktop -m desktop`, Dark) that on a Full window with a fixture video the Editing step paints the player's frame. Model it on P34's `lite_tour_composites_rendered_browse_frame`.
- [x] S2 Full steps, trigger and Settings entry (Q1–Q3). — check: Dark offscreen tests:
  - the trigger fires once with `tour_full_seen` unset and not otherwise (existing install, source override, P34 first run);
  - all six steps run with a review running;
  - with no review, step 3 switches to its fallback and step 4 is skipped;
  - finish and skip write `tour_full_seen: true`;
  - the Settings entry exists in Full and starts the Full tour.
- [x] S3 Translations (Q3). — check: the `.ts` diff, and lrelease compiles.
- [x] S4 Spec and guide. Add the Full tour to `specs/dfsorter-specs-clean.md`, next to the P34 Lite tour paragraph, and to `specs/ui-layout-guide.md` if it adds any layout rule. — check: diff review.
- [x] S5 Evidence. Native Dark `widget.grab()` captures, saved in `.scratch/2026-12-18-035-full-tour/` with `notes.txt`:
  - all six steps with a review running, in en and zh_CN, at 1400×950 and at the Full minimum width (about 955 px en, 923 px zh_CN; use 1000×700);
  - steps 3 and 4 with no review, in en and zh_CN at 1400×950.

  Check: no clipped text, every callout inside the window, and video frames visible on the Editing and Export steps.

## Acceptance checks
- [x] S1–S5 checks pass.
- [x] Owner: on a fresh root (`.scratch/2026-12-18-first-run/first_run.py`), switch to Full and restart, and the Full tour appears once. Settings → Guided tour runs it again, in English and Chinese. Accepted 2026-12-18.

## Out of scope
- Changes to the Lite tour or the welcome window, Light-mode tuning, and Full tours for the dialogs.

## Execution notes

Baseline: `87c1f84`, 2026-12-18. Clean worktree, with only the plan and index changed since `a237896`. `uv run pytest tests/test_onboarding.py -k 'guided_tour_settings_action or walks_real_pages'` → 4 passed, 18 deselected. `uv run pytest 'tests/test_interface_mode.py::test_first_run_defaults[None]' 'tests/test_interface_mode.py::test_existing_startup_migrates_tour_flags[valid_mode]'` → 2 passed.

Deviation approved by the coordinator: first run saves both tour flags as false. This amends P34 Q2 and P35 Q1, since missing flags would otherwise be migrated to true on the first restart. Full triggers on explicit false. No P34 build shipped. The first-run harness will relaunch against the same isolated root.

- S1: `b0d6895`. `uv run pytest tests/test_onboarding.py -k 'test_tour_hole or test_lite_tour_walks_real_pages'` → 4 passed, 19 deselected. `uv run pytest --desktop -m desktop tests/test_ui.py -k 'tour_composites_rendered'` → 2 passed, 407 deselected.
- S2: `f2403a4`. `uv run pytest tests/test_onboarding.py tests/test_interface_mode.py -k 'full_tour or guided_tour_settings_action or (first_run_defaults and None) or (existing_startup_migrates_tour_flags and valid_mode)' -q` → 10 passed, 67 deselected.
- S3: `814003c`. Reviewed the TS diff, and `uv run pyside6-lrelease i18n/dfsorter_zh_CN.ts -qm .scratch/2026-12-18-035-full-tour/dfsorter_zh_CN.qm` generated 1,232 translations, 1,221 finished and 11 unfinished, with no warnings.
- S4: `5929df2`. Reviewed the spec and layout-guide diffs against Q1–Q5. `git diff --check` found no whitespace errors.
- S5: Captured 28 native Dark images at `5929df2` with `uv run python .scratch/2026-12-18-035-full-tour/capture.py en` and the same command with `zh_CN`. All callouts fit with unclipped text. Frame samples matched the fixture in Editing and Export. The no-review sequence jumped from step 3 to step 5 in both languages.

Final acceptance at `5929df2`: `uv run pytest tests/test_onboarding.py tests/test_interface_mode.py -k 'test_tour_hole or test_lite_tour_walks_real_pages or full_tour or guided_tour_settings_action or (first_run_defaults and None) or (existing_startup_migrates_tour_flags and valid_mode)' -q` → 14 passed, 63 deselected. `uv run pytest --desktop -m desktop tests/test_ui.py -k 'tour_composites_rendered' -q` → 2 passed, 407 deselected. Native evidence, lrelease and spec checks above passed. `git diff --check a237896..HEAD` found no whitespace errors.

Evidence: `.scratch/2026-12-18-035-full-tour/notes.txt` and the 28 PNGs beside it. The first-run harness now supports `--keep` and uses it for native restart against the same isolated root. Its CLI help was checked. The automatic restart sequence is covered in the offscreen integration test, and the owner’s native walkthrough is pending.

Follow-ups: Review the 11 unfinished zh-CN strings in the `onboarding` context (four titles and seven bodies, including the no-review fallback). The catalog contains the Chinese copy approved in P35.

Blocked: None.

Summary: Full now opens its own tour on the first eligible startup and offers replay through Settings. The approved startup deviation stores explicit false flags on a fresh Lite run. A no-review tour highlights the Editing tab and skips verdicts. The shared overlay composites paused frames at their native surface positions. An unrelated uncommitted root README edit appeared during execution and was left untouched.

### Response to R2 — 2026-12-18

- R2-A [must] fixed in `cd93308`. The Editing tour starts once after a clip loads outside another tour, skips the review queue in single-clip Editing, stays on Editing when dismissed, and replays from Settings while Editing is open. The startup migration initializes an absent `tour_editing_seen` flag to true on existing installs and false on first run.
- R2 deviation approved by the coordinator. Full step 4 and the review Editing tour now explain that Shift+Enter retains Discard or keeps an eligible clip and moves to the next pending clip. Single-clip Editing uses the approved verdict copy for saving and returning and Projects copy for saving membership changes with the clip.
- R2-B [must] fixed in `cd93308`. All three tours end with a Settings cog callout on their destination page.
- R2-C [must] fixed in `cd93308`. Full steps 3 and 4 and the disabled-Editing fallback show the muted Editing-tour hint.
- Checks at `cd93308`: `uv run pytest tests/test_onboarding.py tests/test_interface_mode.py -k 'full_tour or lite_tour or editing_tour or guided_tour_settings or (first_run_defaults and None) or (existing_startup_migrates_tour_flags and valid_mode)' -q` → 15 passed, 65 deselected. `uv run pytest --desktop -m desktop tests/test_ui.py -k 'tour_composites_rendered' -q` → 2 passed, 407 deselected. Ruff passed for all four changed Python files. `git diff --check` and the spec diff review passed.
- `uv run pyside6-lrelease i18n/dfsorter_zh_CN.ts -qm .scratch/2026-12-18-035-full-tour/r2/dfsorter_zh_CN.qm` → 1,245 finished, 0 unfinished. Both `uv run python .scratch/2026-12-18-035-full-tour/r2/capture.py en` and the same command with `zh_CN` passed. The 38 native Dark captures and `notes.txt` are in `.scratch/2026-12-18-035-full-tour/r2/`.

## Review

### R1 — 2026-12-18
Verdict: pass
Reviewed: a237896..430b346, plus reviewer edits in fb64723
Checks run:
- The 14 Dark offscreen tests, the 2 native desktop frame tests, lrelease and the 28 native captures: accepted from Execution notes.
- Diff review of the first-run flag deviation: the first run writes `tour_lite_seen: false` and `tour_full_seen: false`, the migration fills only missing keys, and Full triggers on an explicit false. This amends P34 Q2 as approved. Also reviewed the multi-widget hole, all-player frame compositing, the no-review fallback, the Full Settings entry, and the harness `--keep` restart (reviewer).
- Captures `zh_CN-1400x950-step-3.png` (the command bar and chips ringed, the Editing frame visible under the dim) and `en-1000x700-step-5.png` (the Export selector and button ringed, the frame visible, the callout inside the window) (reviewer).
- After the reviewer edits: `uv run pytest tests/test_onboarding.py -k "full_tour or guided_tour_settings_action"` → 8 passed, and lrelease → 1,232 finished, 0 unfinished (reviewer).
Findings:
- **R1-A** [note, fixed by the reviewer in fb64723] Step 2 said Start review sends "the filtered clips". A review actually starts from the chosen scope. The text now reads "Choose a scope (Selected, First N or All pending clips), then Start review sends those clips to Editing, one at a time. …" (zh "选择范围（所选、前 N 个或全部待定片段），然后开始审阅会将这些片段逐个送入编辑。…"). Step 5's "then Export…." became "then select Export….".
- **R1-B** [note, fixed by the reviewer in fb64723] The 11 onboarding entries were left `unfinished` for the planner. They are confirmed with the Q3 zh, so 0 unfinished remain. The ruff I001 in `tests/test_onboarding.py` is fixed as well.
Owner check left: a fresh root via `.scratch/2026-12-18-first-run/first_run.py`, then switch to Full; after the restart the Full tour appears once. Then Settings → Guided tour, in English and Chinese.

### R2 — 2026-12-18 (owner walkthrough)
Verdict: fix needed
Reviewed: the owner's response to R1 ("mostly accept")
Findings:
- **R2-A** [must] Editing tour. Owner: "add an editing guide the first time the editing panel is reached, which overloads the guide button in the settings dropdown to show the editing as well while the user is in that panel."
  - **Flag:** add `tour_editing_seen`. The first run writes it as `false`, next to the other two flags. The startup migration sets a missing key to `true`, so existing installs never get it automatically (P34 Q2 rule).
  - **Trigger:** in Full, the first time the Editing page is shown with a clip loaded (a review or single-clip **Edit clip…**) while `tour_editing_seen` is `false` and no other tour or the welcome window is open. Navigation inside a running Full tour does not count. If Editing is reached while another tour runs, nothing starts. The next time the user opens Editing outside a tour, the trigger checks again. Finishing or skipping writes `tour_editing_seen: true`. The tour stays on Editing at the end.
  - **Settings:** the existing "Guided tour" entry keeps its label. In Full, when the current page is Editing, it starts the Editing tour; otherwise it starts the Full tour. Lite is unchanged.
  - **Steps** (Editing page, each with a title and then a body):
    1. The player, with its seek bar and controls.
       - en: "Player". "Space plays and pauses. I and O set the In and Out points of the clip."
       - zh: "播放器". "按空格键播放或暂停。按 I 和 O 设置片段的入点和出点。"
    2. The command bar and field chips.
       - en: "Command bar". "Type fields first, such as 3k jett vandal, then -- and the working title, and optionally another -- and a description. Enter saves the command; the chips show which fields are still missing."
       - zh: "命令栏". "先输入字段，例如 3k jett vandal，然后输入 -- 和暂定标题，还可以再输入 -- 和描述。按 Enter 保存命令；标签显示仍缺少的字段。"
    3. The Keep / Discard / Pending buttons.
       - en: "Verdicts". "Keep, Discard or Pending sets the verdict. Shift+Enter applies it and moves to the next clip."
       - zh: "结论". "保留、舍弃或待定用于设置结论。按 Shift+Enter 应用结论并进入下一个片段。"
    4. The rating stars.
       - en: "Rating". "Click a star to rate the clip from 1 to 5, or type R1 to R5 in the command bar. Right-click or x clears the rating."
       - zh: "评分". "单击星形为片段评 1 到 5 分，或在命令栏中输入 R1 到 R5。右键单击或点击 x 可清除评分。"
    5. The Projects menu button.
       - en: "Projects". "Projects adds the clip to projects for Export. Right-click a project to collect newly kept clips into it automatically."
       - zh: "项目". "“项目”可将片段加入用于导出的项目。右键单击项目，可自动收集之后保留的片段。"
    6. The left queue list.
       - en: "Review queue". "The queue lists the clips in this review and the current position."
       - zh: "审阅队列". "队列列出本次审阅中的片段及当前位置。"
    7. The closing step (R2-B).

    Before writing each step, check its claim against the code and `specs/dfsorter-specs-clean.md`, for example tags, `R1`–`R5` and right-click to clear. If a claim does not match, stop and ask with the evidence. In single-clip **Edit clip…** there is no queue, so skip step 6 there.
- **R2-B** [must] Closing step for every tour. Owner: "after both the lite and full guides, add a message pointing at the settings cog and dropdown that the user can revisit this at any time." Add a final step targeting `window.settings_button` (the cog) to the Lite, Full and Editing tours. The Lite and Full tours show it on Home; the Editing tour shows it on Editing. The title is "Revisit any time" (zh "随时回顾").
  - Lite body: "Settings → Guided tour replays this tour at any time." (zh "可随时通过“设置 → 功能导览”再次查看本导览。")
  - Full and Editing body: "Settings → Guided tour replays this tour at any time. While Editing is open, it opens the Editing tour." (zh "可随时通过“设置 → 功能导览”再次查看本导览。在编辑页中，它会打开编辑导览。")

  The Lite tour has 7 steps, the Full tour 7 (6 in the no-review case), and the Editing tour 7 (6 without a queue).
- **R2-C** [must] Owner: "add a line hinting at this when seeing the editing portion in the main full guide." Full tour steps 3 and 4 (the Editing steps), and the no-review fallback for step 3, get a second muted line, styled like the P34 thumbnail note: "A detailed Editing tour opens the first time Editing is used." (zh "首次使用编辑页时会打开更详细的编辑导览。")

Checks for R2:
- Dark offscreen tests for the Editing trigger: it fires once, not during a running tour, not when the flag is `true`, and it fires on single-clip Edit clip….
- The Settings overload on Editing versus other pages.
- The closing step in all three tours.
- The R2-C line.
- The flag migration.
- Translations finished (0 unfinished, lrelease).
- Spec updates.
- Native Dark captures in en and zh_CN at 1400×950: all Editing tour steps, the closing step for each tour, and Full steps 3 and 4 with the hint, in `.scratch/2026-12-18-035-full-tour/r2/`.

### R3 — 2026-12-18
Verdict: pass
Reviewed: fef75a7..c4a03cb
Checks run:
- The 15 Dark offscreen tests, the 2 native playback tests, lrelease (1,245 finished, 0 unfinished) and the 38 native captures: accepted from Execution notes. `uv run ruff check src tests` is clean (reviewer).
- Diff review of `ui.py`:
  - `tour_editing_seen` joins the first-run false values and the missing-key migration;
  - `start_guided_tour` routes Lite, Editing and Full;
  - the Editing tour is scheduled on Editing player `loading_finished` and refuses while `onboarding_open()`;
  - all Full-mode tours share `start_full_mode_tour`.

  The approved context-specific review and single-clip copy is in place (reviewer).
- Captures:
  - `r2/zh_CN-editing-step-2.png`: the command bar steps are ringed, and the wrapped zh body fits.
  - `r2/en-full-step-4.png`: the review verdict copy and the muted Editing-tour hint are shown.
  - `r2/en-full-step-7.png`: the cog is ringed with "Revisit any time", and the callout is inside the window.
  (reviewer)
Earlier findings:
- R2-A [must] fixed (cd93308).
- R2-B [must] fixed (cd93308).
- R2-C [must] fixed (cd93308).
Findings: none new. Owner check left: the fresh-root walkthrough, the Full tour, the Editing tour on first Editing, and Settings → Guided tour on Editing and elsewhere.
