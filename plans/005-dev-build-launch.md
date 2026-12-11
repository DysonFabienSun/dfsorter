# P5 — Launch the owner's DFSorter from a versioned dev build
<!-- File plans/005-dev-build-launch.md; ID P5. IDs: DFDesign standards/ids.md. -->

Status: in progress
Base: b78c755
Created: 2026-12-11 · Approved: 2026-12-11

> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal
The owner's Start menu DFSorter opens a frozen build of a specific commit instead of the source checkout, and keeps using the same catalogue database, settings and personal game configs as today. Development copies use the dev variant of the icon (same colours, negative tone, corner wedges), so they are never mistaken for a release in the Start menu, taskbar or window title.

## Context
- **Owner launch today:** `%APPDATA%\Microsoft\Windows\Start Menu\Programs\DFSorter.lnk` → `pythonw.exe "<repo>\launch.pyw"`. Created from `create-shortcut.ps1`, which writes `DFSorter.lnk` in the repo root and sets AppUserModelID `DFSorter.Desktop` through the property store. Measured 2026-12-11: window visible after 6.75 s cold and 1.67–1.74 s warm.
- **Release build:** `packaging/build-release.ps1` (CI only). It runs `uv sync --locked --no-dev --group build`, which would strip dev packages from the owner's `.venv`, and always writes `build/DFSorter-Windows-x64.zip`, which AGENTS.md forbids on this device. So the dev build gets its own script and must not call or reuse `build-release.ps1` as a whole. Reuse its PyInstaller invocation, the `qt.conf`/junction workaround for the comma in the repo path, and the copy of `PySide6/plugins`. PyInstaller 6.22.3 is already installed in `.venv` (dev group sync); no downloads are needed.
- **Frozen behaviour:** `src/dfsorter/app_paths.py` treats any frozen run as a portable release. `root()` returns the exe folder. `tool()` prefers bundled `bin/*.exe`. `agent_guide_path()` uses `configs/`. `prepare_agent_guide()`, `prepare_game_configs()` (merges `defaults/games` into `configs/games`) and `prepare_tip_configs()` run only when frozen. That is 6 `getattr(sys, "frozen", False)` checks. `release_update.installed_release(root)` reads `root/release.json`, and `ui.py` checks for updates when it exists. The repo root has no `release.json`.
- **Identity:** `launch.pyw:10` and `ui.py:1851` set AppUserModelID `DFSorter.Desktop`. `ui.py:283` and `ui.py:1853` set the window and app icon from `resources/mascot/dfsorter.ico`. `ui.py:282` sets the title `DFSorter`.
- **Single instance:** `ui.main()` locks `ROOT/data/dfsorter.lock`. With a shared root, the source run and the dev build exclude each other, which protects the shared database.
- **Tests:** `tests/test_portable_release.py` monkeypatches `app_paths.sys.frozen` in 7 tests. No test asserts the window title or AppUserModelID.
- **Patterns:** DFDesign `standards/patterns.md` → "Shortcut for a Python GUI app" (`create-shortcut.ps1`) and "Replace a playtest exe safely while it may be running" (dflow AGENTS.md "Playtest Builds": check for running instances, close, then replace; playtest folder `D:\2. Library\.SYS\DFlow`). Icon art lives in `DFDesign/art/icon-themes/dfsorter/` (`dfsorter.ico`, `mascot master.psd`, `taskbar-scale/`).

## Decisions
- Q1 Data: the dev build reads and writes this checkout's existing `data/` (catalogue database, settings, thumbnails, log, lock) and `configs/` (personal game configs, tips). Nothing is copied, moved or merged, and the owner's current setup carries on unchanged (owner: "keep my current data and configs … the database as well", 2026-12-11). Mechanism: the build writes `dev-build.json` next to `DFSorter.exe` with `{"root": "<repo path>", "version": "<x.y.z>", "commit": "<short hash>", "built": "<ISO time>"}`. `app_paths.root()` returns that `root` for a frozen run that has the file. A new predicate `portable_release()` (frozen and no `dev-build.json`) replaces the 6 frozen checks, so a dev build behaves like a source run: no defaults merge, tips seeding or agent-guide install, ffmpeg from PATH, the agent guide under `resources/`.
- Q2 Location and versions: one folder per build, `D:\2. Library\.SYS\DFSorter\<version>+<shorthash>\`. The build repoints the shortcut to the newest and keeps the newest 3 folders. It never deletes a folder whose `DFSorter.exe` is running (owner: recommended default).
- Q3 Trigger: manual, `packaging/build-dev.ps1`, run by the owner or an executor on request. No automatic builds (owner: recommended default).
- Q4 Uncommitted changes: the build refuses when `git status --porcelain` is non-empty, so every build matches exactly one commit (owner: recommended default).
- Q5 Updater: dev builds never check for or install updates. `installed_release(root)` returns `None` because the repo root has no `release.json`, and a test pins that this stays so for dev builds (owner: recommended default).
- Q6 Taskbar identity: source runs and dev builds use AppUserModelID `DFSorter.Dev`. Portable releases keep `DFSorter.Desktop` (owner: recommended default).
- Q7 Window title: dev build `DFSorter dev <version>+<shorthash>`, source run `DFSorter dev source`, portable release `DFSorter` (unchanged) (owner: recommended default).
- Q8 Source runs (`launch.pyw`, `uv run dfsorter`) use the dev icon and dev identity, like dev builds (owner: recommended default).
- Q9 Shortcuts: the Start menu `DFSorter.lnk` is repointed to the newest dev build (target `DFSorter.exe`, working directory the build folder, icon from the exe, AppUserModelID `DFSorter.Dev`). No source shortcut is kept. `create-shortcut.ps1` is retired in favour of the build script; delete it and update its patterns.md row in DFDesign (owner: recommended default).
- Q10 Freezer: PyInstaller `--onedir --windowed`, as in release builds. No Nuitka (owner: recommended default).
- Q11 Dev icon: same hue and artwork as the release, different tone and structure: a negative ground (#E8F1FE, navy line art, accents unchanged), solid corner wedges replacing the L ticks, and a blueprint grid at 48 px and up. No hue change and no badges (owner: DFSorter icon passes D1–D3, 2026-12-11, `art/icon-themes/dfsorter/FEEDBACK.md`; family rule DFDesign `design/mascot-and-icons.md` → "Dev-build icons"). The final art is `DFDesign/art/icon-themes/dfsorter/final/dfsorter-dev.ico` (16, 20, 24, 32, 48, 256 px), copied unchanged to `resources/mascot/dfsorter-dev.ico`. "Measurably different" (family rule): at 16 and 32 px, the dev icon's chroma-weighted mean OKLCH hue is within 10° of the release, and its alpha-weighted mean OKLab lightness differs by at least 25 points (0–100). The final measures 257° against 260° and 47 (16 px) and 58 (32 px) points.

## Constraints
- Portable release behaviour is unchanged. All `tests/test_portable_release.py` tests pass with `frozen` monkeypatched and no `dev-build.json`.
- Never generate `build/DFSorter-Windows-x64.zip` and never run `build-release.ps1` locally. Never run `uv sync --no-dev` on the owner's `.venv`.
- The owner's `data/`, `configs/games/` (including the personal Escape from Tarkov `mp5sd` setup) and `configs/tips/` are never written by the build script.
- The release icon `resources/mascot/dfsorter.ico` and its art are not changed.
- No new dependencies or downloads.

## Steps
- [x] S1 Baseline: copy the launch-timing method (Start the `.lnk`, poll `EnumWindows` until a visible top-level window whose title starts with `DFSorter` appears, close it, 4 runs) into `.scratch/2026-12-11-005/launch-time.ps1`, run it against the current source shortcut and record the timings. No commit. — check: the timings are recorded under Execution notes
- [x] S2 Add `dev_build()` (parsed `dev-build.json` or `None`), `portable_release()`, and the dev-root branch of `root()` to `app_paths.py`. Replace the 6 frozen checks per Q1. Add tests to `tests/test_portable_release.py`: with `frozen=True` and a `dev-build.json` pointing at a temp root, `root()` is that root; `prepare_game_configs()` returns `[]` and leaves `configs/games` untouched; `tool()` ignores a bundled `bin/`; `installed_release(root)` is `None`. — check: `uv run pytest tests/test_portable_release.py -q` passes
- [x] S3 Identity per Q6–Q8: one helper in `app_paths.py` (`app_identity()` → AppUserModelID, icon path, title) used by `launch.pyw`, `ui.main()` and `Window.__init__`. `launch.pyw` must stay import-light: compute the AppUserModelID there without importing Qt or the app (a source run is always dev). Window icon, app icon and title follow the helper. Add tests for the three cases (source, dev build, portable release). — check: `uv run pytest tests/test_portable_release.py -q -k identity` passes; a source launch shows the title `DFSorter dev source`
- [x] S4 Copy `D:\1. Workflow\2. Resources (for Projects)\DFS\DFDesign\art\icon-themes\dfsorter\final\dfsorter-dev.ico` unchanged to `resources/mascot/dfsorter-dev.ico` (Q11), and record its SHA-256 in Execution notes. Add `tests/test_app_icons.py`: decode both ICOs with Qt, check that both contain 16, 20, 24, 32, 48 and 256 px frames, and check the Q11 hue (within 10°) and lightness (≥ 25 points) criteria at 16 and 32 px. — check: `uv run pytest tests/test_app_icons.py -q` passes
- [ ] S5 Add `packaging/build-dev.ps1`. It refuses a dirty tree (Q4), reads the version from `pyproject.toml` and the short hash from git, and runs PyInstaller with the dev icon into `build/dev/dist` (work path `build/dev/work`, spec path `build/dev/spec`) using `uv run --no-sync`. It copies `PySide6/plugins` as the release script does, writes `dev-build.json`, and copies the result to `D:\2. Library\.SYS\DFSorter\<version>+<hash>\`. If that folder exists, it rebuilds only after checking that no `DFSorter.exe` from it is running. — check: on a clean tree, the script produces the folder, and `DFSorter.exe` launched directly opens with title `DFSorter dev <version>+<hash>`, the dev icon, and the owner's existing library
- [ ] S6 In the same script, repoint `%APPDATA%\Microsoft\Windows\Start Menu\Programs\DFSorter.lnk` per Q9, setting the AppUserModelID through the property-store code moved from `create-shortcut.ps1`. Prune to the newest 3 build folders, skipping any with a running `DFSorter.exe`. Delete `create-shortcut.ps1`, and update `packaging/README.md` with a short "Dev builds" section (how to build and where builds go). — check: after two builds from two commits, the shortcut targets the newer one; with 4 folders present, the oldest non-running folder is removed
- [ ] S7 Re-run `.scratch/2026-12-11-005/launch-time.ps1` against the repointed shortcut (4 runs, plus one first launch after a reboot if the owner agrees to reboot) and record the timings beside the S1 baseline. — check: timings recorded; the taskbar shows the dev icon, grouped separately from any portable release

## Acceptance checks
- [ ] `uv run pytest tests/test_portable_release.py tests/test_app_icons.py -q` → all pass (portable release unchanged; dev-build root and behaviour; identity per case; icon frames, hue within 10° and lightness difference ≥ 25 at 16 and 32 px)
- [ ] `(Get-FileHash resources/mascot/dfsorter-dev.ico).Hash` equals the hash of `DFDesign/art/icon-themes/dfsorter/final/dfsorter-dev.ico`
- [ ] `uv run ruff check src/dfsorter/app_paths.py src/dfsorter/ui.py launch.pyw tests/test_portable_release.py tests/test_app_icons.py` → clean
- [ ] `pwsh packaging/build-dev.ps1` with a modified tracked file → exits non-zero with a message about uncommitted changes, and nothing is built
- [ ] `pwsh packaging/build-dev.ps1` on a clean tree → `D:\2. Library\.SYS\DFSorter\<version>+<hash>\DFSorter.exe` and `dev-build.json` exist, `build/DFSorter-Windows-x64.zip` does not, and `git status` is clean afterwards
- [ ] Start menu → DFSorter: the window title is `DFSorter dev <version>+<hash>`, the library shows the same clips as before, Settings keep the owner's values, and `configs/games/*.yaml` hashes are unchanged before and after a launch
- [ ] Start menu entry, taskbar button and window icon at 100 % and 150 % scaling show the dev icon (pale ground, corner wedges), not the release icon (rubric: `DFDesign/art/icon-themes/dfsorter/final/dfsorter-dev-*.png`). Screenshots under `.scratch/2026-12-11-005/`
- [ ] Launch timings from S1 and S7 recorded side by side

## Out of scope
- Changing how CI builds releases, or the release icon.
- Nuitka or other compilers; Defender exclusions (owner's call, outside the repo).
- Automatic dev builds after commits or plan execution.

## Execution notes

Baseline: `0dcfe74`, 2026-12-11, clean tree. `uv run --no-sync pytest tests/test_portable_release.py -q` → 21 passed in 0.67 s.
- S1: `0dcfe74`, existing Start menu shortcut → `DFSorter` in 1.844 / 1.549 / 1.577 / 1.471 s, four runs in the current Windows session.
- S2: `uv run --no-sync pytest tests/test_portable_release.py -q` → 22 passed in 0.72 s.

- S3: `uv run --no-sync pytest tests/test_portable_release.py -q -k identity` → 3 passed, 22 deselected. Source shortcut opened `DFSorter dev source` in 1.520 s.

- S4: `uv run --no-sync pytest tests/test_app_icons.py -q` → 3 passed in 0.24 s. Both asset hashes are `4449483234F60366E20B1C54A8EF5EE259736653D2D56E0F0993E2732D230DED`.

- S2–S4 implementation commits: `d691d32`, `6608f44` and `e652952` respectively.

Paused after S4 at the coordinator's direction. The pause arrived after the S5 draft (`e5e649d`) had been committed and PyInstaller had started. The build was stopped during analysis and the S5 commit was reverted in `ce5cebe`. No installed build was created, and neither `create-shortcut.ps1` nor the Start menu shortcut was changed. S5–S7 and final acceptance checks remain open.

Blocked: The coordinator is revising Q2, Q3, Q8 and Q9 before the next implementation step.

## Review
