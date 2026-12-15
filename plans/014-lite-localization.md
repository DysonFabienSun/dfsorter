# P14 — Lite localization: American English, wrapped strings, language setting, zh-CN

Status: review
Base: c5abc6e
Created: 2026-12-12 · Updated: 2026-12-15 · Approved: 2026-12-15

> **Executor:** read this whole file and `AGENTS.md` first (especially `## Localization`). The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. **S5 belongs to the coordinator (Claude), not the executor:** after S4, report with `worker_done` and stop; the coordinator writes the translations and then sends S6. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal
Every string visible in Lite mode can be translated. DFSorter ships Simplified Chinese for those screens, and the language follows Windows unless changed in Settings. Along the way the English UI moves to American spelling and three wording inconsistencies are fixed. Full-only pages follow in P20 on the same plumbing.

## Context
Verified at Base `c5abc6e`.
- **Translation infrastructure:** none yet. There are no `tr()` / `QCoreApplication.translate` calls and no `QTranslator`. The venv has `pyside6-lupdate.exe`, `pyside6-lrelease.exe` and `pyside6-linguist.exe`.
- **Packaging:** the build scripts already junction PySide6 `translations` (`packaging/build-release.ps1:14`, `build-live.ps1:134`), but no `.qm` is bundled.
- **Inventory:** `.scratch/2026-12-15-l10n/strings.tsv` (`extract.py` regenerates it) has 1,683 candidate literals (1,272 unique). 761 unique strings are in Lite-visible modules, including non-UI text (SQL, ffmpeg filters, file names, registry keys) that must not be wrapped.
- **Lite-visible modules:**
  - Screens: `ui`, `browse`, `browse_share`, `clip_library`, `clip_actions`, `playback`, `widgets`, `ui_menus`, `window_chrome`, `page_transitions`, `date_input`, `ranges`, `overview`.
  - Home, folders and Games: `folder_controller`, `folder_preview_dialog`, `folder_mapping_table`, `folder_assignment`, `scanning`, `nvidia`, `config_editor` (the Lite Games page), `game_identity_pane`, `game_identity`.
  - Settings, jobs and updates: `settings_dialog`, `activities`, `share_controller`, `sharing`, `output`.
  - Deletion and updates: `deletion`, `deletion_dialog`, `unavailable_dialog`, `update_ui`, `release_update`.
  - User-facing `ValueError`/`OSError` messages in `catalogue.py`, `media.py` and `color.py` that reach those screens.
- **Fonts:** Geist (`theme.py:236`) is loaded for Lite headings. It has no CJK glyphs, so Qt falls back to the Windows UI font.
- **Display helpers:** `ui.py:776` `error`, `:867` `confirm`. Many raised messages are shown through `error(str(exception))`.
- **Tests:** about 10 test files assert English text containing "catalogue" or "Cancelled" (`grep -rln "Cancelled\|catalogue" tests`).
- **Workflow:** the `dfs-localization` skill. The glossary is now in `AGENTS.md → ## Localization`.

## Decisions
- Q10 Mechanism: Qt translation with a bundled zh-CN `.qm`; the language follows Windows by default; Settings → General → Language offers System / English / 简体中文 (owner: Q10a).
- Q24 Scope: Lite-visible strings here; Full-only pages in P20 (owner: Q24a, confirmed as Q28a on 2026-12-15).
- Q25 `.qm` handling: commit the `.ts`; generate `.qm` with the venv's `pyside6-lrelease` in the build scripts and in source runs/tests (owner: Q25a).
- Q26 Language change applies after a restart (owner: Q26a).
- Q28 Two plans: P14 (plumbing + Lite), P20 (Full-only pages, editing tips in `configs/tips/`, a zh-CN README). Game config field labels in `configs/games/` are not translated (owner: Q28a, Q29a).
- Q30–Q40 zh-CN terms: as recorded in `AGENTS.md → ## Localization` (owner, all starred options).
- Q41 American English (owner, 2026-12-15).
  - **Spelling:** every user-visible English string, the README and the spec sentences that quote UI text use American spelling: catalogue → catalog, Cancelled → Canceled, Cancelling → Canceling, plus any other British spellings found.
  - **Unchanged:** module, class, variable, file, database, settings-key and backup-file names (`catalogue.py`, `catalogue-*.db`, `data/catalogue.db`).
  - **Tests:** tests asserting the old wording change with it.
- Q42 One-off English fixes (owner, accepted):
  - `folder_controller:255` "catalog" spelling: now consistent via Q41.
  - "Delete rejected originals…", "Permanently delete rejected originals", "{n} to delete / {m} rejected" → "Delete discarded originals…", "Permanently delete discarded originals", "{n} to delete / {m} discarded".
  - `deletion:289` "Clip is no longer discarded" → in Lite "Clip is no longer marked for deletion", in Full unchanged.
  - `settings_dialog:252` group title "Nier: Automata Hotkey Labels" → "Export hotkey labels".
- Q43 Wrapping rules.
  - **API:**
    - Strings go through `QCoreApplication.translate(context, source)`, with context = the module name (for example `"browse"`).
    - A short module-level alias is allowed only if S2's spike proves `pyside6-lupdate` extracts it. Otherwise call `QCoreApplication.translate` directly (or `QT_TRANSLATE_NOOP` for module-level constants, translated at use).
  - **What to wrap:** everything that can reach a label, button, tooltip, placeholder, accessible name, menu, dialog, status/progress text or a displayed error.
  - **What not to wrap:** log messages, SQL, ffmpeg/ffprobe arguments, file names and patterns, registry keys, URLs, settings keys, the `{size} px`-style pure number formats, and keyboard shortcut key names (`Ctrl+Z`). The `Undo · Ctrl+Z` style tooltips wrap only the words.
  - **Placeholders:** f-strings become a translated template with named fields, then `.format(...)`: `translate("activities", "{count} copied · {error}").format(count=…, error=…)`. Translators keep the `{names}`.
  - **Plurals:** keep the existing English singular/plural branches as separate source strings (no Qt `%n` numerus); Chinese gets the same text for both.
  - **Separators** ` · `, `…` and `→` stay inside the translated strings.
  - **Composed sentences:** don't build them from fragments. Where the code concatenates fragments into one sentence (for example `"Scanning: " + …`), make it one template.
  - **Mode-specific wording** (Lite vs Full) stays as separate source strings.
- Q44 Language setting.
  - **Key and storage:** `language: system | en | zh_CN` in settings, default `system`. `system` picks `zh_CN` when `QLocale.system()` is a Chinese locale (any `zh` language), else English. Missing or invalid values mean `system`.
  - **Selector:** a Settings → General **Language** combo with items **System**, **English** and **简体中文**. The last two are always shown in their own language, and "System" is translated.
  - **On change:** the setting saves at once and shows the existing Restart DFSorter prompt pattern with the text "The language will change after DFSorter restarts." and **Restart now** / **Later**. Reuse the P19 `set_interface_mode` prompt code by factoring a shared `prompt_restart(message, parent)`.
  - **Visibility:** shown in Lite and Full.
- Q45 Loading.
  - **Translators:** a new module `src/dfsorter/i18n.py` installs two `QTranslator`s before any widget is built: app `dfsorter_zh_CN.qm`, then Qt's `qtbase_zh_CN.qm` from PySide6's translations folder, for standard dialog buttons.
  - **Source runs:** compile `i18n/dfsorter_zh_CN.ts` → `cache/i18n/dfsorter_zh_CN.qm` at startup when the `.qm` is missing or older than the `.ts`, using the venv's `pyside6-lrelease`.
  - **Frozen builds:** load `i18n/dfsorter_zh_CN.qm` next to the app, produced by `build-release.ps1` and `build-live.ps1`, which also copy `qtbase_zh_CN.qm`.
  - **Failure:** a missing or invalid `.qm` falls back to English with one log line, never an error dialog.
- Q46 Tests run in English: `conftest.py` forces `language: en` (or bypasses translator install) so existing assertions hold. One new test loads zh_CN and checks a handful of known strings.
- Q47 Chinese text uses the system font fallback; no CJK font is bundled. `font()` sizes are unchanged. S6 checks the fit and reports overflows as follow-ups instead of resizing controls in this plan, unless a control becomes unusable (clipped primary text in a button), which S6 fixes.

## Constraints
- English behavior and appearance are unchanged apart from Q41/Q42 wording.
- Do not wrap or translate Full-only modules: `editing`, `project_workspace`, `project_export_dialog`, `session_page`, `session_queue`, `session_games`, `project_summary`, `field_presentation`, `tips` content. Shared modules are wrapped whole, including their Full-only branches.
- No new dependency or download. `pyside6-lupdate`/`lrelease` come from the existing venv.
- Settings, catalog and config file formats are unchanged except the new `language` key.

## Steps
- [x] S1 American English and Q42 fixes across all user-visible strings (all modules, not only Lite), the README and spec sentences quoting UI text; update the affected tests. — check: `rg -n "Cancell|[Cc]atalogue" src/dfsorter --glob '*.py'` lists only identifiers, file names and non-UI text; the touched tests pass.
- [x] S2 Plumbing: `i18n.py` (Q45), the `.ts` path `i18n/dfsorter_zh_CN.ts`, the startup compile for source runs, the build-script `lrelease` and copy steps, the test fixture (Q46), and a spike proving which call form `pyside6-lupdate` extracts. — check: `uv run pyside6-lupdate src/dfsorter/browse.py -ts .scratch/…/probe.ts` shows the spike string; the app starts with and without a `.qm`.
- [x] S3 Wrap every Lite-visible string per Q43; generate `i18n/dfsorter_zh_CN.ts` with `pyside6-lupdate` over the wrapped modules; commit the `.ts` with empty translations. — check: the extract script, re-run, finds no unwrapped UI candidates in the Lite modules (list the remaining exclusions with reasons in Execution notes); the Lite UI tests in English pass (narrow selection, Dark).
- [x] S4 Language setting (Q44) with the shared restart prompt. — check: tests that System/English/简体中文 save `system`/`en`/`zh_CN` and prompt, and that `system` resolves from a mocked Chinese locale. **Then report with `worker_done` and stop.**
- [x] S5 *(coordinator)* Translate every message in `i18n/dfsorter_zh_CN.ts` following `AGENTS.md → ## Localization` and the DFS zh-CN rules; mark them finished; commit. — check: `pyside6-lrelease` reports 0 unfinished/untranslated for the Lite contexts.
- [x] S6 Fit and smoke check in zh-CN: Lite Home, Browse (Clip panel, Share bar open), Games, Settings, Output Jobs, delete-marked dialog, unavailable dialog, update dialog, the first-run chooser, in Dark and Light at 1400×950 and the minimum window width. Fix clipped primary button text; list the rest as follow-ups. Add the one zh_CN loader test (Q46). — check: the screenshots under `.scratch/2026-12-15-014-l10n/`; the new test passes.

## Acceptance checks
- [x] `uv run pytest tests/test_interface_mode.py tests/test_i18n.py` → pass. The S1/S3 touched test cases pass (Dark, narrow selection).
- [ ] `uv run pyside6-lrelease i18n/dfsorter_zh_CN.ts -qm .scratch/…/check.qm` → no untranslated messages.
- [x] English run, Dark: Lite Home/Browse look and read as before apart from the American spelling and Q42 wording.
- [ ] Language 简体中文 + restart: Lite Home, Browse, Games, Settings, Output Jobs and the listed dialogs show Chinese with the glossary terms; standard dialog buttons (OK/Cancel) are Chinese; no primary button text clipped at the minimum width; Dark and Light captures.
- [x] Language System with a Chinese Windows locale → Chinese; English locale → English.
- [x] A missing `.qm` falls back to English with no dialog.

## Out of scope
- Full-only pages, editing tips, the zh-CN README (P20).
- Languages other than zh-CN; live retranslation; game config labels.

## Execution notes

Baseline: `e63fe19`, 2026-12-15. The only changes since the plan base were the plan and glossary. Seven affected pytest cases passed before edits. The string inventory contained untranslated UI strings and British spelling, and the repository had no Qt translator or language selector.

- S1: `4554b40`. Fourteen targeted pytest cases passed. The spelling scan found identifiers, paths, comments, log text and persisted/internal Output Jobs states after the UI fixes. The existing Export checkbox carried the old hotkey label, so the wording changed on that control.
- S2: `6a99a59` and `f38993e`. The lupdate probe extracted both direct and aliased calls. Isolated offscreen startup loaded a compiled probe and fell back to English with the catalog absent. The packaging copy step produced both .qm files in a scratch bundle.
Evidence: `.scratch/2026-12-15-l10n/s1-spelling-scan.txt`, `.scratch/2026-12-15-l10n/probe.ts`, `.scratch/2026-12-15-l10n/startup.py`.

Deviation from Q45, approved by the coordinator: both frozen catalogs ship under `resources/i18n/`, inside the existing managed resources directory. Source and cache paths retain the planned layout. The base updater verified a scratch archive containing both hashed catalogs with the existing managed set.

- S3: `3a98718`. lupdate extracted 796 entries with empty translations. Fifteen focused English cases passed, then four affected deletion and update cases passed after the final cleanup. The scratch pseudolocalized catalog loaded in both modes and exercised navigation, Games and Settings, including playback and capture-period keys. Scoped Ruff and diff checks passed.
- S3 inventory exclusions: the remaining rows in `.scratch/2026-12-15-l10n/remaining.tsv` cover SQL, FFmpeg filters and arguments, Windows registry and COM names, paths and filename patterns, settings and persisted values, panel and job identifiers, game configuration values, shortcut names, pure numeric/time formats, HTML/style markup, external clipboard instructions, and diagnostic details generated by the OS or media tools. Already-localized values can also appear in compositions as names, paths, time/date values, or symbols. The catalog includes the shared cases and leaves the Full-only modules listed in Constraints for P20.

- S4: language preference and shared restart prompt commit. `uv run --no-sync pytest -q tests/test_interface_mode.py tests/test_i18n.py` passed 31 cases. Tests checked all three values in Lite and Full and mocked Simplified Chinese, Traditional Chinese, and English system locales. The missing-catalog probe logged once and kept English. The updated TS contains 798 empty, unfinished entries. Changed application code and the new locale test passed scoped Ruff. The existing test_interface_mode.py has a pre-existing unused QWidget import.
Evidence: `.scratch/2026-12-15-l10n/package-probe.py`, `.scratch/2026-12-15-l10n/pseudo.py`, `.scratch/2026-12-15-l10n/fallback.py`.

- S5 (coordinator): 8b11c83 — Claude translated all 798 messages per AGENTS.md → Localization; placeholder, newline and mnemonic checks via `.scratch/2026-12-15-014-l10n/apply.py`; `pyside6-lupdate` normalised the file; `pyside6-lrelease` → 798 finished, 0 unfinished.

- S6 baseline: `249869b`, 2026-12-15. Interface and locale tests passed 31 cases. lrelease compiled 798 finished and 0 unfinished messages.
- S6: `uv run --no-sync pytest -q tests/test_interface_mode.py tests/test_i18n.py` passed 32 cases, including a test that compiles the actual TS, loads both translators, and checks application labels and Qt’s OK and Cancel buttons. `uv run --no-sync pyside6-lrelease i18n/dfsorter_zh_CN.ts -qm .scratch/2026-12-15-014-l10n/check.qm` generated 798 finished and 0 unfinished translations. Scoped Ruff and diff checks passed. The restart probe selected 简体中文 in an English Settings dialog, clicked Restart now, then verified that a fresh launch read the saved preference and rendered Chinese navigation.
- S6 fit: Captured nine zh-CN surfaces in Dark and Light at 1400×950 and the layout minimum at 760 px high. Home reached 572 px and Browse and Games reached 708 px. The deletion, unavailable and Settings dialogs were resized within the narrow host for the fit check. Output Jobs and the update and first-run prompts used their natural sizes. Direct image inspection showed intact primary labels, including the default buttons in the update prompt and first-run chooser, where the conservative Qt style rectangle was 2 px narrower than the text advance. Dark English Home and expanded Browse matched the base captures in layout and visible labels. The offscreen Browse player reached the preview timeout on the base and current revisions, so these captures verify text and controls rather than rendered playback.
Evidence: `.scratch/2026-12-15-014-l10n/zh-cn-dark/` and `.scratch/2026-12-15-014-l10n/zh-cn-light/` contain 18 context captures and 12 standalone dialog/popup captures apiece, with sizes and dialog titles in `geometry.json`. English comparison captures are in `en-base-dark/` and `en-dark/`. Reproduction scripts: `capture.py` and `restart.py` in the same evidence directory.

Follow-ups:
- The minimum-width deletion review table scrolls horizontally to expose the complete date and size/status columns. Source headers: `Date` and `Size / status`. The action buttons remain fully visible.
- In Lite Games → Game identity, source `Display code` renders 显示代号. Review against the glossary’s 游戏代号 for the game code.
- In Lite Manage unavailable clips, the row summary source `{video_count} · {keep} Keep · {discard} Discard · {pending} Pending\n{games_text} · {date_text} · {size_text}` uses the shared Full verdict terms 舍弃 and 待定. Review whether the Lite summary should use 稍后删除 and 未整理 via a mode-specific source string.

Summary: S1–S6 are complete. The Chinese catalog and Qt standard button translations load after restart. Fit checks found no primary button clipping and required no production layout or translation edits.
Blocked: None.

### Response to R1 — 2026-12-15

- R1-A [must] fixed in `74c541b`. The unavailable-clips folder row now uses the Keep, Delete later, and Unsorted template in Lite. Full retains its existing template. The dialog has no other verdict counts. The new Lite regression failed before the fix. `uv run --no-sync pytest -q tests/test_interface_mode.py::test_unavailable_summary_uses_lite_verdicts tests/test_ui.py::test_manage_unavailable_dialog_groups_paths_and_dismisses_one_row` passed both cases. The real zh-CN loader test and scoped Ruff check passed.
- `pyside6-lupdate` extracted 799 sources, including the new Lite template. `pyside6-lrelease` compiled 798 finished translations and ignored the one intentionally empty source the coordinator will translate. Dark captures in `.scratch/2026-12-15-014-l10n/review-r1-a/` show the current English source fallback in the Lite row and the translated Full row.
- R1-B [should] fixed in `95c6acb` after owner approval. Settings translates the seconds suffix for unified and per-pane playback offsets. Clips translates its verdict separator. `uv run --no-sync pytest -q tests/test_lite_browse.py::test_filter_labels_and_defaults tests/test_ui.py::test_playback_preferences_persist tests/test_ui.py::test_separate_playback_preferences_persist` passed four cases. The scratch probe in `.scratch/2026-12-15-014-l10n/review-r1-b/` verified both strings at runtime using temporary in-memory values. `pyside6-lupdate` extracted 801 sources. `pyside6-lrelease` compiled the original 798 translations and ignored all three new empty entries, which await coordinator translation.
- R1-C [note] remains recorded under Follow-ups.

## Review
### R1 — 2026-12-15
Verdict: fix needed
Reviewed: e63fe19..429089a (plus coordinator wording commits eed77f0 and the one after it)
Checks run:
- `uv run --no-sync pytest -q tests/test_interface_mode.py tests/test_i18n.py` → 32 passed; `pyside6-lrelease` → 798 finished, 0 unfinished. Both accepted from Execution notes at 429089a.
- Read `src/dfsorter/i18n.py` and the diff stat (run by the reviewer). Translators install before widgets. Source runs compile from the `.ts` by mtime. Frozen builds load from `resources/i18n` (approved deviation). A missing `.qm` logs and falls back to English.
- Read the zh-CN captures (run by the reviewer): Home, Browse, Settings surface and minimum-width delete-marked, Dark. Terms match the glossary, and no primary button is clipped.
- Coordinator wording fixes after S6 (S5 owner): `Display code` → 游戏代号 (worker follow-up 2) in eed77f0; the delete-marked description no longer repeats 包括.
Findings:
- **R1-A** [must] `src/dfsorter/unavailable_dialog.py:151`: the row summary uses Full verdict words ("Keep · Discard · Pending") in Lite as well, so Lite shows 舍弃 / 待定 instead of 稍后删除 / 未整理 (worker follow-up 3). The English Lite text has the same problem. Expected: a Lite-specific source string "{video_count} · {keep} Keep · {discard} Delete later · {pending} Unsorted\n…", picked by `window.lite`, and the same for any other verdict counts this dialog shows. Leave the new message's translation empty; the coordinator fills it.
- **R1-B** [should] `src/dfsorter/settings_dialog.py:105,157` hardcode the spin-box suffix `" s"`, which shows as "40 s" in Chinese. `ui_menus.py:228` joins Clips choices with `", "`, which shows as "未整理, 保留". Expected: wrap the suffix as a translatable source (" s"), and the separator as its own source (", "), so zh-CN can use " 秒" and "、".
- **R1-C** [note] At the minimum width the delete-marked table scrolls horizontally to reach Date and Size / status (worker follow-up 1). Acceptable; the action buttons stay visible.

Owner, 2026-12-15: fix R1-B too.

### R2 — 2026-12-15
Verdict: pass
Reviewed: a885367..71705bf
Checks run:
- Read the diffs of 74c541b (R1-A) and 95c6acb (R1-B) (run by the reviewer). Lite picks a "Keep · Delete later · Unsorted" summary source. The " s" suffix and ", " separator are translatable sources.
- Focused cases and UI probes → passed, accepted from the Response to R1 at 95c6acb.
- Coordinator translated the three new sources in 71705bf: " 秒", "、", and the Lite summary "{keep} 个保留 · {discard} 个稍后删除 · {pending} 个未整理". `pyside6-lrelease` → 801 finished, 0 unfinished (run by the reviewer).
- Re-ran `.scratch/2026-12-15-014-l10n/capture.py dark zh_CN` (run by the reviewer). The Settings surface shows "40 秒" fitting the 52 px spin box.
Earlier findings:
- R1-A [must] fixed (74c541b, translated in 71705bf).
- R1-B [should, owner: fix] fixed (95c6acb, translated in 71705bf).
- R1-C [note] → Ideas.
Findings:
- **R2-A** [note] A three-digit start offset ("999 秒") may be tight in the fixed 52 px spin box. Values above 99 are rare; widen the box if it ever clips.
