# P6 — Clear start-up errors for a broken live build
<!-- File plans/006-live-build-marker-errors.md; ID P6. IDs: DFDesign standards/ids.md. -->

Status: done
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
- [x] S1 Baseline: `uv run --no-sync pytest tests/test_portable_release.py -q`; record the result. No commit. — check: result recorded
- [x] S2 Add `src/dfsorter/startup_error.py` per Q3, and make `live_build()` validate per Q1, Q2 and Q4. Add tests to `tests/test_portable_release.py`, using the existing `live_build` fixture pattern (monkeypatched `frozen` and `sys.executable`, temp marker): malformed JSON, a JSON list, missing `root`, empty `root`, and a non-existent `root` each raise `LiveBuildError` with the Q4 text and create nothing; a valid marker still returns the dict. — check: `uv run --no-sync pytest tests/test_portable_release.py -q` passes
- [x] S3 Update `packaging/app_entry.py` per Q3. Add a test that runs the entry logic in a subprocess with `frozen` simulated and a broken marker, `show_startup_error` patched to print, and asserts exit code 1 and the printed message. Factor the entry body into a small `run()` function if that makes it testable. — check: the new test passes
- [x] S4 Frozen check: `pwsh -NoProfile -File packaging/build-live.ps1 -Ref HEAD -OutDir .scratch/2026-12-11-006/live-HEAD -NoShortcut`. (a) Replace its `live-build.json` with invalid JSON, launch `DFSorter.exe`, confirm a `DFSorter` error dialog with the Q4 invalid text, close it, confirm exit code 1. (b) Set `root` to a non-existent path, launch, confirm the Q4 missing-checkout dialog, close it, confirm exit code 1 and that the path still does not exist. (c) Restore the original marker and confirm the app opens normally with the owner's library. Capture screenshots of both dialogs under `.scratch/2026-12-11-006/`, then delete `live-HEAD`. Close dialogs programmatically (`WM_CLOSE` to the dialog window) rather than with the owner's mouse. — check: all three observed and recorded

## Acceptance checks
- [x] `uv run --no-sync pytest tests/test_portable_release.py -q` → all pass, including the new marker and entry tests
- [x] `uv run --no-sync ruff check src/dfsorter/startup_error.py src/dfsorter/app_paths.py packaging/app_entry.py tests/test_portable_release.py` → clean
- [x] Frozen build with an invalid marker → `DFSorter` dialog with the Q4 invalid text; exit code 1 after closing (screenshot)
- [x] Frozen build with a missing `root` → Q4 missing-checkout dialog; exit code 1; the path is still absent (screenshot)
- [x] Frozen build with the original marker → opens normally with the owner's library
- [x] `git status` clean, `git worktree list` shows only the main checkout, Start menu shortcuts unchanged

## Out of scope
- Version tag, push and the first live build (next, with the owner).
- Other start-up failures (missing libmpv and so on); the P4 F10 Shiboken symbol check.

## Execution notes

Baseline: `4e47ededd56188cb788d8a0e2bd23832fe9cb3d9`, 2026-12-11. Clean main checkout, only worktree. The P6 source and test files match `d09c051`.
- S1: `uv run --no-sync pytest tests/test_portable_release.py -q` → 26 passed in 0.71 s.
- S2: `f59efd8`; `uv run --no-sync pytest tests/test_portable_release.py -q` → 34 passed in 0.79 s. The valid marker fixture now creates its checkout before calling the validator. Existing test bodies are unchanged.
- S3: `7ba1fae`; `uv run --no-sync pytest tests/test_portable_release.py -q -k frozen_entry` → 1 passed, 34 deselected in 0.48 s. The actual entry script reported the exact expected message, exited 1 and created nothing.
- S4: `7ba1fae`; `pwsh -NoProfile -File packaging/build-live.ps1 -Ref HEAD -OutDir .scratch/2026-12-11-006/live-HEAD -NoShortcut` → successful build in 43.3 s of PyInstaller time. After verification, the scratch bundle was sent to the Recycle Bin.

Final acceptance at `7ba1fae`:

- `uv run --no-sync pytest tests/test_portable_release.py -q` → 35 passed in 0.99 s.
- `uv run --no-sync ruff check src/dfsorter/startup_error.py src/dfsorter/app_paths.py packaging/app_entry.py tests/test_portable_release.py` → `All checks passed!`
- `pwsh -NoProfile -File .scratch/2026-12-11-006/check-frozen.ps1` → both broken markers produced native `DFSorter` dialogs with the exact Q4 text and exited 1 after `WM_CLOSE`. The missing checkout path stayed absent. With the original marker restored byte for byte, DFSorter opened in Dark mode with the checkout's lock and showed 244 clips across two capture folders. The checkout database matched those counts. The normal window closed with exit 0.
- `git diff --check` → clean. `git worktree list` → only `main`. The paths and SHA-256 hashes of both Start menu shortcuts matched the pre-build snapshot. `git status --short` was clean after the plan record commit.

Evidence: `.scratch/2026-12-11-006/` contains `invalid-marker.png`, `missing-checkout.png`, `original-marker.png`, `frozen-check.txt`, `build-live.txt` and `shortcuts-before.json`.

Follow-ups: The first installed live build remains a separately approved action. Marker read failures such as access denied fall outside the decoding and checkout validation in Q1 and Q2.

Blocked: None.

Summary: Frozen live builds now validate marker contents and the checkout directory during startup. The entry point displays the validation error before Qt creates its application and exits with code 1. The frozen verification confirmed both failure dialogs and normal startup with the existing catalogue.

## Review

### R1 — 2026-12-11
Verdict: pass
Reviewed: d09c051..f6e170d
Checks run:
- `uv run --no-sync pytest tests/test_portable_release.py -q` → 35 passed; scoped ruff clean, accepted from Execution notes at 7ba1fae (only the plan record follows)
- Frozen verification (invalid marker dialog, missing-checkout dialog, exit code 1, path left absent, normal start with the original marker, shortcuts unchanged), accepted from Execution notes at 7ba1fae with `.scratch/2026-12-11-006/frozen-check.txt`
- Diff review (run by the reviewer): matches Q1–Q4. `startup_error.py` has no side effects and is imported before `dfsorter.ui`. `live_build()` validates JSON, object type, `root` and the directory, and a missing marker still returns `None`. Message texts match Q4 and are impersonal. Existing test bodies are unchanged.
- `.scratch/2026-12-11-006/missing-checkout.png` inspected (run by the reviewer): native `DFSorter` error dialog with the Q4 text and the absent path
Findings:
- **R1-A** [note] `live_build()` catches only `FileNotFoundError`, `UnicodeDecodeError` and `JSONDecodeError`. Another `OSError` reading the marker (for example access denied) still escapes at import with no message. Follow-up idea.
