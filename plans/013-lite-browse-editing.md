# P13 — Lite: titles, verdicts and deletion in Browse

Status: draft
Base: 9f1c1eb
Created: 2026-12-12 · Approved:

> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal
In Lite mode (P12), clips are named, sorted and cleaned up without leaving Browse:
- give a clip a plain title;
- mark what to keep and what to get rid of;
- delete unwanted recordings, one at a time or in bulk.

The design of verdicts, deletion and game choice is still open (Q17–Q22). Steps are written after the owner answers.

## Context
Verified at 9f1c1eb.

### Titles
- `clips.mainline` already holds a free-text title. For games without fields the working title is `<CODE> <mainline>`, the existing "mainline only" mode (`editing.py:291-301`, spec §6 `:127`).
- No catalogue change is needed.

### Verdicts and deletion
- **Verdicts.** `clips.triage` is NULL/`keep`/`discard`, shown as Pending/Keep/Discard. They are set in Session and Editing (spec §13.6 `:865`). The Browse library filter defaults to Pending + Keep (`:420`).
- **Browse is read-only** (spec §10.1 `:486`): catalogue undo is off, and editing actions are disabled.
- **Delete source…** (`browse.py:442`) permanently deletes the selected clip's file after confirmation, with the catalogue entry kept as unavailable.
- **Delete rejected originals…** (`clip_actions.py:22`, spec §19.1 `:1252`) permanently deletes every Discard clip's file after a grouped preview. It bypasses the Recycle Bin and is disabled while Browse is open (`clip_actions.py:24`).

### Game detection
- NVIDIA labels, folder names, folder mappings (P9) and driver profiles (P10, 8,063 names on an NVIDIA machine).
- `nvidia_profiles.driver_profile_index()` provides the profile list.
- Learned games are created by detection or by **New game…** in the capture-folder mapping table (`folder_mapping_table.py`), which takes free text.

## Open questions
Answered by the owner on 2026-12-12 (`ok`): the `*` option is chosen for Q17–Q22. Q23 still needs the mockup review.
- Q17 What Lite's verdicts are for. In Full, Discard means two things: "not for export" (editorial) and "don't need, delete later" (cleanup). Lite has no export, so:
  - a) **Keep ★ + Delete later 🗑:** two toggles on the clip; neither set means unsorted. They map to the existing `keep`/`discard`, so Full sees the same data. "Delete marked (N)…" runs the existing bulk preview and deletion. The immediate Delete source… stays for one-off deletions.*
  - b) Three buttons, Pending/Keep/Discard, as in Full, plus Delete rejected originals… allowed in Browse.
  - c) No verdicts: a Keep ★ toggle and the immediate Delete source… only, with no bulk marking.
- Q18 Deletion safety in Lite: a) to the Windows Recycle Bin, so space returns when it is emptied* b) permanent, as in Full. Lite users come from forums and expect Recycle Bin behaviour, and Full keeps its permanent deletion.
- Q19 The Full edition's Discard ambiguity: a) record a separate idea to split "not for export" from "delete later" in Full, and leave Full unchanged here* b) redesign both editions in this plan.
- Q20 Per-clip game choice in Browse (Lite): a) none. A clip's game comes from detection, and corrections are made per folder (capture-folder mapping) or on the Games page (merge)* b) choose from games already known only c) include New game….
- Q21 New game names in Lite, in the capture-folder mapping table and on the Games page: a) chosen from a searchable list of NVIDIA driver-profile names; free text only when no NVIDIA driver is present* b) free text, as in Full.
- Q22 Renaming games in Lite: a) the canonical name is fixed, while the code is editable and Merge into… is available* b) name and code are editable, as in Full. Answering this settles P12-Q14.
- Q23 Editor layout (after Q17): a Title field and the verdict controls under the player and above the Share panel. Changes save immediately and are undoable with Ctrl+Z, with catalogue undo turned on for Lite's Browse. A mockup goes to DFDesigner for the owner before Steps are written.

## Steps
To be written after Q17–Q23.

## Acceptance checks
To be written with the Steps.

## Out of scope
- String wrapping and zh-CN (P14).
- Any change to Full mode's Session, Editing or Export (subject to Q19).

## Execution notes

## Review
