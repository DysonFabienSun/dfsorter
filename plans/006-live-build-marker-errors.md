# P6 — Clear start-up errors for a broken live build
<!-- File plans/006-live-build-marker-errors.md; ID P6. IDs: DFDesign standards/ids.md. -->

Status: ready
Base: d09c051
Created: 2026-12-11 · Approved: 2026-12-11

> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal
If the owner's live DFSorter build cannot find a valid link to the checkout's library, it says so in a dialog and exits. It never crashes silently, and it never opens an empty library in place of the real one. This lands before the next version tag, so the first live build includes it.

## Context
- P5 (done) added live builds. `src/dfsorter/app_paths.py` `live_build()` reads `live-build.json` next to a frozen `DFSorter.exe` and catches only `FileNotFoundError`. `root()` returns `Path(build["root"])`, and `ROOT = root()` runs when `app_paths` is first imported. `ui.py:55`, `widgets.py:57`, `theme.py:8` and eight other modules import `app_paths`, so `packaging/app_entry.py`'s `from dfsorter.ui import main` triggers it before any Qt application exists.
- Failure today (P5 review R1-A, idea F11): malformed JSON, a non-object, or a missing `root` raises at import, and the windowed app exits with no message. If `root` points at a folder that no longer exists (the checkout was moved or renamed), `ui.main()` runs `(ROOT / "data").mkdir(...)` and the app opens a new empty library there.
- `packaging/build-live.ps1` writes the marker as `{"root", "tag", "commit", "built"}`. Live tests: `tests/test_portable_release.py` (`live_build` fixture; `test_live_build_uses_checkout_without_portable_setup`, `test_live_build_identity`, `test_live_build_resource_and_data_paths`).
- AGENTS.md "Application Language": messages are impersonal (no "you"/"your").

## Decisions
- Q1 Invalid marker: when `live-build.json` exists but is not valid UTF-8 JSON, is not an object, or lacks a non-empty string `root`, the app shows a dialog naming the file and the problem, then exits with code 1. It never falls back to another data folder (owner: P6 Q1 `ok`, 2026-12-11).
- Q2 Missing checkout: when `root` is not an existing directory, the app shows a dialog naming that folder, saying it was not found and that the live build should be rebuilt (or the folder restored), then exits with code 1. It creates nothing (owner: P6 Q2 `ok`, 2026-12-11).
- Q3 Mechanism: a new side-effect-free module `src/dfsorter/startup_error.py` defines `class LiveBuildError(Exception)` and `show_startup_error(message: str) -> None`, which calls Win32 `MessageBoxW` through `ctypes` (title `DFSorter`, `MB_OK | MB_ICONERROR`). No Qt is needed, because the error fires before `QApplication` exists. On non-Windows, it writes to stderr. `live_build()` raises `LiveBuildError` with the final message text for both cases. A missing marker still returns `None`, as now. `packaging/app_entry.py` imports `startup_error` first, wraps `from dfsorter.ui import main` in `try/except LiveBuildError`, and on error calls `show_startup_error(str(error))` and `sys.exit(1)`. Source runs and portable releases have no marker and are unaffected (planner default).
- Q4 Wording (impersonal, per AGENTS.md):
  - Invalid: `The live build marker is invalid.\n\n<marker path>\n<reason>\n\nRebuild the live build with packaging/build-live.ps1.`, where `<reason>` is one of `The file is not valid JSON.`, `The file does not contain a JSON object.`, `The "root" entry is missing or empty.`
  - Missing checkout: `The DFSorter checkout for this live build was not found.\n\n<root path>\n\nThe library, settings and game configs are stored there. Restore the folder or rebuild the live build with packaging/build-live.ps1.`
  (planner default)

## Constraints
- No change for source runs, portable releases, or a valid live build. Existing `tests/test_portable_release.py` tests pass unchanged.
- Never create, move or modify anything under the marker's `root` when validation fails.
- No version tag, push or live build in this plan (the owner approves the tag after P6; an agent then asks before building).
- No new dependencies.

## Steps
- [ ] S1 Baseline: `uv run --no-sync pytest tests/test_portable_release.py -q`; record the result. No commit. — check: result recorded
- [ ] S2 Add `src/dfsorter/startup_error.py` per Q3, and make `live_build()` validate per Q1, Q2 and Q4. Add tests to `tests/test_portable_release.py`, using the existing `live_build` fixture pattern (monkeypatched `frozen` and `sys.executable`, temp marker): malformed JSON, a JSON list, missing `root`, empty `root`, and a non-existent `root` each raise `LiveBuildError` with the Q4 text and create nothing; a valid marker still returns the dict. — check: `uv run --no-sync pytest tests/test_portable_release.py -q` passes
- [ ] S3 Update `packaging/app_entry.py` per Q3. Add a test that runs the entry logic in a subprocess with `frozen` simulated and a broken marker, `show_startup_error` patched to print, and asserts exit code 1 and the printed message. Factor the entry body into a small `run()` function if that makes it testable. — check: the new test passes
- [ ] S4 Frozen check: `pwsh -NoProfile -File packaging/build-live.ps1 -Ref HEAD -OutDir .scratch/2026-12-11-006/live-HEAD -NoShortcut`. (a) Replace its `live-build.json` with invalid JSON, launch `DFSorter.exe`, confirm a `DFSorter` error dialog with the Q4 invalid text, close it, confirm exit code 1. (b) Set `root` to a non-existent path, launch, confirm the Q4 missing-checkout dialog, close it, confirm exit code 1 and that the path still does not exist. (c) Restore the original marker and confirm the app opens normally with the owner's library. Capture screenshots of both dialogs under `.scratch/2026-12-11-006/`, then delete `live-HEAD`. Close dialogs programmatically (`WM_CLOSE` to the dialog window) rather than with the owner's mouse. — check: all three observed and recorded

## Acceptance checks
- [ ] `uv run --no-sync pytest tests/test_portable_release.py -q` → all pass, including the new marker and entry tests
- [ ] `uv run --no-sync ruff check src/dfsorter/startup_error.py src/dfsorter/app_paths.py packaging/app_entry.py tests/test_portable_release.py` → clean
- [ ] Frozen build with an invalid marker → `DFSorter` dialog with the Q4 invalid text; exit code 1 after closing (screenshot)
- [ ] Frozen build with a missing `root` → Q4 missing-checkout dialog; exit code 1; the path is still absent (screenshot)
- [ ] Frozen build with the original marker → opens normally with the owner's library
- [ ] `git status` clean, `git worktree list` shows only the main checkout, Start menu shortcuts unchanged

## Out of scope
- Version tag, push and the first live build (next, with the owner).
- Other start-up failures (missing libmpv and so on); the P4 F10 Shiboken symbol check.

## Execution notes

## Review
