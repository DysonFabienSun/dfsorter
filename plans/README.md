# Plans

Status board for this repository. One plan is `in progress` at a time. Statuses: draft, ready, in progress, review, done, dropped. Standard: DFDesign `standards/plans.md`; IDs `standards/ids.md` (P1 = plan 001, F1 = idea 1).

| ID | Plan | Status | Updated | Note |
|---|---|---|---|---|
| P1 | [Split the main Window class](001-window-split.md) | done | 2026-12-06 | R1 pass, owner accepted; Window at 1,591 lines with the compatibility facade intact |
| P2 | [Renovate the Config editor tables and helper text](002-config-editor-renovation.md) | review | 2026-12-06 | R1 pass; notes R1-A (narrow width, F5), R1-B (file size, F6); awaiting owner acceptance |
| P3 | [Let agents update game configs](003-agent-config-updates.md) | in progress | 2026-12-06 | R1: owner asked to fix R1-A (Undo across auto-reload reverts agent edits) |

## Ideas
<!-- One line each, numbered F1, F2, … and never renumbered. When promoted, mark it "→ P<N>". -->
- F1 Remove P1 compatibility delegates and migrate tests to the page modules; split `editing.py` (1,789 lines) (P1 R1-C).
- F2 Fix pre-existing failures: Config sidebar surfaces, Editing header inset, compact Home capture time (P1 R1-F).
- F3 Add a "split a god-window" row to DFDesign `standards/patterns.md` (P1 R1-G).
- F4 Profile the offscreen suite once (`--durations=25`). Mark the slowest tests `desktop` or shorten their waits, where that keeps coverage.
- F5 Config Fields detail pane at narrow widths: hints clip and the matching-help button scrolls off-screen at 1000×700 (P2 R1-A).
- F6 Split `config_editor.py` (1,953 lines): move `Rows`/`ConfigTable` and the YAML menu into their own modules (P2 R1-B).
- F7 Add an "agent-editable configs" row to DFDesign `standards/patterns.md` (P3 R1-C).
