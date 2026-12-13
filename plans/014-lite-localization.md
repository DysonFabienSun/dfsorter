# P14 — Lite localization: wrapped strings, language setting, zh-CN

Status: draft
Base: 9f1c1eb
Created: 2026-12-12 · Approved:

> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal
Every string visible in Lite mode can be translated. DFSorter ships Simplified Chinese for those screens, and the language follows Windows unless it is changed in Settings.

This plan runs after P13, because P13 adds and renames Lite strings.

## Context
Verified at 9f1c1eb.
- No strings are wrapped today, and there is no translation infrastructure.
- Qt tooling is already in the venv: `.venv/Scripts/pyside6-lupdate.exe`, `pyside6-lrelease.exe` and `pyside6-linguist.exe`.
- Lite's screens draw on about 550 capitalised string literals in 12 modules, a rough count to be redone after P13: `ui`, `folder_controller`, `folder_preview_dialog`, `folder_mapping_table`, `browse`, `clip_library`, `playback`, `settings_dialog`, `clip_actions`, `widgets`, `activities` and `overview`.
- P15 and P16 (done 2026-12-13) added Lite strings the inventory must include (P16 review note R1-C): panel headers **Library**, **Preview**, **Clip**, **Share**; verdict switch **Unsorted**, **★ Keep**, **Delete later** with tooltips **Unsorted · U**, **Keep · K**, **Delete later · D**; **More clip actions**, **Move to Recycle Bin…**; **Add a title**, **Edit title**, **Clip title**; Share bar **Whole clip**, **Selected range · mm:ss–mm:ss**, **No title**, **Show share options** / **Hide share options**, **Folder**, **Range**, **Saves as**, **Rename this share**, **Use clip title**, **Add a title or rename**. New module: `browse_share.py`. Recount the literals at the start of the inventory step.
- The workflow is the `dfs-localization` skill. Claude does the review and translation itself. The project glossary goes in `AGENTS.md → ## Localization`.

## Decisions
- Q10 Mechanism: Qt `tr()` with a bundled zh-CN `.qm`. The language follows Windows by default, with Settings → General → Language offering System / English / 简体中文. Translation goes through the dfs-localization review (owner: Q10a).

Answered by the owner on 2026-12-12 (`ok`): the `*` option is chosen for Q24–Q26. Q27 is superseded (see below).
- Q24 Scope: a) strings visible in Lite only. Full-only pages stay English, and their strings are wrapped later on demand* b) the whole app.
- Q25 `.qm` handling: a) commit the `.ts` file and generate the `.qm` in `packaging/build-release.ps1` and in tests with the venv's `pyside6-lrelease`* b) commit both.
- Q26 Language change: a) applies after restart, like P12-Q12* b) live retranslation.
- Q27 The audit model: superseded. Gemini 4 Hydrogen was tested blind on dflow's pre-review strings and caught 24 of 48 known issues, missing most meaning problems (`.scratch/2026-12-12-l10n-calibration/results.md`). The owner dropped Antigravity entirely, so Claude does the audit and translation (owner, 2026-12-12).

## Steps
To be written after P13 lands and Q24–Q27 are answered:
- the inventory and audit pass from dfs-localization;
- the glossary questions to the owner;
- wrapping;
- the translator loading and the Language setting;
- the translation;
- a fit check at the narrowest supported width.

## Acceptance checks
To be written with the Steps.

## Out of scope
- Languages other than zh-CN.
- Translating Full-only pages (subject to Q24).

## Execution notes

## Review
