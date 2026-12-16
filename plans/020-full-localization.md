# P20 — Full localization: Editing, Export, Session, tips, zh-CN README

Status: review
Base: 04019bf
Created: 2026-12-15 · Updated: 2026-12-15 · Approved: 2026-12-15

> **Executor:** read this whole file and `AGENTS.md` first (especially `## Localization`). The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. **Steps marked *(coordinator)* belong to Claude, not the executor.** Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal
Every string visible in Full mode can be translated, and DFSorter ships Simplified Chinese for Session, Editing, Export (project workspace and Export dialog), the editing tips and the command/config error messages. A zh-CN README sits next to the English one. This builds on the P14 plumbing; nothing about loading or the Language setting changes.

## Context
Verified at Base `04019bf`.
- **Plumbing (P14):** `src/dfsorter/i18n.py` installs the app and qtbase translators; `i18n/dfsorter_zh_CN.ts` holds 801 finished messages; source runs compile it into `cache/i18n/`, frozen builds load `resources/i18n/`. Wrapping rules are P14 Q43 and apply unchanged here.
- **Inventory:** `.scratch/2026-12-15-020-l10n/strings.tsv` (`extract.py .` regenerates it; it now skips strings already inside `translate(...)`). 847 candidate literals remain, 630 unique. Most of those in Lite modules are the P14 S3 exclusions (SQL, keys, panel ids).
- **Unwrapped Full-only modules** (candidate counts): `editing` 145, `project_workspace` 126, `project_export_dialog` 41, `session_page` 32, `session_queue` 14, `session_games` 11, `field_presentation` 10, `project_summary` 9.
- **Unwrapped messages that reach Full screens:**
  - `parsing.py`: 22 command-bar and search errors ("Unknown field prefix: {prefix}", "Rating must be R1 through R5", "Enter to apply").
  - `config.py` (≈35 `ValueError`s) and `config_store.py` (≈10): game-config validation shown in the Full Games/Config editor.
  - `tips.py`: 5 loader errors.
  - `clip_library.py:875` "All time" in the P18 Captured filter (Session only).
- **Not UI:** `config_report.py` writes `configs/games` check reports for agents; the agent guide is English documentation.
- **Editing tips:** `configs/tips/default.yaml` (13 tips) and six per-game files of one tip each, loaded by `tips.py`; `configs/tips/` ships as tip defaults (AGENTS.md → Portable ZIP Builds). Game tips mention game values ("kj for Killjoy").
- **Hotkey labels:** Export shows `[A]dd`, `[S]kip`, `[R]emove` when the Settings option is on (`project_workspace.py:1144–1146`); P14 rendered the Settings text as "[A]添加所选".
- **Long help texts:** Editing review/input shortcut dialogs (`editing.py:1684,1697,1709`) and the Export guide (`project_workspace.py:416`) are single multi-paragraph strings.
- **README:** `README.md`, 81 lines: Install, Update, Quick Start, Using DFSorter (Home, Browse, Session, Editing, Projects, Configs), File & Data Storage, Feedback, License.

## Decisions
- Q48 Tips: parallel `configs/tips/zh_CN/<same name>.yaml` files in the existing format. `tips.py` loads the zh_CN file when the UI language resolves to zh_CN and that file exists, otherwise the English file, per file. `configs/tips/zh_CN/` ships with `configs/tips/` (owner: Q48a). Data, not code, so translators can edit it.
- Q49 Errors: every parser, config and tips message shown in the app is translated; `config_report.py` output and the agent guide stay English for agents (owner: Q49a).
- Q50 README: `README.zh-CN.md`, written by the coordinator, with a one-line language link at the top of both READMEs (owner: Q50a).
- Q51 zh-CN terms (owner, 2026-12-15), added to `AGENTS.md → ## Localization` in S2:
  - verdict → 结论; review mode / input mode → 审阅模式 / 输入模式; command bar → 命令栏
  - Export readiness Ready / Pending / Blocked / Skipped → 可导出 / 待定 / 无法导出 / 已跳过
  - project views Available / Assigned → 候选列表 / 已加入列表
  - collection destination → 收集目标; Auto on / off → 自动收集：开 / 关; description (after `--`) → 描述
  - clip metadata (fields, mainline, tag, rating entered in Editing) → 标注, translated by function ("Enter clip metadata…" → 输入片段标注…). File/media metadata (HDR input range, ffprobe) stays 元数据. P14 strings that mean clip metadata are updated to 标注 in S2.
- Q52 Split while Codex is offline: the coordinator drafts every translation now, keyed by English source, plus the tips and README; Codex does S1–S3 and S6 when back (owner: Q52a). Drafts: `.scratch/2026-12-15-020-l10n/zh-full.tsv`.
- Q55–Q57 CJK typography. Board: `.scratch/2026-12-15-020-l10n/cjk-typography/board.html` (DFDesigner; the mocks show the intended result). Problem: rows mixing text sizes are centred on one axis; CJK glyphs fill the em box, so each size sits at a visibly different height.
  - Q55 Mixed-size rows keep their sizes in both languages and align on a shared text baseline (owner: Q55b). Applies to the Share header (`browse_share.py`), pane headers with counts, Session and Export summary lines and the Editing clip header. English changes only in that the bottoms line up.
  - Q56 Compact controls (chips, buttons, counts) use half-width `()` and `:` next to numbers and Latin; sentences keep full-width punctuation (owner: Q56a). Translation work (coordinator), applied to P14 strings too.
  - Q57 Full pane headings (`widgets.panel_heading`, caps + 109% spacing) in Chinese: no letter spacing, 13 px semibold (owner: Q57a).
  - Fixed rules:
    - T1 Every typography change keys off the active UI language through one helper in `theme.py` (e.g. `cjk_ui()`, true when the installed language resolves to zh_CN). English styling is otherwise untouched.
    - T2 Offsets computed from font metrics (the Share summary painter, `browse_share.py:49–57,151–177`) measure with the font that draws the glyphs (Microsoft YaHei UI for CJK), not the first Latin family.
    - T3 In Chinese, Microsoft YaHei UI comes first in the application and Lite heading stacks (`theme.py` `chinese_families`, `lite_heading_font`), so digits, brackets and Latin are drawn at the same scale as the Chinese (owner noted Segoe UI digits read a size smaller). The monospace stack (`mono_font`) gains YaHei UI as fallback in both languages.
    - T4 No Chinese text below 12 px; 11 px runs (Editing history notes, captions) render at 12 px in Chinese.
    - T5 Multi-line help (Editing shortcut dialogs, the Export guide) uses 1.5 line height in Chinese.
    - T6 No letter spacing or caps transforms on CJK text; FULL / LITE keep theirs.
    - T7 In baseline-aligned rows the leading icon, the primary button and the chevron centre on the title text's visual centre, not the row box centre (owner noted the icon misaligned in the first Q55b mock).
- Q53 Command syntax stays ASCII in every language: field prefixes (`agent:`), `R1`–`R5`, `[TAG]`, `tag:""`, `--`, `kill:>=4`, `1v4`, `3K`, key names (`Shift+Enter`, `Space`, `?`) and the bracketed hotkey letters. Only the surrounding words translate. (Follows P14 Q43.)
- Q54 Wrapping rules: P14 Q43 unchanged. Composed f-strings with inline `'clip' if n == 1 else 'clips'` become two whole source strings; `{verb} selected{suffix}`-style fragments become whole sentences per verb. Inline HTML/style markup stays outside the translated text where it wraps whole phrases; where it sits mid-sentence, the translated template keeps the tags and the translator keeps them.

## Constraints
- English behavior and appearance are unchanged.
- No new dependency or download. Plumbing, Language setting and file locations stay as P14 left them.
- Game config values, field keys and labels in `configs/games/` are not translated (P14 Q28).
- Settings, catalog and config file formats are unchanged.

## Steps
- [x] S1 Wrap every Full-visible string per Q53/Q54 in the modules listed in Context (Full-only modules, `parsing`, `config`, `config_store`, `tips` errors, the `clip_library` Captured label); regenerate `i18n/dfsorter_zh_CN.ts` with `pyside6-lupdate` over all `src/dfsorter/*.py`, leaving new messages empty. — check: `extract.py .` finds no unwrapped UI candidates outside the P14 exclusion classes (list new exclusions with reasons); the touched Full UI tests pass in English (narrow selection, Dark).
- [x] S2 Tips per Q48: `tips.py` picks `configs/tips/zh_CN/<name>.yaml` when the language is zh_CN and the file exists, else the English file; packaging ships `configs/tips/zh_CN/`. — check: a test with a temp tips folder loads the zh_CN file under zh_CN, falls back per file when one is missing, and loads English under en.
- [x] S3 CJK typography per Q55–Q57 and T1–T7. — check: English Dark captures of Browse (Share open), Session, Editing and Export match the base apart from baseline alignment; zh-CN captures of the same surfaces match the board's intent (shared baselines, icon/button centred on the title, chips with same-size digits, Full headings without spacing); a unit test that `cjk_ui()` follows the resolved language and the zh font stack starts with Microsoft YaHei UI when installed. **Then report with `worker_done` and stop.**
- [x] S4 *(coordinator)* Translate every new message from the drafts in `.scratch/2026-12-15-020-l10n/zh-full.tsv`, switch P14 clip-metadata strings to 标注 and P14 compact-control punctuation to half-width (Q51, Q56); add the Q51 terms to `AGENTS.md → ## Localization`; mark all finished; commit. — check: `pyside6-lrelease` reports 0 unfinished. Then the coordinator sends S6.
- [x] S5 *(coordinator)* zh-CN tips and README per Q48/Q50. — check: diff review.
- [x] S6 Fit and smoke check in zh-CN: Session (queue stack, Games table, Captured filter open), Editing (session and single-clip, command bar with an error, field checklist, both shortcut dialogs), Export workspace (Available and Assigned, Dates open, readiness chips, guide), Export dialog, Games/Config editor with a validation error, in Dark at 1400×950 and the minimum window width. Fix clipped primary button text; list the rest as follow-ups. Extend `tests/test_i18n.py` with a few Full strings. — check: screenshots under `.scratch/2026-12-15-020-l10n/`; the i18n tests pass.

## Acceptance checks
- [x] `uv run pytest tests/test_i18n.py tests/test_interface_mode.py` → pass; the S1-touched Full test cases pass (Dark, narrow selection).
- [x] `uv run pyside6-lrelease i18n/dfsorter_zh_CN.ts -qm .scratch/2026-12-15-020-l10n/check.qm` → 0 unfinished.
- [x] English Full run, Dark: Session, Editing and Export read and look as before; mixed-size rows (Share header and the Q55 list) share a baseline with the icon and button centred on the title.
- [x] Language 简体中文, Full mode, restart: Session, Editing (both modes), Export workspace and dialog, Config editor errors and editing tips show Chinese with glossary terms; command syntax stays ASCII; no primary button text clipped at the minimum width.
- [x] zh-CN typography: no letter spacing on Chinese headings; Full pane headings 13 px semibold; chip digits and brackets the same scale as the Chinese; no Chinese text below 12 px; help dialogs at 1.5 line height; a Chinese filename in the Share bar renders in YaHei UI, not SimSun.
- [x] zh-CN README exists and is linked from the English README.

## Out of scope
- Languages other than zh-CN; live retranslation; game config labels and values.
- `config_report.py` output and the agent guide (English, for agents).
- F29/F30 fit follow-ups from P14.

## Execution notes

Baseline: `354887d`, 2026-12-15. Only the plan and index changed since `04019bf`. Clean worktree. Inventory: 847 candidates, 630 unique. Six focused English cases passed (command feedback, Session scope, Export selection and date filters, YAML validation and tips).

- S1 (0a597f7): `pyside6-lupdate` across all app modules, with both merge heuristics disabled, found 371 new empty sources. `pyside6-lrelease` compiled the 801 existing translations and ignored the 371 empty sources. The fresh inventory has 479 candidates, 296 unique. The remaining in-scope candidates are stable view/pane and readiness identifiers, field keys and game values, key names and command syntax, HTML and CSS, date and number formatting, and diagnostic filename prefixes. Eleven focused English cases passed (Editing feedback/checklist, Session scope, Export hotkeys/dates/submission, config validation/report and tips). Scoped Ruff and `git diff --check` passed.
- S2 (cc542f4): Two focused cases passed for Chinese tips with per-file English fallback and portable default seeding and updates. Scoped Ruff, PowerShell parsing and git diff validation passed.
- S3 (42f6b7a): Sixteen focused cases passed across i18n, Lite headings and Share, Session scope, Editing headers, and Export readiness. The i18n check resolved a Chinese system locale, verified the Chinese headings and 12 px floor, and confirmed 150% line height through Qt's rich-text format. Native Qt shaped Chinese filename glyphs in Microsoft YaHei UI in both language modes. The Share text baselines coincided, and its icon, button, and chevron shared the title's visual center.
- S3 evidence: `.scratch/2026-12-15-020-l10n/s3-evidence/{base-en,patched-en,patched-zh_CN}/` contains 1400×950 native Dark captures of Browse with Share open, Session, Editing in both modes, and Export. Browse, single-clip Editing and Export matched the English base pixel for pixel. Session showed the expected alignment changes. Session-based Editing showed the expected header alignment changes and minor playback/status differences between captures. The Chinese captures used the coordinator's drafts in a scratch catalog. The tracked catalog still has 371 empty entries. `lupdate` confirmed the same 1,172 sources, and `lrelease` compiled the 801 existing translations.

Follow-ups for S6: The single-clip notice elides in the Chinese capture. Confirm fit with the final catalog and tip defaults.

Blocked: None for S1–S3.

- S4 (coordinator): ba5511b. Claude translated all 371 new messages from the drafts (`apply_src.py`, placeholder and newline checks); 36 existing translations revised: clip metadata 元数据 → 标注, compact parentheses and chip colons half-width (`revise_p14.py`). Q51 terms, the ASCII-syntax rule and the punctuation rule added to AGENTS.md. `pyside6-lupdate` normalised; `pyside6-lrelease` → 1172 finished, 0 unfinished. `tests/test_i18n.py` 8 passed.
- S5 (coordinator): ad65962. `configs/tips/zh_CN/` (7 files; `TipLibrary` loads 19 tips, no errors under zh_CN), `README.zh-CN.md` and the language link on both READMEs.

- S6 (2026-12-16, baseline 1d39c6d). Started Full mode in a fresh native Dark window using the saved zh-CN setting and finished catalog. Verified Session queue and Games table, Captured menu, both Editing modes, the field checklist and translated command error, a rotated Chinese tip, both shortcut dialogs, both Export views with Dates open, the readiness strip and guide, enabled and blocked Export submission in the setup dialog, and a translated Games YAML validation error. The 1400×950 run and the per-page minimums all passed the primary-button text check. Qt's minimums at 950 px height were 1033 for Session, 774 for session Editing, 695 for single-clip Editing and the Games repair screen, and 961 for Export with Dates open. The application fit required no primary-button changes.
- S6 evidence. Native captures are in .scratch/2026-12-15-020-l10n/s6-evidence/wide/ and minimum/, alongside the check log. The translated command error retained the ASCII field prefix. A native glyph-run probe confirmed Microsoft YaHei UI for a mixed Chinese and digit chip label. Both README language links resolve to tracked files.
- S6 checks. uv run --no-sync pytest -q tests/test_i18n.py tests/test_interface_mode.py passed 33 cases. The final focused catalog test passed after its assertion was reformatted. The catalog test now covers selected Full strings and the real parser's translated error. Qt lrelease compiled 1,172 finished translations with zero unfinished. Scoped Ruff and git diff validation passed.

Follow-ups from S6:

- The single-clip notice still elides at both widths. It has 220 px of text space at 1400 and 99 px at the minimum, versus 507 px needed. Source: “Single-clip edit: Save or Shift+Enter keeps the selected verdict. Use Keep, Discard, or Pending to change it.”
- One rotated tip also elides at both widths. Source in configs/tips/default.yaml: “Submit multiple commands for one clip; later commands update only the fields they mention.” Both notices expose their full message on hover and to accessibility.
- At the minimum with Dates open, the Export filter captions “All games”, “All verdicts”, and “Oldest first” clip in their closed combos. The date placeholders “YYYY-MM-DD” elide there as well. The full filter labels remain available in the popups.
- The Chinese Export guide is fully visible on the test display, with a 1243 px native frame. A work area 950 px tall would require a shorter or scrollable guide. The source begins “1. Choose a project and collect clips”.
- Session capture dates still render English month abbreviations. The Games repair view shows the raw YAML parser diagnostic in English alongside the localized validation error. Native captures preserve both for review.

Blocked: None for S6.

### Response to R1 — 2026-12-16

- R1-A and R1-D fixed in `cf8dc20`. Session month and day labels use the active Chinese locale, and single-run groups use the game name and ordinary count. The queue and localized catalog checks passed five cases. The new singular source is empty for the coordinator.
- R1-C fixed in `ebcc0c4` and `d96b8a2`. The Export guide scrolls to its last paragraph in both languages and opens with an 881 px frame in a 950 px work area. The coordinator approved a narrow-width exception to the UI Layout Guide's inline Dates row. The filter combos and open Dates fields move to extra rows when their captions and placeholders exceed the available width. The shared splitter retained the same 316 px minimum sidebar, the three closed captions and both date placeholders fit at that width in both languages, and the 1400×950 toolbar captures matched their respective baselines pixel for pixel. The focused Export smoke, splitter width, and disclosure cases passed. Native Dark captures are in `.scratch/2026-12-15-020-l10n/r1-evidence/`.
- The refreshed Qt catalog compiled 1,172 finished entries and ignored the one new empty singular source. Scoped Ruff and `git diff --check` passed.
- R1-B fixed by the coordinator in `c389860`. R1-E waived by the owner.

## Review

### R1 — 2026-12-16
Verdict: pass
Reviewed: 354887d..e43a74c
Checks run:
- `uv run --no-sync pyside6-lrelease i18n/dfsorter_zh_CN.ts -qm .scratch/…/check.qm` → 1172 finished, 0 unfinished (run by the reviewer).
- `extract.py .` → 483 rows / 297 unique; the remainder in the Full modules are panel/view keys, readiness identifiers used as data (displayed text is wrapped, e.g. `addItem(translate(...), "Assigned")`), key names, HTML/CSS and number formats (run by the reviewer).
- `uv run --no-sync pytest -q tests/test_i18n.py tests/test_interface_mode.py` → 33 passed, accepted from Execution notes at fb3ae6c (only plan/index commits after).
- S1–S3 focused tests (11, 2, 16) and the English pixel comparisons, accepted from Execution notes at 0a597f7 / cc542f4 / 42f6b7a.
- Read the S3 diff (run by the reviewer): `cjk_ui()` keys off the installed translators; YaHei UI leads the Chinese stacks and backs the mono stack; 12 px floor through `ui_font_size`; Full headings 13 px semibold without caps or spacing in Chinese; `TextBaselineLayout` aligns text on the title baseline and controls on its visual centre. Tips seeding (`app_paths.prepare_tip_configs`) and `build-release.ps1` handle `configs/tips/zh_CN/`.
- Read the S6 zh-CN captures (run by the reviewer): Session, Export (wide and minimum), single-clip Editing, the shortcut dialog, the Share header. Glossary terms and half-width chips are in place; review sheet `.scratch/2026-12-16-020-review/sheet.html`.
Findings:
- **R1-A** [should] `src/dfsorter/session_page.py:154` and `session_queue.py:298` format dates with `%b %Y`, so Chinese shows "Dec 2026" / "16 Dec 2026". Expected: translatable date templates (or `QLocale` formatting) so zh-CN reads "2026年12月" / "2026年12月16日".
- **R1-B** [note] The single-clip notice and the tip "Submit multiple commands for one clip; …" elide in Chinese (full text on hover). The coordinator can shorten both translations.
- **R1-C** [note] At the minimum width with Dates open, Export filter combos clip their captions and the date placeholders elide; the Chinese Export guide needs about 1243 px of height.
- **R1-D** [note] Pre-existing from P18: a Mixed queue segment with a single run reads "Mixed · 1 games · 1" / "混合 · 1 个游戏 · 1".
- **R1-E** [note] Raw YAML parser diagnostics in the Games repair view stay English (library text, outside Q49).

Owner, 2026-12-16: fix R1-A, R1-C and R1-D (R1-C and R1-D promoted to fixes in this plan). R1-B fixed by the coordinator in c389860 (shorter zh notice and tip). R1-E waived: YAML diagnostics are a power-user feature and stay English.

### R2 — 2026-12-16
Verdict: pass
Reviewed: 276a468..5b8c45b
Checks run:
- Read the diffs of cf8dc20, ebcc0c4 and d96b8a2 (run by the reviewer). Dates go through `capture_date_label`: zh-CN uses `QLocale` patterns 2026年12月 / 2026年12月16日, English keeps the same strftime output. A single short run is now its own segment, and "1 game" is a separate source. Export filters reflow only below their natural width.
- `uv run --no-sync pytest -q tests/test_i18n.py tests/test_session_queue.py` → 12 passed (run by the reviewer, after the translation commit).
- Focused Export, splitter and disclosure cases and the 1400×950 pixel comparisons, accepted from the Response to R1 at d96b8a2.
- Coordinator translated the new singular source in 5b8c45b; `pyside6-lrelease` → 1173 finished, 0 unfinished (run by the reviewer).
- Read the zh-CN minimum-width Export capture (run by the reviewer): captions and date placeholders whole, Dates fields on their own rows.
Earlier findings:
- R1-A [should, owner: fix] fixed (cf8dc20).
- R1-B fixed by the coordinator (c389860).
- R1-C [owner: fix] fixed (ebcc0c4, d96b8a2), with the approved narrow-width exception to the UI guide's inline Dates row.
- R1-D [owner: fix] fixed (cf8dc20, translated in 5b8c45b).
- R1-E waived by the owner.
Findings: none.
