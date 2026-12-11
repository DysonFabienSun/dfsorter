# P5 — Live DFSorter from a tagged local build, source run as DFSorter Dev
<!-- File plans/005-dev-build-launch.md; ID P5. IDs: DFDesign standards/ids.md. -->

Status: review
Base: b78c755
Created: 2026-12-11 · Approved: 2026-12-11 · Revised after S4: 2026-12-11 (re-approved 2026-12-11)

> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal
The owner gets two Start menu entries on the same database, settings and personal configs. **DFSorter** (release icon) runs a frozen build of a released version tag, so it stays stable and changes only when the owner agrees to a new build. **DFSorter Dev** (dev icon) runs the source checkout, always the newest code. Agents never rebuild DFSorter on their own: after a version tag is pushed, they ask the owner whether to build it.

## Context
- **Owner launch today:** `%APPDATA%\Microsoft\Windows\Start Menu\Programs\DFSorter.lnk` → `pythonw.exe "<repo>\launch.pyw"`. Created from `create-shortcut.ps1`, which writes `DFSorter.lnk` in the repo root (the owner copied it into the Start menu). Measured 2026-12-11: 6.75 s cold, about 1.5–1.8 s warm (S1).
- **Done before the revision (S1–S4):** `app_paths.py` has `dev_build()` (reads `dev-build.json` next to a frozen exe), `portable_release()` (frozen and no marker), the checkout-root branch of `root()` and `app_identity()` (`d691d32`, `6608f44`). `launch.pyw`, `ui.main()` and `Window.__init__` use `app_identity()`. Source runs get `DFSorter.Dev`, the dev icon and the title `DFSorter dev source`. Dev builds currently get the dev identity. `resources/mascot/dfsorter-dev.ico` and `tests/test_app_icons.py` are added (`e652952`). S5 was drafted, then reverted (`ce5cebe`).
- **Resources resolve from the data root:** `ROOT` serves both user data and app resources. User data: `configs/` (12 uses), `data/` (8), `cache/` (4), `backups/` (1). App resources: `widgets.py:60` `ICONS = ROOT / "resources/icons"`, `theme.py:236–241` (three icon SVGs), `app_paths.py:45` (`resources/mascot`), `mpv_backend.py:16` (`runtime/mpv`), `agent_guide_path()` (`resources/agent-skill`), `tool()` (`bin/`). With `root()` returning the checkout, a frozen build would load icons, mascot and libmpv from the owner's working tree, so in-progress dev changes (a renamed icon, a new libmpv) would leak into the stable build. `runtime/mpv/` is git-ignored (installed by `setup-playback.ps1`). `resources/icons` (60 files), `resources/mascot` (3) and `resources/agent-skill` are tracked.
- **Release build:** `packaging/build-release.ps1` (CI only). It runs `uv sync --locked --no-dev --group build`, which would strip dev packages from the owner's `.venv`, and always writes `build/DFSorter-Windows-x64.zip`, which AGENTS.md forbids on this device. The live build gets its own script. Reuse the release script's PyInstaller invocation, the `qt.conf`/junction workaround for the comma in the repo path, the `PySide6/plugins` copy, and its resource copies (`resources/icons`, mascot ICO, `runtime/mpv` DLL and licences). PyInstaller 6.22.3 is already in `.venv`; no downloads.
- **Tags:** latest `v1.3.0` (`390dacc`), which predates P5. A build of `v1.3.0` would not understand the live-build marker, so the first usable live build is the first tag after P5 lands.
- **Updater:** `installed_release(root)` reads `root/release.json`; the checkout has none, so checkout-rooted builds never check for updates.
- **Single instance:** `ui.main()` locks `ROOT/data/dfsorter.lock`. With a shared data root, DFSorter and DFSorter Dev exclude each other.
- **Patterns:** DFDesign `standards/patterns.md` → "Shortcut for a Python GUI app" (`create-shortcut.ps1`) and "Replace a playtest exe safely while it may be running" (dflow AGENTS.md "Playtest Builds"). Dev icon rule: DFDesign `design/mascot-and-icons.md` → "Dev-build icons".

## Decisions
- Q1 Data: the live build reads and writes this checkout's `data/`, `configs/`, `cache/` and `backups/`. Nothing is copied, moved or merged (owner: "keep my current data and configs … the database as well", 2026-12-11). Mechanism (from S2, renamed per Q12): `live-build.json` next to `DFSorter.exe` holds `{"root": "<repo path>", "tag": "vX.Y.Z", "commit": "<short hash>", "built": "<ISO time>"}`. The data root is that `root`, and config handling matches a source run (no defaults merge, tips seeding or agent-guide install).
- Q2 Location and versions: one folder per tag, `D:\2. Library\.SYS\DFSorter\vX.Y.Z\`. A build repoints DFSorter to itself and keeps the newest 3 folders for rollback, never deleting a folder whose `DFSorter.exe` is running. An existing tag folder is never rebuilt silently: the script refuses unless run with `-Force` at the owner's request (owner: recommended default).
- Q3 Trigger (revised): no automation, CI or hooks. The owner decides. AGENTS.md gets a "Live builds" rule: run `packaging/build-live.ps1` only when the owner asks. After pushing a version tag (which already needs the owner's approval), ask "Build live DFSorter vX.Y.Z now?" and build only on a yes. Never rebuild after ordinary commits or plan work (owner, 2026-12-11: agents get "trigger happy with rebuilding … I want to make sure that my stable version is actually stable"; "no further than … an instruction that asks the user").
- Q4 Source (revised): `build-live.ps1 -Tag vX.Y.Z` builds exactly that tag. It checks the tag out into a temporary `git worktree` under `build/live/src-<tag>`, so uncommitted or newer work in the checkout can never enter the build. It refuses a missing tag or one not matching `^v\d+\.\d+\.\d+$`. It also refuses when the tag's `uv.lock` differs from the checkout's `uv.lock`, because the build uses the checkout's `.venv` and would otherwise mix newer packages with older code. The worktree is removed afterwards, including on failure.
- Q5 Updater: live builds never check for or install updates (owner: recommended default).
- Q6 Identity (revised): live build = release identity (AppUserModelID `DFSorter.Desktop`, release icon `dfsorter.ico` for window, app and exe, title `DFSorter`). Source run = dev identity (`DFSorter.Dev`, dev icon, title `DFSorter dev source`; already implemented). Portable GitHub releases unchanged (owner, 2026-12-11).
- Q7 Window title: covered by Q6. The live build's tag and commit live in its marker and folder name.
- Q8 Source runs (`launch.pyw`, `uv run dfsorter`): dev identity per Q6 (unchanged from S3).
- Q9 Shortcuts: two Start menu entries in `%APPDATA%\Microsoft\Windows\Start Menu\Programs\`. `DFSorter.lnk` → `<tag folder>\DFSorter.exe` (working directory the folder, icon from the exe, AppUserModelID `DFSorter.Desktop`), written by `build-live.ps1`. `DFSorter Dev.lnk` → `pythonw.exe "<repo>\launch.pyw"` (working directory the repo, icon `resources\mascot\dfsorter-dev.ico`, AppUserModelID `DFSorter.Dev`), written by `create-shortcut.ps1`. That script is kept, writes straight into the Start menu, and no longer writes a repo-root `DFSorter.lnk`. Both scripts dot-source one helper `packaging/shortcut.ps1` that holds the property-store code moved out of `create-shortcut.ps1`.
- Q10 Freezer: PyInstaller `--onedir --windowed`, as in release builds.
- Q11 Dev icon: unchanged, done in S4. Used only by source runs and `DFSorter Dev.lnk`.
- Q12 Naming: the frozen build is the "live build". Rename the S2/S3 code: `dev-build.json` → `live-build.json`, `dev_build()` → `live_build()`, tests likewise. "Dev" means only the source run.
- Q13 Running both: shared lock, so only one runs at a time; starting the second does nothing. No change.
- Q14 Resources (new): a live build loads app resources from its own folder: `resources/icons`, `resources/mascot`, `resources/agent-skill` (copied from the tag's worktree) and `runtime/mpv` (copied from the checkout's installed copy, as the release script does). Only user data (Q1) comes from the checkout. In `app_paths.py`, add `RESOURCE_ROOT`: the exe folder for a live build, otherwise equal to `ROOT`. Point the six resource sites listed in Context at it. Source runs and portable releases behave as now.

## Constraints
- Portable release behaviour is unchanged. All `tests/test_portable_release.py` portable-release tests pass with `frozen` monkeypatched and no marker file.
- Never generate `build/DFSorter-Windows-x64.zip` and never run `build-release.ps1` locally. Never run `uv sync --no-dev` on the owner's `.venv`.
- The owner's `data/`, `configs/games/` (including the personal Escape from Tarkov `mp5sd` setup) and `configs/tips/` are never written by the build or shortcut scripts.
- The release icon `resources/mascot/dfsorter.ico` and its art are not changed.
- No version tag, release-preparation commit or push is part of this plan. Do not repoint `DFSorter.lnk` during this plan: the first real live build happens after the next tag, with the owner's yes.
- No new dependencies or downloads.

## Steps
- [x] S1 Baseline launch timing of the current source shortcut (`.scratch/2026-12-11-005/launch-time.ps1`). — done
- [x] S2 Checkout-rooted frozen builds in `app_paths.py`, with tests. — done (`d691d32`)
- [x] S3 `app_identity()` used by `launch.pyw`, `ui.main()` and `Window.__init__`, with tests. — done (`6608f44`)
- [x] S4 Dev icon asset and `tests/test_app_icons.py`. — done (`e652952`)
- [x] S5 Apply Q12 (rename to `live-build.json` / `live_build()`) and Q6: `app_identity()` returns the release identity for a live build. Update tests to cover source (dev), live build (release) and portable release (release). — check: `uv run pytest tests/test_portable_release.py tests/test_app_icons.py -q` passes; `rg -n "dev-build|dev_build" src tests launch.pyw` finds nothing
- [x] S6 Apply Q14: add `RESOURCE_ROOT` and move the six resource sites onto it. Add tests: with `frozen=True` and a `live-build.json` pointing at a temp data root, `ICONS`-style resolution (via a helper such as `resource_path("resources/icons")`) points at the exe folder and data paths point at the temp root. Source and portable cases resolve resources under `ROOT`. — check: `uv run pytest tests/test_portable_release.py -q` passes; `rg -n 'ROOT / "(resources|runtime)' src` finds nothing
- [x] S7 Add `packaging/shortcut.ps1` (shortcut writer with the AppUserModelID property store, moved from `create-shortcut.ps1`). Update `create-shortcut.ps1` to write `DFSorter Dev.lnk` into the Start menu per Q9 and stop writing the repo-root `DFSorter.lnk`. Run it once. — check: `DFSorter Dev.lnk` exists in the Start menu folder, targets `pythonw.exe "<repo>\launch.pyw"` with the dev icon, and opens `DFSorter dev source` with the dev icon on the taskbar; `DFSorter.lnk` is untouched
- [x] S8 Add `packaging/build-live.ps1 -Tag vX.Y.Z [-Force]` per Q2, Q4 and Q14. For verification only, add `-Ref <git ref> -OutDir <dir> -NoShortcut`: it builds any ref into the given folder, with no shortcut change and no pruning. Document both in a "Live and dev launches" section of `packaging/README.md`. Verify with `-Ref HEAD -OutDir .scratch/2026-12-11-005/live-HEAD -NoShortcut` on a clean tree. — check: the output folder has `DFSorter.exe`, `live-build.json`, `resources/icons`, `resources/mascot`, `runtime/mpv/libmpv-2.dll`; launching that exe directly opens `DFSorter` with the release icon and the owner's library; temporarily renaming one checkout icon (then restoring it) does not affect the built app's icons
- [x] S9 Add the "Live builds" rule (Q3) to `AGENTS.md`, in its own section after "Version Tag Commits": run `build-live.ps1` only when the owner asks; after pushing a version tag, ask whether to build that tag; never rebuild after ordinary commits or plan work; never use `-Force` without the owner's request. — check: diff review
- [x] S10 Time the `.scratch/2026-12-11-005/live-HEAD/DFSorter.exe` build directly and `DFSorter Dev.lnk`, 4 runs each, and record them beside the S1 baseline. Then delete `.scratch/2026-12-11-005/live-HEAD` and its worktree remnants. — check: timings recorded

## Acceptance checks
- [x] `uv run pytest tests/test_portable_release.py tests/test_app_icons.py -q` → all pass (portable unchanged; live data root and resource root; identity for source, live and portable; dev icon criteria)
- [x] `rg -n "dev-build|dev_build" src tests launch.pyw packaging` → no matches; `rg -n 'ROOT / "(resources|runtime)' src` → no matches
- [x] `uv run ruff check src/dfsorter launch.pyw tests/test_portable_release.py tests/test_app_icons.py` → clean
- [x] `pwsh packaging/build-live.ps1 -Tag v9.9.9` (missing tag) and `-Tag main` (bad format) → each exits non-zero with a clear message, and nothing is built
- [x] `pwsh packaging/build-live.ps1 -Tag v1.3.0` → refuses before building, because `v1.3.0`'s `uv.lock` differs from the checkout's (or, if identical, the executor records that and shows the refusal path with a temporary local tag on a commit with a different lock, deleting the tag afterwards)
- [x] The `-Ref HEAD -OutDir … -NoShortcut` build from S8 → contents as listed, `git status` clean, `git worktree list` shows no leftover worktree, `build/DFSorter-Windows-x64.zip` absent, Start menu `DFSorter.lnk` unchanged
- [x] Built exe from S8: title `DFSorter`, release icon in taskbar and window, same clips and settings as the source run; `configs/games/*.yaml` hashes unchanged before and after a launch
- [x] Start menu → **DFSorter Dev**: title `DFSorter dev source`, dev icon in the Start menu, taskbar and window, grouped separately from the built exe; with the built exe open, DFSorter Dev opens no second window (Q13). Screenshots under `.scratch/2026-12-11-005/`
- [x] `AGENTS.md` "Live builds" section states the Q3 rule
- [x] Launch timings from S1 and S10 recorded side by side

## Out of scope
- Pushing a version tag and the first real live build. These happen after P5 with the owner: tag, then "Build live DFSorter vX.Y.Z now?"
- Changing how CI builds releases, or the release icon.
- Automatic builds of any kind; Nuitka; Defender exclusions.

## Execution notes

Baseline: `0dcfe74`, 2026-12-11, clean tree. `uv run --no-sync pytest tests/test_portable_release.py -q` → 21 passed in 0.67 s.
- S1: `0dcfe74`, existing Start menu shortcut → `DFSorter` in 1.844 / 1.549 / 1.577 / 1.471 s, four runs in the current Windows session.
- S2: `uv run --no-sync pytest tests/test_portable_release.py -q` → 22 passed in 0.72 s.

- S3: `uv run --no-sync pytest tests/test_portable_release.py -q -k identity` → 3 passed, 22 deselected. Source shortcut opened `DFSorter dev source` in 1.520 s.

- S4: `uv run --no-sync pytest tests/test_app_icons.py -q` → 3 passed in 0.24 s. Both asset hashes are `4449483234F60366E20B1C54A8EF5EE259736653D2D56E0F0993E2732D230DED`.

- S2–S4 implementation commits: `d691d32`, `6608f44` and `e652952` respectively.

Paused after S4 at the coordinator's direction. The pause arrived after the S5 draft (`e5e649d`) had been committed and PyInstaller had started. The build was stopped during analysis and the S5 commit was reverted in `ce5cebe`. No installed build was created, and neither `create-shortcut.ps1` nor the Start menu shortcut was changed. S5–S7 and final acceptance checks remain open.

Revised by the planner after S4 (2026-12-11): Q2, Q3, Q4, Q6, Q7 and Q9 changed; Q12–Q14 added; steps S5–S10 replace the old S5–S7. Re-approved by the owner 2026-12-11; executor resumes at the new S5.

- Revised S5: `uv run --no-sync pytest tests/test_portable_release.py tests/test_app_icons.py -q` → 28 passed in 0.80 s. `rg -n 'dev-build|dev_build' src tests launch.pyw` → no matches.

- Revised S6: `uv run --no-sync pytest tests/test_portable_release.py -q` → 26 passed in 0.78 s. `rg -n 'ROOT / "(resources|runtime)' src` → no matches.

- Revised S7: `pwsh -NoProfile -File create-shortcut.ps1` created `DFSorter Dev.lnk`; WScript and the Shell property store returned the source target, dev ICO and `DFSorter.Dev`. The shortcut opened `DFSorter dev source`. Original `DFSorter.lnk` SHA-256 remained `CA2E160B36A101615E57A6F2DFD8A2BD7C0C68F24185AD13B3E9678CB40CFBEA`. Visual evidence is under the acceptance checks below.

- Revised S8: `7cd0522`; `pwsh -NoProfile -File packaging/build-live.ps1 -Ref HEAD -OutDir .scratch/2026-12-11-005/live-HEAD -NoShortcut` built the expected exe, marker, icons, mascot, agent guide and libmpv. The build worktree was removed. The exe opened `DFSorter` with the release icon and the same 244 clips across two folders as the source run. While checkout `chevron-down.svg` was renamed, the bundled UI still displayed icons, and the checkout icon was restored. The original shortcut was unchanged.

- Revised S9: `git diff -- AGENTS.md` verified the owner-only build trigger, the question after approved tag pushes, and owner approval for `-Force`.

- Revised S10: `pwsh -NoProfile -File .scratch/2026-12-11-005/launch-time.ps1 -LaunchPath <exe-or-shortcut>`, four runs for each launch in the current Windows session.

| Launch | Run 1 | Run 2 | Run 3 | Run 4 |
|---|---:|---:|---:|---:|
| S1 original source shortcut | 1.844 s | 1.549 s | 1.577 s | 1.471 s |
| S10 frozen verification exe | 1.759 s | 1.586 s | 1.425 s | 1.408 s |
| S10 DFSorter Dev shortcut | 1.743 s | 1.602 s | 1.597 s | 1.580 s |

The verification folder was sent to the Recycle Bin. `git worktree list` showed only the main checkout, and `build/live/src-verification` was absent.

### Final verification

- Code at `d8071db`: `uv run --no-sync pytest tests/test_portable_release.py tests/test_app_icons.py -q` → 29 passed in 0.74 s. `uv run --no-sync ruff check src/dfsorter launch.pyw tests/test_portable_release.py tests/test_app_icons.py` → all checks passed. Both prescribed `rg` checks returned no matches.
- Packaging at `7cd0522`: the verification build succeeded in 47.6 s of PyInstaller time and recorded `HEAD` / `7cd0522` in its marker. The checkout was clean before and after. No portable ZIP, extra worktree or change to the original Start menu shortcut was found.
- `pwsh -NoProfile -File packaging/build-live.ps1 -Tag v9.9.9` and `-Tag main` both exited 1 before building, with the missing-tag and bad-format messages respectively.
- `v1.3.0` and the checkout both had lock blob `56871b85169a5ff1d61347bb6579c2dc644dc02f`. The script refused the original tag because it predates marker support. To exercise the lock-mismatch refusal without creating a tag, I added a temporary comment to the checkout lock and retried `-Tag v1.3.0`: exit 1 with the expected lock-mismatch message. The original bytes were restored and verified by SHA-256.
- Windows reported the Start menu entries as `DFSorter.Desktop` and `DFSorter.Dev`. Shell extraction showed the dev ICO on the new shortcut. The windows used the release and dev icons respectively, with matching icons and distinct names on the taskbar. Both showed 244 clips across two capture folders, and all 11 game YAMLs and the settings file retained their SHA-256 hashes. A source launch with the frozen app open exited with code 0 without opening a second window.
- `git diff -- AGENTS.md` before the S9 commit confirmed the owner-only trigger and force rule.

Evidence: `.scratch/2026-12-11-005/` contains `build-live.txt`, `build-refusals.txt`, the three timing logs, `dev-shell-icon.png`, `dev-window.png`, `live-window.png`, `dev-taskbar.png`, and `live-taskbar.png`. The Start menu icon was verified from the actual shortcut's Shell-rendered icon.

Follow-ups: The first installed live build remains an owner-approved action after the next version tag. Production shortcut publication, overwrite and pruning were outside this verification run.

Blocked: None.

Summary: The revised live build freezes tagged code and resources while sharing the checkout's catalogue and preferences with DFSorter Dev. The source shortcut is installed. The original DFSorter shortcut is unchanged.

## Review

### R1 — 2026-12-11
Verdict: pass
Reviewed: b78c755..c8aeca2
Checks run:
- `uv run --no-sync pytest tests/test_portable_release.py tests/test_app_icons.py -q` → 29 passed; ruff clean; both `rg` scans empty, accepted from Execution notes at d8071db (later commits touch only packaging, AGENTS.md and the plan)
- `build-live.ps1` refusals (`-Tag v9.9.9`, `-Tag main`, `-Tag v1.3.0` without marker support, lock mismatch), the `-Ref HEAD` verification build, the shared-lock check, config and settings hash checks, shortcut identities and screenshots, accepted from Execution notes at 7cd0522 / c8aeca2
- Diff review (run by the reviewer): matches Q1–Q14. `portable_release()` replaces every frozen check. `RESOURCE_ROOT` covers the six resource sites. `app_identity()` gives frozen builds the release identity and source runs the dev identity. `build-live.ps1` builds only from a detached worktree, removes it in `finally`, publishes through a staged move with backup and rollback, refuses existing folders without `-Force`, guards running builds, and prunes to the newest 3 while skipping running builds. AGENTS.md "Live Builds" states the Q3 rule.
- `.venv` has an editable install (`_editable_impl_dfsorter.pth` → checkout `src`), and the executor's `-Ref HEAD` verification could not show which source PyInstaller froze (run by the reviewer). `pwsh -NoProfile -File packaging/build-live.ps1 -Ref f3493bf -OutDir .scratch/2026-12-11-005-review/live-f3493bf -NoShortcut` → build OK; `build/live/work/DFSorter/Analysis-00.toc` records `dfsorter.widgets` and `dfsorter.app_paths` from `build\live\src-verification\src\…`, not the checkout. Tag builds freeze the tag's code. Output folder deleted; `git worktree list` shows only the main checkout; tree clean.
Findings:
- **R1-A** [note] `src/dfsorter/app_paths.py` `live_build()`: a malformed `live-build.json` raises at import (`ROOT = root()`), so the live app fails to start with no message. A marker whose `root` no longer exists (for example, the checkout was moved) makes the app create an empty `data/` there and open an empty library without warning. Follow-up: validate the marker and show an error instead.
- **R1-B** [note] Until the first tagged live build, the Start menu `DFSorter.lnk` still launches the source with AppUserModelID `DFSorter.Desktop` while the process sets `DFSorter.Dev`, so its taskbar button may group with DFSorter Dev and show the dev icon. This resolves when the first approved live build repoints the shortcut.
- **R1-C** [note] DFDesign `standards/patterns.md`: update "Shortcut for a Python GUI app" to `packaging/shortcut.ps1` and `create-shortcut.ps1` (DFSorter Dev). Add a row "Frozen live build sharing a dev checkout's data" (`packaging/build-live.ps1`, `app_paths.live_build()` / `RESOURCE_ROOT`, AGENTS.md "Live Builds"). Owner's call.
