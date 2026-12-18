# P37 — A per-user Windows installer and a Start menu shortcut action
<!-- File plans/037-windows-installer.md; ID P37. IDs: DFDesign standards/ids.md. -->

Status: done
Base: 98e939f
Created: 2026-12-18 · Approved: 2026-12-18

> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal
New users can install DFSorter with a normal Setup.exe that adds a Start menu shortcut and an Apps & Features entry. The installed copy behaves exactly like the portable ZIP: library and settings in its own folder, the same in-app updates. Any release copy, including an extracted ZIP, can create or repair its Start menu shortcut from the cog menu.

## Context
- **Portable layout.** `src/dfsorter/app_paths.py`: `portable_release()` (frozen and no `live-build.json`), `root()` = folder of `DFSorter.exe`; `data/`, `configs/`, `cache/`, `backups/` live there. `app_identity()` returns AppUserModelID `DFSorter.Desktop` and `resources/mascot/dfsorter.ico` for frozen builds. Spec: `specs/dfsorter-specs-clean.md` line 44 (distribution) and line 393 (Check for updates).
- **Updater.** `src/dfsorter/release_update.py` `apply_update()` (line 257) replaces only the `MANAGED` names, moves the old ones to `backups/updates/…/application`, and relaunches `DFSorter.exe`. Files it doesn't manage, such as Inno's `unins000.exe`/`unins000.dat`, are left alone, so an installed copy can use it unchanged. Asset lookup matches `ASSET_SUFFIX = "-Windows-x64.zip"` (line 22), so a `-Setup.exe` asset is ignored.
- **Build.** `packaging/build-release.ps1` stages `build/dist/DFSorter` (`$portable`), writes `release.json` via `packaging/write_manifest.py`, and zips to `build/DFSorter-Windows-x64.zip`. `.github/workflows/release-windows.yml` runs only on `v*` tags or `workflow_dispatch` with a required existing `tag`. It renames the ZIP to `DFSorter-$tag-Windows-x64.zip` and runs `gh release create … --draft`.
- **Shortcuts.** `packaging/shortcut.ps1` `Write-DFSorterShortcut` writes a `.lnk` and sets `System.AppUserModel.ID` (PKEY `{9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3},5`) through `IPropertyStore`; it needs PowerShell 7 (`IO.File.Move` overwrite). `packaging/build-live.ps1:196` writes `[Environment]::GetFolderPath('Programs')\DFSuite\DFSorter.lnk` for the owner's live build.
- **COM from Python.** `src/dfsorter/deletion.py` already calls Windows COM through `ctypes` (`_GUID` at line 169). Follow its style; add no new dependency.
- **Settings menu.** `ui.py` `build_settings_menu()` (line 862) builds the cog menu from an `actions` list; "Check for updates…" is the second entry. `Window.confirm()` is at line 1037. zh-CN for "Check for updates…" is 检查更新….
- **Pattern to adapt.** DFDesign `standards/patterns.md` rows "Portable ZIP + Inno Setup installer" and "Start menu shortcut location": dfreel `packaging/DFReel.iss`, `packaging/build-release.ps1` (`-IsccPath`, `/DAppVersion`, `/DPayloadDir`, `/F<base>-Setup`), and `.github/workflows/release-windows.yml` (pinned Inno Setup 6.7.3 installer, sha256 `9c73c3bae7ed48d44112a0f48e66742c00090bdb5bef71d9d3c056c66e97b732`; silent install/uninstall check). Shortcuts go in `{userprograms}\DFSuite\<App>`.
- **Tests.** `tests/test_portable_release.py` holds the portable path, identity and updater tests (`test_update_preserves_state_and_keeps_backup`, line 542).

## Decisions
- Q0 Installer technology: Inno Setup 6.7.3, per-user (`PrivilegesRequired=lowest`), not MSI (owner, 2026-12-18, accepted after the MSI discussion). MSI needs a non-writable install folder plus MSI-owned files, which conflicts with the portable layout and the in-place updater.
- Q1 Default install folder: `{localappdata}\Programs\DFSorter`, changeable on the folder page; `UsePreviousAppDir=yes` (owner: Q1a). Windows per-user standard, same as dfreel.
- Q2 Unwritable folder: on the folder page, Next creates the folder if needed and writes then deletes a probe file. On failure it shows the message below and stays on the page (owner: Q2a). DFSorter stores its library in its own folder.
- Q3 Updates for installed copies: the same in-app ZIP updater. After a successful `apply_update`, if `HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\{2C5D1F79-FFAA-44F3-99DE-69F8405CAC58}_is1` exists and its `InstallLocation` resolves to the updated root, set its `DisplayVersion` to the new version. Registry errors are logged, never fatal (owner: Q3a).
- Q4 Uninstall keeps `data/`, `configs/`, `cache/`, `backups/`: Inno removes only the files it installed. After a non-silent uninstall, if any of those four folders remain, an information message names the folder (owner: Q4a).
- Q5 Installer tasks: one task, `startmenu`, "Create a Start menu shortcut", checked by default; no desktop shortcut. The finish page has a "Launch DFSorter" checkbox (`postinstall skipifsilent nowait`) (owner: Q5a).
- Q6 Settings entry: "Create Start menu shortcut" in the cog menu directly after "Check for updates…", present only when `app_paths.portable_release()` is true (hidden in source runs and live builds). It writes `Programs\DFSuite\DFSorter.lnk`, creating `DFSuite` if needed. Target `sys.executable`, working directory `ROOT`, icon `resources/mascot/dfsorter.ico`, AppUserModelID `DFSorter.Desktop`. On success it shows an information message (owner: Q6a). It is a plain action, not checkable.
- Q7 Existing shortcut pointing elsewhere: if `DFSorter.lnk` exists and its target is not this copy's `DFSorter.exe` (case-insensitive resolved path), ask first and show the other target's path; No leaves it untouched. A shortcut already pointing here is rewritten silently, which repairs its icon and AppID (owner: Q7a).
- Q8 Uninstall removes `{userprograms}\DFSuite\DFSorter.lnk` only if its target is `{app}\DFSorter.exe`, read through `WScript.Shell` `CreateShortcut(...).TargetPath` in `[Code]`. This covers both installer- and Settings-created shortcuts. It removes `DFSuite` only if empty (owner: Q8a).
- Q9 Installer languages: English (`compiler:Default.isl`) and Simplified Chinese (`ChineseSimplified.isl` from jrsoftware/issrc tag `is-6_7_3`, `Files/Languages/Unofficial/ChineseSimplified.isl`, pinned by sha256 in the workflow). `ShowLanguageDialog=auto`, picked from the Windows UI language (owner: Q9a).
- Q10 Pre-release verification: `workflow_dispatch` gains an untagged mode (blank `tag`) that builds the ZIP and Setup.exe from the dispatched ref and uploads them as one Actions artifact, with no release. Every run (tag or not) runs a silent install → check → uninstall → check step before uploading (owner: Q10a).
- Q11 Names and metadata: `AppId={{2C5D1F79-FFAA-44F3-99DE-69F8405CAC58}` (never change), `AppName=DFSorter`, `UninstallDisplayName=DFSorter`, `AppVersion={#AppVersion}`, `AppPublisher=DFSorter`, `AppPublisherURL=https://github.com/DysonFabienSun/dfsorter`, `UninstallDisplayIcon={app}\DFSorter.exe`, `SetupIconFile` = `resources/mascot/dfsorter.ico`, x64 only, `MinVersion=10.0`, `WizardStyle=modern`, `CloseApplications=yes`. Release asset `DFSorter-vX.Y.Z-Windows-x64-Setup.exe` uploaded next to the ZIP; no SHA256SUMS file (GitHub asset digests already cover both). The `[Icons]` entry sets `AppUserModelID: "DFSorter.Desktop"`.
- Q12 Installing over a portable folder is allowed: `[Files]` overwrites application files with `ignoreversion recursesubdirs createallsubdirs`; the four data folders are never in the payload, so they survive.
- Q13 Shortcut writer: a new `src/dfsorter/start_menu.py` writes `.lnk` files from Python using ctypes COM (`IShellLinkW`, `IPersistFile`, `IPropertyStore`) and reads an existing link's target. It saves to a temporary `.lnk` in the same folder, then `os.replace`s it (same publish order as `shortcut.ps1`). No PowerShell is invoked at runtime.
- Q14 Wording (American English, impersonal; zh-CN per the glossary). App strings, context `ui`:
  - Action: "Create Start menu shortcut" → 创建开始菜单快捷方式
  - Success (title = action label): "Start menu shortcut created: DFSuite › DFSorter." → 已创建开始菜单快捷方式：DFSuite › DFSorter。
  - Replace prompt: "The Start menu shortcut DFSuite › DFSorter opens another DFSorter folder:\n{path}\n\nReplace it with a shortcut to this copy?" → 开始菜单快捷方式 DFSuite › DFSorter 当前打开另一个 DFSorter 文件夹：\n{path}\n\n是否替换为指向此副本的快捷方式？
  - Failure (warning): "Could not create the Start menu shortcut.\n\n{error}" → 无法创建开始菜单快捷方式。\n\n{error}
  Installer `[CustomMessages]` (`english.` / `chinesesimplified.`):
  - `StartMenuTask`: "Create a Start menu shortcut" / 创建开始菜单快捷方式
  - `FolderNotWritable`: "DFSorter keeps its library, settings and game definitions in its own folder, so this folder must be writable without administrator rights. Choose another folder, for example one under %LOCALAPPDATA%\Programs." / DFSorter 将片库、设置和游戏定义保存在自身文件夹中，因此该文件夹必须无需管理员权限即可写入。请选择其他文件夹，例如 %LOCALAPPDATA%\Programs 下的文件夹。
  - `DataKept`: "DFSorter was removed. The library, settings, game definitions, caches and update backups were kept in:%n%1%nDelete that folder to remove them." / DFSorter 已卸载。片库、设置、游戏定义、缓存和更新备份仍保留在：%n%1%n如需移除，请删除该文件夹。
  The finish-page launch label uses Inno's built-in `LaunchProgram` message with `DFSorter`.

## Constraints
- The ZIP's contents, name and updater behavior stay byte-for-byte as before apart from what S1–S3 add to the app; `release.json`/`MANAGED` unchanged.
- Never run `packaging/build-release.ps1` locally (AGENTS.md: no local ZIP builds). The installer is built and verified only in CI.
- Don't push, tag or dispatch workflows; the reviewer arranges the CI run with the owner.
- Don't touch `packaging/shortcut.ps1`, `build-live.ps1` or the live-build shortcut flow.
- Offscreen Dark-mode UI tests only; smallest relevant selections.

## Steps
- [x] S1 Add `src/dfsorter/start_menu.py`: `shortcut_path() -> Path` (`Programs` known folder via `SHGetKnownFolderPath(FOLDERID_Programs)` + `DFSuite/DFSorter.lnk`), `read_target(path) -> Path | None` (None if missing or unreadable), `write_shortcut(path, target, working_directory, icon, app_id)`. Add `tests/test_start_menu.py` (Windows-only skip marker): write a link into `tmp_path`, read back target and `System.AppUserModel.ID`, overwrite an existing link, and check no temporary `.lnk` remains after a forced failure. — check: `uv run pytest tests/test_start_menu.py`
- [x] S2 Settings action per Q6/Q7/Q14 in `ui.py` (`create_start_menu_shortcut` method; menu entry built only when `portable_release()`); wrap the strings and add the zh-CN translations to `i18n/dfsorter_zh_CN.ts` exactly as in Q14 (Claude-authored; copy verbatim). Offscreen tests with `start_menu` functions monkeypatched: entry absent when not portable; present after "Check for updates…" when portable; success message; differing target → prompt, No leaves `write_shortcut` uncalled, Yes calls it; `OSError` → warning. — check: `uv run pytest tests/test_start_menu.py -k "menu or action"` (Dark only)
- [x] S3 In `release_update.py`, after the successful replacement and before relaunch, call a new `_refresh_installed_version(root, version)` per Q3 (`winreg`, `KEY_READ | KEY_SET_VALUE`, swallow `OSError` with `logging.warning`). Tests monkeypatch a fake registry accessor: matching `InstallLocation` (with trailing backslash and different case) updates `DisplayVersion`; a different location or missing key leaves it alone; an `OSError` doesn't fail the update. — check: `uv run pytest tests/test_portable_release.py -k "installed_version or update_preserves_state"`
- [x] S4 Add `packaging/DFSorter.iss` per Q1, Q2, Q4, Q5, Q8, Q9, Q11, Q12, Q14 (`[Setup]`, `[Languages]` with `english` and `chinesesimplified` using `{#ChineseIsl}`, `[CustomMessages]`, `[Tasks] startmenu`, `[Files]` from `{#PayloadDir}\*`, `[Icons]` with `Tasks: startmenu`, `[Run]` launch, `[Code]` for `NextButtonClick(wpSelectDir)` probe, `CurUninstallStepChanged` shortcut check (`usUninstall`) and data-kept message (`usPostUninstall`, skipped when `UninstallSilent`)). Extend `packaging/build-release.ps1` with optional `-IsccPath` and `-ChineseIsl`: when given, after the ZIP it runs ISCC with `/DAppVersion=$version /DPayloadDir=$portable /DChineseIsl=<path> /Obuild /FDFSorter-Windows-x64-Setup` and throws if `build/DFSorter-Windows-x64-Setup.exe` is missing. Without them the script behaves as before. — check: `pwsh -NoProfile -Command "[void][System.Management.Automation.Language.Parser]::ParseFile('packaging/build-release.ps1',[ref]$null,[ref]$e); $e"` prints nothing; diff review of the `.iss` against `DFReel.iss`
- [x] S5 Workflow per Q9–Q11: make `tag` optional for `workflow_dispatch`; set `RELEASE_TAG` only for tag pushes or a non-blank input. Skip the tag-restore/version/existing-release/notes steps when it's blank. Install pinned Inno Setup 6.7.3 (dfreel's URL/sha256 and silent `/CURRENTUSER` install). Download `ChineseSimplified.isl` from `https://raw.githubusercontent.com/jrsoftware/issrc/is-6_7_3/Files/Languages/Unofficial/ChineseSimplified.isl` and verify a pinned sha256 (fetch once to record it; CI downloads are the workflow's job, which AGENTS' local-download rule doesn't cover). Pass both to `build-release.ps1`. Add the verification step: silent install with `/TASKS=startmenu /DIR=<temp>`, assert `DFSorter.exe`, `release.json`, the `_is1` key's `DisplayVersion` = version and `DFSuite\DFSorter.lnk` → `<temp>\DFSorter.exe`. Create `<temp>\data\probe.txt`, uninstall silently, then assert the exe, key and shortcut are gone and `data\probe.txt` remains. Upload `build/DFSorter-*.zip` and `-Setup.exe` with `actions/upload-artifact@v4`. For a tag, rename both to `DFSorter-$tag-Windows-x64.zip` / `-Setup.exe` and pass both to `gh release create`. — check: `uv run python -c "import yaml,sys; yaml.safe_load(open('.github/workflows/release-windows.yml'))"` succeeds; diff review
- [x] S6 Docs: README.md and README.zh-CN.md Install sections give the installer as option 1 (Setup.exe, default folder, Start menu checkbox, SmartScreen note) and the ZIP as option 2. Update says installed copies update the same way. The Settings action is mentioned once. Update `docs/distribution.md` (build and publish now produce two assets; untagged inspection run), `packaging/README.md` (`-IsccPath`/`-ChineseIsl`), and spec line 44 (installer as a second distribution of the same layout) and line 393 (the new menu entry). — check: diff review

## Acceptance checks
- [x] `uv run pytest tests/test_start_menu.py` → all pass on Windows (link target and AppID read back; menu/action cases Dark only)
- [x] `uv run pytest tests/test_portable_release.py -k "installed_version or update_preserves_state or failed_replacement"` → all pass
- [x] Offscreen Dark capture (`widget.grab`, never a screen grab) of the cog menu in a monkeypatched portable window, en and zh_CN (register msyh.ttc). "Create Start menu shortcut" / 创建开始菜单快捷方式 sits directly under "Check for updates…" and uses the same menu font as its neighbors; save under `.scratch/2026-12-18-037-installer/`
- [ ] Reviewer with owner: after the owner pushes, `gh workflow run release-windows.yml --ref main` (blank tag) → run succeeds, the install/uninstall verification step passes, and the artifact contains `DFSorter-Windows-x64.zip` and `DFSorter-Windows-x64-Setup.exe`
- [ ] Reviewer manual run of that Setup.exe on this machine (owner present), into a scratch folder on E:, with **"Create a Start menu shortcut" unchecked**, because the owner's live build owns `DFSuite\DFSorter.lnk` and must not be replaced. The wizard appears in English or Chinese to match the Windows language. Choosing `C:\Program Files\DFSorter` is refused with `FolderNotWritable`. Apps & Features shows "DFSorter" with the version. In the installed copy, cog → "Create Start menu shortcut" shows the Q7 prompt naming the live build's folder; **No** leaves the live shortcut's target unchanged (check with `(New-Object -ComObject WScript.Shell).CreateShortcut(<lnk>).TargetPath` before and after). Uninstall leaves the live shortcut in place (target is not `{app}`), keeps `data\` and shows `DataKept`. Shortcut creation itself is covered by the CI verification step and S1 tests.
- [x] `git diff 98e939f --stat -- packaging/shortcut.ps1 packaging/build-live.ps1 src/dfsorter/app_paths.py` → empty

## Out of scope
- Code signing (SmartScreen prompt remains).
- MSI, winget/Scoop manifests, desktop shortcut, file associations.
- Installer-driven updates (Setup.exe self-update) or moving data out of the install folder.
- Changing the live-build shortcut flow.

## Execution notes

Baseline: 908684d, 2026-12-18. `uv run pytest tests/test_portable_release.py -k "update_preserves_state or failed_replacement"` → 2 passed. Continuation at 81649e7, clean working tree. `uv run pytest tests/test_start_menu.py` → 3 Windows tests passed.
- S1: d16ac4b and 67450e5. `uv run pytest tests/test_start_menu.py` → 3 passed, including AppID read-back and temporary-file cleanup after a forced publish failure.
- S2: e7272ca, 81649e7, and 7c01b9d. `uv run pytest tests/test_start_menu.py -k "menu or action"` → 11 passed, including 8 Dark offscreen menu/action cases.
- S3: 0e11c73, `uv run pytest tests/test_portable_release.py -k "installed_version or update_preserves_state"` → 5 passed.
- S4: 7e263c3, PowerShell 7 parsed `packaging/build-release.ps1` with zero errors after initializing the parser error variable. Reviewed `DFSorter.iss` against `DFReel.iss` and Q1–Q14. Compiler and installer checks are pending CI.
- S5: 5635f1a, PyYAML parsed `.github/workflows/release-windows.yml`. Diff reviewed. Parsed all 11 PowerShell blocks with zero errors and verified 4 tag-resolution cases offline. The pinned upstream Chinese language file hashed to `7d544b9bb1d142cfa11f2e5d3cc8abe2e55f8e066c5124e3772675aa236e1278`.
- S6: 036ed53, reviewed the English and Simplified Chinese install and update instructions, the distribution and packaging guides, and the two specification sections against the implementation. `git diff --check` → clean.
Acceptance at 036ed53:
- `uv run pytest tests/test_start_menu.py` → 11 passed on Windows, including 8 Dark offscreen cases.
- `uv run pytest tests/test_portable_release.py -k "installed_version or update_preserves_state or failed_replacement"` → 6 passed, 33 deselected.
- `uv run python .scratch/2026-12-18-037-installer/capture_menu.py en` and the same command with `zh_CN` → 252 × 348 and 229 × 348 px. Registered `msyh.ttc` and verified the action directly follows the update check and matches its neighbors' resolved font and row height. Both captures were visually reviewed.
- `git diff 98e939f --stat -- packaging/shortcut.ps1 packaging/build-live.ps1 src/dfsorter/app_paths.py` → empty.

Evidence: `.scratch/2026-12-18-037-installer/cog-menu-dark-en.png` and `.scratch/2026-12-18-037-installer/cog-menu-dark-zh_CN.png`.

Follow-ups: The reviewer and owner still need the untagged CI run and the manual installer walkthrough.
Blocked: none.

Summary: Added the per-user installer and documented the two Windows distribution options. Both use the same application layout and ZIP updater, which now refreshes Apps & Features registration for the matching installation. The localized cog action confirms before taking over a shortcut that opens another copy. The CI workflow builds both packages and gates artifact upload on silent install and uninstall verification.

### Response to R1 — 2026-12-18

- R1-A [must] fixed in c008d75. The shortcut code treats HRESULTs as signed 32-bit values, raises an OSError for COM failures, and uses the existing apartment when CoInitializeEx returns RPC_E_CHANGED_MODE. Added tests for signed and unsigned error input and for shortcut creation and read-back when the writer runs on an MTA thread.
- Checks: `uv run pytest tests/test_start_menu.py` → 14 passed. The reviewer’s direct `_check(0x80070005)` probe now raises `PermissionError` with WinError -2147024891. `uv run python .scratch/2026-12-18-037-review/assets/mta_probe.py` → write ok, target read back. `uv run ruff check src/dfsorter/start_menu.py tests/test_start_menu.py` → all checks passed.
- R1-B [should] fixed in 7b171b9 at the owner's request. Sorted the UI imports and wrapped the shortcut code and tests at 100 columns. `uv run pytest tests/test_start_menu.py` → 14 passed. `uv run ruff check --select E501,I src/dfsorter/start_menu.py src/dfsorter/ui.py tests/test_start_menu.py` → no findings on changed lines, with 25 pre-existing E501 findings elsewhere in `ui.py`.
- R1-C [note] fixed in b3e3d96 at the owner's request. The installer records the nearest existing ancestor before creating probe directories. After the probe, including partial creation or a failed write, it attempts to remove the empty directories deepest first, stopping before the recorded ancestor. Diff review passed. Installer verification is deferred to the CI build and the owner's walkthrough. The walkthrough should confirm that advancing past the folder page and canceling leaves no newly created folders.
- R1-D remains with the reviewer. The untagged CI run and manual installer walkthrough are still pending.

## Review

### R1 — 2026-12-18
Verdict: fix needed
Reviewed: 98e939f..f557b45
Checks run:
- `git diff 98e939f --stat -- packaging/shortcut.ps1 packaging/build-live.ps1 src/dfsorter/app_paths.py` → empty (run by the reviewer)
- `uv run python -c "from dfsorter import start_menu; start_menu._check(0x80070005)"` → `OverflowError: Python int too large to convert to C long` (run by the reviewer)
- `uv run python .scratch/2026-12-18-037-review/assets/mta_probe.py` (write_shortcut on an MTA thread) → same `OverflowError` raised from `_initialize_com` (run by the reviewer)
- `uv run ruff check` on the changed Python files → 1 error, I001 in `src/dfsorter/ui.py` (run by the reviewer)
- `uv run pytest tests/test_start_menu.py` → 11 passed, accepted from Execution notes at 036ed53 (only plan files changed after)
- `uv run pytest tests/test_portable_release.py -k "installed_version or update_preserves_state or failed_replacement"` → 6 passed, accepted from Execution notes at 036ed53
- Cog menu captures, en and zh_CN Dark → the item sits directly after "Check for updates…" with the same font and row height; reviewed the executor's captures (sheet `.scratch/2026-12-18-037-review/sheet.html`)
- Untagged CI run and manual Setup.exe walkthrough → not run; they need the owner to push and dispatch the workflow
Findings:
- **R1-A** [must] `src/dfsorter/start_menu.py` `_check` / `_initialize_com`. `ctypes.WinError(result & 0xFFFFFFFF)` raises `OverflowError` for every failing HRESULT. That bypasses `except OSError` in `Window.create_start_menu_shortcut`, so a real COM failure (for example access denied on the `.lnk`) becomes an unhandled exception instead of the Q14 warning. `CoInitializeEx` returns a signed int, so `_RPC_E_CHANGED_MODE = 0x80010106` never matches and MTA-thread callers fail. Expected: normalize the HRESULT to signed (`ctypes.c_long(result).value`), compare against signed constants, and raise `OSError` (for example `ctypes.WinError(signed)`). Add tests: `_check(0x80070005)` raises `OSError`, and `write_shortcut` succeeds on a thread already initialized as MTA.
- **R1-B** [should] Style: ruff I001 import order in `src/dfsorter/ui.py` (`from . import app_paths`). `start_menu.py` and `test_start_menu.py` have lines up to ~190 characters against `line-length = 100`; wrap the COM calls (E501 isn't selected, so ruff doesn't flag them).
- **R1-C** [note] `DFSorter.iss` `FolderIsWritable` creates the chosen folder when Next is pressed. Canceling afterwards leaves an empty folder. Acceptable; record only.
- **R1-D** [note] After R1-A, a patterns.md row "Start menu shortcut with AppUserModelID from Python (no PowerShell)": dfsorter `src/dfsorter/start_menu.py`.

### R2 — 2026-12-18
Verdict: pass. Code and local checks are complete; the two owner-led acceptance checks (untagged CI run, manual Setup.exe walkthrough) are still to run before acceptance.
Reviewed: 98e939f..21cf04c
Checks run:
- `uv run python -c "from dfsorter import start_menu; start_menu._check(0x80070005)"` → `PermissionError` (an `OSError`), WinError -2147024891 (run by the reviewer)
- `uv run python .scratch/2026-12-18-037-review/assets/mta_probe.py` → write ok, target read back (run by the reviewer)
- `uv run pytest tests/test_start_menu.py` → 14 passed (run by the reviewer; c008d75 touched tests)
Earlier findings:
- R1-A [must] fixed (c008d75): HRESULTs normalized with `ctypes.c_int32`, signed `RPC_E_CHANGED_MODE`, `OSError` raised; verified by the commands above
- R1-B [should] still open, awaiting the owner's call
- R1-C [note] → F41
- R1-D [note] → F42
Findings: none new.

### R3 — 2026-12-18
Verdict: pass. Owner accepted 2026-12-18 (R1-B to R1-D fixed). Installer runtime behavior is verified by the untagged CI run and the owner's walkthrough that follow.
Reviewed: 98e939f..5276709
Checks run:
- `uv run ruff check src/dfsorter/start_menu.py tests/test_start_menu.py` → all checks passed; `uv run ruff check --select I src/dfsorter/ui.py` → all checks passed (run by the reviewer)
- `awk 'length>100' src/dfsorter/start_menu.py tests/test_start_menu.py | wc -l` → 0 (run by the reviewer)
- `uv run pytest tests/test_start_menu.py` → 14 passed (run by the reviewer; 7b171b9 touched tests)
- `packaging/DFSorter.iss` `FolderIsWritable` diff review → removes only the folders it created, deepest first, stopping at the nearest existing ancestor; `try/finally` also covers the early `Exit` paths
Earlier findings:
- R1-B [should] fixed (7b171b9)
- R1-C [note] fixed (b3e3d96), per owner decision; F41 closed
- R1-D [note] done by the reviewer: DFDesign `standards/patterns.md` row, DFDesign v1.24.4; F42 closed
Findings: none new.
