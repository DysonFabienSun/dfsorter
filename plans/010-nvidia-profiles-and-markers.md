# P10 — Canonical game names from NVIDIA driver profiles, NVIDIA folder marker, consistent learned-game panel
<!-- File plans/010-nvidia-profiles-and-markers.md; ID P10. IDs: DFDesign standards/ids.md. -->

Status: done
Base: b7e4700
Created: 2026-12-11 · Approved: 2026-12-11

> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal
Folders named after games get a game automatically, spelled the way NVIDIA's driver names it, in any capture folder. For example, `NieR Automata` → `NieR:Automata` and `PLAYERUNKNOWNS BATTLEGROUNDS` → `PLAYERUNKNOWN'S BATTLEGROUNDS`. Junk folders like `temp` stay without a game. Learned codes stay short (`AC8`, not `AC8WOT`). On Home, the NVIDIA folder is recognisable at a glance. A learned game opens in the same tab layout as games with fields.

## Context
Verified at Base `b7e4700`.

- **Driver profiles (probe, planner, 2026-12-11).** `.scratch/2026-12-11-owner-check/drs_probe.py` reads NVIDIA DRS profiles read-only through `nvapi64.dll`. It calls `nvapi_QueryInterface` with IDs `Initialize 0x0150E828`, `DRS_CreateSession 0x0694D52E`, `DRS_LoadSettings 0x375DBD6B`, `DRS_GetNumProfiles 0x1DAE4FBC`, `DRS_EnumProfiles 0xBC371EE0`, `DRS_GetProfileInfo 0x61CD6FD6` and `DRS_DestroySession 0xDAD9CFF8`, with the `NVDRS_PROFILE` v1 struct (version, 2048 × UTF-16 name, gpuSupport, isPredefined, numOfApps, numOfSettings). On this PC it returned 8,063 names in about 0.4 s including Python start-up, with output in `drs-profiles.txt`. References: NVIDIA NVAPI SDK (`nvapi.h`, `nvapi_interface.h`) and NVIDIA Profile Inspector, linked in `D:\2. Library\GP\2026-12-11 ShadowPlay Folder Naming\output\research-note.md`.
  - Matches for the owner's Medal folders: `007 First Light`, `Forza Horizon 6`, `NieR:Automata`, `PLAYERUNKNOWN'S BATTLEGROUNDS`, `Palworld`, `Subnautica 2`, `Totally Accurate Battle Simulator`.
  - No profile: `Arknights`, `Phoenix Wright Ace Attorney Trilogy`, `Thank You For Your Application`, `temp`, `Screen Recording`, `Edits`, `Desktop`, `Clips`, `editor`.
  - The list also contains apps (`Google Chrome`, `Discord`, `Adobe Premiere`). `ACE COMBAT 8: WINGS OF THEVE` is the real title, not a truncation.
- **Owner's live catalogue** (copy, read-only, v12):
  - folders `…\Recordings\NVIDIA` (nvidia), `…\VAL` (manual) and `…\MEDAL\Clips` (manual, automatic, no rules); 34 MEDAL clips have no game;
  - learned game `ACE COMBAT 8: WINGS OF THEVE`, code `AC8WOT`, source `nvidia`, cmsId `108721648`.
- **Learning today.**
  - NVIDIA folders: `scanning.ScanCoordinator.game_candidates` (`scanning.py:153`) builds candidates from `nvidia.tracker_index` and `nvidia.display_names`.
  - Manual folders never learn (P7 Q10a). `folder_mapping._decision` / `effective_game` resolve rules, then registry names.
  - `discover_paths` (`media.py:63`) marks NVIDIA unmatched clips with `learned_label`.
  - `Catalogue.learn_game` inserts or matches; `ingest(game_candidates=…)` learns inside the scan transaction.
  - `game_identity.generate_code` (`game_identity.py`) takes one initial per word, keeps all-digit words whole, and truncates to 6.
- **Home list.** `catalogue.folders()` orders by path (`catalogue.py`, `ORDER BY path COLLATE NOCASE`). `folder_controller.py:510` loops over folders and fills `FOLDER_ROLE` data. `widgets.CaptureFolderDelegate` (`widgets.py:1322`) paints the rows. `folder_assignment.assignment_summary` returns `NVIDIA · Automatic`.
- **Panels.** `config_editor.ConfigEditor` (2,118 lines) has tabs `Identity` (`build_identity`, `config_editor.py:927`: Canonical name, Display code, Command example, Game aliases), `Fields` (`:1005`) and `Title && review` (`:1037`). Learned games use `game_identity_pane.GameIdentityPane` (162 lines), a flat form with Merge into… and Add fields….
- **Icons.** Lucide is at `node_modules/lucide-static/icons/`; `radar.svg` and `scan-search.svg` exist there. App icons load on demand through `widgets.icon()`, copied into `resources/icons` (AGENTS.md → Icon Assets).
- **Rubric:** `specs/ui-layout-guide.md`; spec `specs/dfsorter-specs-clean.md` §10, §11.1–§11.2 and §17 (Games page).

## Decisions
- Q1 Home marker layout (owner: Q1b): one list, with `kind='nvidia'` folders sorted first, then the rest by path as now. An NVIDIA row shows a marker immediately after the path, on the title line: icon plus the text "NVIDIA" in the accent role, in the existing summary font size. The summary line drops its `NVIDIA · ` prefix (`assignment_summary` → `Automatic` for NVIDIA folders), so the marker is the single indicator. The unlinked row and manual rows are unchanged.
- Q2 Marker icon (owner: Q2a): a generic icon, not NVIDIA branding. Use Lucide `radar` (copy `radar.svg` into `resources/icons`, keeping the licence), tinted `accent_default`, sized like the delegate's existing inline icons. The text is "NVIDIA". The tooltip on the marker area reads "Found automatically from NVIDIA App settings".
- Q3 Driver-profile names (owner: Q3a):
  - **New module** `src/dfsorter/nvidia_profiles.py` with `profile_names()`. It returns the DRS profile names via the probe's NVAPI sequence and destroys the session in `finally`. It returns an empty list, with one warning log per launch, when not on Windows, when `nvapi64.dll` is missing, or on any NVAPI error.
  - **Cache:** cache the names in memory for the process and on disk at `cache/nvidia-profiles.json` (`{"names": [...], "count": n}`), refreshed when the in-process read succeeds and finds a different count. If the live read fails, use the disk cache.
  - **Index:** key each name by `profile_key(label)` = casefold, delete apostrophes (`'` and `’`), then `slug()`. The first spelling wins on a key collision.
  - **Matching:** during automatic detection, when a folder level has no rule and no registry match, and its name's `profile_key` equals a profile's key, that level decides with a learned game named exactly as the profile, source `nvidia`. This applies at every ancestor level in Q7 order (nearest level wins), for manual folders and for NVIDIA folders. In NVIDIA folders it's used before the folder-label fallback, and `display_names()` still wins over the profile spelling when a tracker `cmsId` joins.
  - **Learning:** it goes through the existing `game_candidates` → `ingest` path, extended to manual folders. The game ID is the slug of the profile name, and the label becomes an alias. Rules (P9) still win over profiles, and existing clip games are never overwritten.
- Q4 Codes (owner: Q4a): `generate_code` stops after the first all-digit word that comes after the first word. `ACE COMBAT 8: WINGS OF THEVE` → `AC8`. `Call of Duty Modern Warfare 4` → `CODMW4`, `Counter-strike 2` → `CS2` and `Cyberpunk 2077` → `C2077` are unchanged. The single-word and collision rules are unchanged. Existing learned games keep their codes. The owner's `AC8WOT` is renamed by the owner on the Games page, or by the executor only if DFSorter is not running and the owner asks.
- Q5 Learned-game panel (owner: Q5a): `GameIdentityPane` adopts the field editor's chrome:
  - the same page heading;
  - a `QTabWidget` with `Identity` and `Fields` tabs.
  - **Identity** uses the same `QFormLayout` row labels and order as `build_identity`: Canonical name, Display code, and Game aliases (read-only list). "Command example" is omitted because it has no meaning without fields. Below the rows sit muted `Source` and `Clips` rows, then **Merge into…**.
  - **Fields** shows a muted line, "Fields add structured metadata such as maps, agents and weapons.", and **Add fields…**.
  - Rename and code editing keep their current validation and save behaviour.
  - Reuse shared helpers. No styles local to the pane. It stays in its own module.
- Q6 Spec (planner): update §10 (Home marker), §11.1 (profile matching for all automatic folders, apostrophe-insensitive keys, rules first, fill-only), and §17 (learned-game tabs). Record that P7 Q10a ("only NVIDIA folders teach games") is superseded for profile-matched names only. Folder labels with no profile still teach games only in NVIDIA folders.

- Q7 Q3 amended after review (owner: fix R1-A, 2026-12-11): driver profiles are tried only at the video's immediate parent folder. When the parent is the capture root, the root counts only where Q3 already allowed it (NVIDIA roots keep registry precedence). Rules and registry names still apply at every ancestor level, nearest first. An unmatched clip deeper in a tree is never claimed by a generic ancestor through a profile match.
- Q8 Apostrophes in codes (owner: fix R1-B): `generate_code` deletes `'` and `’` before splitting words, so `PLAYERUNKNOWN'S BATTLEGROUNDS` → `PB`. Existing codes are unchanged.

## Constraints
- NVAPI is read-only: no `DRS_SaveSettings`, and no setting or profile writes.
- No change on machines without an NVIDIA driver, beyond an empty profile list and one log line.
- No recorder-specific code (Medal stays a generic nested folder).
- Do not touch the owner's live `data/dfsorter.db` while DFSorter is running. Real-data probes use a copy under `.scratch/`.
- Shared theme and widget helpers only. Impersonal UI text.

## Steps
- [x] S1 `game_identity.generate_code` change (Q4) with tests: AC8, CODMW4, CS2, C2077, VAL, collision — check: `uv run pytest -q tests/test_game_identity.py` → all pass.
- [x] S2 `nvidia_profiles.py` (Q3: NVAPI read, cache, `profile_key`) with tests that inject a fake reader. Cover: a missing DLL → `[]` plus the disk cache used; apostrophe keys (`PLAYERUNKNOWNS BATTLEGROUNDS` ↔ `PLAYERUNKNOWN'S BATTLEGROUNDS`, `NieR Automata` ↔ `NieR:Automata`); no match for `temp`. — check: `uv run pytest -q tests/test_nvidia_profiles.py` → all pass, plus a one-off real read recorded in Execution notes (count > 5,000 on this PC).
- [x] S3 Profile matching in detection and learning for manual and NVIDIA folders (Q3), keeping P9 rule precedence and the fill-only ingest. — check: new cases in `tests/test_folder_mapping.py` and `tests/test_scanning.py` (`-k profile`): a Medal-like tree with an injected profile list learns the profile spellings; `temp` stays NULL; a No-game rule beats a profile; an existing clip game is not overwritten; NVIDIA tracker `DisplayName` beats the profile spelling.
- [x] S4 Home marker (Q1, Q2): NVIDIA folders sorted first, the radar icon plus "NVIDIA" after the path, the summary prefix removed, the tooltip — check: Dark UI test (`-k "nvidia_marker and dark"`): order, marker present only on NVIDIA rows, summary text, tooltip.
- [x] S5 Learned-game panel tabs (Q5) — check: Dark UI tests (`-k "games_page and dark"`): Identity/Fields tabs, row labels matching `build_identity` in order (minus Command example), Add fields… on the Fields tab, rename, code validation and merge still working.
- [x] S6 Spec updates (Q6) — check: diff review.
- [x] S7 Real-data probe on a copy of `data/dfsorter.db`: rescan `E:\2. Library\Recordings\MEDAL\Clips` with live driver profiles, and record which of the 34 no-game clips gain games and with which spellings. Expected: the seven profile-matched folders gain games, and `Arknights`, `Phoenix Wright…`, `Thank You For Your Application`, `temp`, `Screen Recording` and `Edits` stay NULL. Confirm the NVIDIA folder's learned games are unchanged. Capture Home (Dark) with the NVIDIA marker, and the ACE COMBAT 8 panel (Dark) in the new tab layout — check: recorded in Execution notes, with captures under `.scratch/2026-12-11-010/`.

## Acceptance checks
- [x] `uv run pytest -q tests/test_game_identity.py tests/test_nvidia_profiles.py tests/test_folder_mapping.py tests/test_scanning.py` → all pass.
- [x] `uv run pytest -q tests/test_ui.py -k "(nvidia or games_page or folder_mapping) and dark"` → all pass.
- [x] The S7 probe output is in Execution notes, with the per-folder outcome for the 34 clips and the live DB hash unchanged.
- [x] `.scratch/2026-12-11-010/home-nvidia-marker-dark.png`: the NVIDIA row is first, with the icon and "NVIDIA" marker after the path, aligned to the title line, using shared roles per `specs/ui-layout-guide.md`.
- [x] `.scratch/2026-12-11-010/learned-panel-dark.png`: the learned game shows Identity/Fields tabs whose rows match a fields game's Identity tab (compare with `.scratch/2026-12-11-010/fields-panel-dark.png`).

## Out of scope
- Writing NVIDIA driver profiles, and NVAPI on non-Windows systems.
- Recorder-specific detection (F14).
- Renaming existing learned codes automatically.
- Merging config editor and identity pane code (F6).

## Execution notes

Baseline: `efca1dc`, 2026-12-11. Only the plan and index differ from `b7e4700`. Clean worktree. `uv run pytest -q tests/test_game_identity.py tests/test_folder_mapping.py tests/test_scanning.py` → 39 passed in 1.14 s. `tests/test_nvidia_profiles.py` did not exist at baseline.
Baseline Dark UI: `uv run pytest -q tests/test_ui.py -k "(nvidia or games_page or folder_mapping) and dark"` → 13 passed, 378 deselected in 55.54 s.

- S1: `135f237`. `uv run pytest -q tests/test_game_identity.py` → 16 passed in 0.35 s.
- S2: `4e62cdd`. `uv run pytest -q tests/test_nvidia_profiles.py` → 3 passed in 0.25 s. A fresh `profile_names()` read returned 8,063 names and wrote the probe cache inside `.scratch/2026-12-11-010/`.
- S3: `eedcd2a`, `36a278b`, `bdd4981`. The profile cases cover ancestor and root precedence, fill-only ingest, CMS display names and aliases for configured games. `uv run pytest -q tests/test_ui.py -k folder_mapping_add_learns_detected_profiles_dark` → 1 passed, 391 deselected in 3.16 s. Add uses the same candidate and ingest path as Rescan and honors rules changed in the preview. Edit continues to operate on saved catalogue data. The next scan handles automatic learning.
- S4: `50df700`. `uv run pytest -q tests/test_ui.py -k "nvidia_marker and dark"` → 1 passed, 392 deselected in 2.37 s.
- S5: `78f4c2b`, `6a47c91`, `81fe80d`. `uv run pytest -q tests/test_ui.py -k "games_page and dark"` → 5 passed, 388 deselected in 21.66 s after the initial tab change. The first capture showed the form rows spreading vertically. The final capture and row-spacing assertion confirm the form stays compact.
- S6: `1768e4c`. Reviewed the specification diff and ran `git diff --check`. Updated §2 alongside §10, §11.1–§11.2 and §17 to keep the definitions of registry IDs and codes consistent.
- S7: `81fe80d`. `uv run python -u .scratch/2026-12-11-010/probe.py` → 8,063 live profiles, 87 MEDAL Clips entries scanned, 87 media cache hits, zero warnings, scan errors or deletions. All 191 clip assignments in the NVIDIA folder and its existing learned game record were preserved. ACE COMBAT 8 retained code `AC8WOT` and CMS ID `108721648`. Live database SHA-256 before and after was `02dcefdee5f173bb98f0fc05223834e5e552ed1722ec951ff0f5b1c8546e7177`.

### Previously unclassified clips in MEDAL/Clips

| Folder | Clips | Game after scan |
| --- | ---: | --- |
| 007 First Light | 1 | 007 First Light |
| Arknights | 1 | `NULL` |
| Forza Horizon 6 | 2 | Forza Horizon 6 |
| NieR Automata | 5 | NieR:Automata |
| PLAYERUNKNOWNS BATTLEGROUNDS | 3 | PLAYERUNKNOWN'S BATTLEGROUNDS |
| Palworld | 1 | Palworld |
| Phoenix Wright Ace Attorney Trilogy | 2 | `NULL` |
| Screen Recording | 14 | `NULL` |
| Subnautica 2 | 1 | Subnautica 2 |
| Thank You For Your Application | 1 | `NULL` |
| Totally Accurate Battle Simulator | 3 | Totally Accurate Battle Simulator |
| **Total** | **34** | **16 assigned, 18 `NULL`** |

`Edits` and `Temp` are siblings of the registered `Clips` folder on this machine. Separate read-only discovery found one unclassified MP4 in `Edits` and zero MP4s in `Temp`.

### Evidence

- `.scratch/2026-12-11-010/probe.txt`
- `.scratch/2026-12-11-010/home-nvidia-marker-dark.png`
- `.scratch/2026-12-11-010/learned-panel-dark.png`
- `.scratch/2026-12-11-010/learned-fields-tab-dark.png`
- `.scratch/2026-12-11-010/fields-panel-dark.png`

### Acceptance at `81fe80d`

- `uv run pytest -q tests/test_game_identity.py tests/test_nvidia_profiles.py tests/test_folder_mapping.py tests/test_scanning.py` → 48 passed in 1.36 s.
- `uv run pytest -q tests/test_ui.py -k "(nvidia or games_page or folder_mapping) and dark"` → 15 passed, 378 deselected in 38.42 s.
- `uv run pytest -q tests/test_core.py::test_merge_game_keeps_names_and_metadata_through_config_fold` → 1 passed in 0.23 s.
- `git diff --check b7e4700 HEAD` → clean.

### Summary

Automatic scans and manual folder imports can fill missing games using NVIDIA profile names. Home displays the NVIDIA radar marker, and learned games open in Identity and Fields tabs. The copied-catalogue scan learned names from all seven expected profile matches. The sibling locations of `Edits` and `Temp` account for their absence from the 34-clip tally.

### Follow-ups

The owner can rename `AC8WOT` to `AC8` on Games if desired.

### Blocked

None.

### Response to R1 — 2026-12-11

- R1-A [should] fixed in `ce6bbee` under Q7. Only the video's immediate parent can match a driver profile. Manual rules and registered names still apply nearest first. A registry match wins at the same level, and an immediate-parent profile wins over a registered ancestor. Tests cover `Overwolf`, `NieR:Automata`, and the NVIDIA root.
- R1-B [should] fixed in `1c6c1ad` under Q8. Both apostrophe forms produce `PB` for `PLAYERUNKNOWN'S BATTLEGROUNDS`. Existing codes stay as saved.
- `uv run pytest -q tests/test_game_identity.py tests/test_nvidia_profiles.py tests/test_folder_mapping.py tests/test_scanning.py` → 51 passed in 1.35 s at `1c6c1ad`.
- `uv run pytest -q tests/test_ui.py::test_folder_mapping_add_learns_detected_profiles_dark` → 1 passed in 3.15 s at `1c6c1ad`.
- `uv run python -u .scratch/2026-12-11-010-r1/probe.py` → 16 of 34 MEDAL clips filled across the same seven folders, with the live database hash unchanged. The refreshed Dark capture shows `PB` in `.scratch/2026-12-11-010-r1/pubg-code-dark.png`. The probe log and other refreshed captures are in the same directory.

## Review

### R1 — 2026-12-11
Verdict: pass
Reviewed: efca1dc..f80ccd9
Checks run:
- `uv run pytest -q tests/test_game_identity.py tests/test_nvidia_profiles.py tests/test_folder_mapping.py tests/test_scanning.py` → 48 passed (reviewer, f80ccd9; a sanity re-run, since f80ccd9 only touches plan files).
- Dark UI selection (15 passed), the merge regression and the copied-catalogue probe (16 of 34 MEDAL clips filled across the 7 expected folders; the 18 left are Arknights, Phoenix Wright, Thank You…, and Screen Recording; live hash unchanged): accepted from Execution notes at 81fe80d.
- Diff review:
  - `nvidia_profiles` is read-only NVAPI with `DestroySession` in `finally`, an in-process cache, and a disk cache under `cache/`.
  - `folder_mapping.folder_decision` checks rule, then registry, then profile at each level, nearest level first.
  - Ingest stays fill-only, and the NVIDIA root keeps registry precedence.
  - `generate_code` stops after the first sequel number.
- Reviewer probe: profile keys for common folder names, matched against the 8,063 live profiles (`.scratch/2026-12-11-owner-check/drs-profiles.txt`). `Overwolf`, `Photos`, `Test`, `Control`, `Inside`, `Portal`, `Limbo` and `Rust` all match profiles.
- UI: `home-nvidia-marker-dark.png`, `learned-panel-dark.png` and `fields-panel-dark.png` inspected.
Findings:
- **R1-A** [should] `folder_mapping.folder_decision`: profiles are tried at every ancestor level, as P10-Q3 specified (a planner error). Because the profile list includes apps and generic words, an unmatched clip deeper in a tree can be claimed by a generic ancestor. Example: `Videos\Overwolf\Outplayed\<unknown game>\x.mp4` learns the game `Overwolf`, and a folder named `Photos` or `test` does the same. The result is persistent, because ingest only fills empty games. Recommendation: try profiles only at the video's immediate parent folder, keeping rules and registry names at every level. This is the owner's call, since it changes Q3.
- **R1-B** [should] `game_identity.generate_code` splits on apostrophes: `PLAYERUNKNOWN'S BATTLEGROUNDS` → `PSB` (visible in `learned-panel-dark.png`'s list). Expected: strip `'`/`’` before splitting into words, the same as `profile_key`, giving `PB`.
- **R1-C** [note] Home's per-folder game counts label clips without a game "Unknown: 18" while the summary says "18 without a game" and the dialog says "No game" (F20). Extend F20 to the Home counts.
- **R1-D** [note] The learned panel omits "Command example", so its input column starts at x≈571 instead of the fields panel's x≈592, and it lacks the "Edit game fields stored in configs/games." description line. Switching between the two panels shifts the inputs slightly. Consider keeping the label column width shared.

### R2 — 2026-12-11
Verdict: pass
Reviewed: 1aa1b07..3d70e3e
Checks run:
- `uv run pytest -q tests/test_game_identity.py tests/test_nvidia_profiles.py tests/test_folder_mapping.py tests/test_scanning.py` → 51 passed (reviewer, 3d70e3e).
- Diff review:
  - ce6bbee limits the profile lookup to `parent == immediate_parent`, while rules and registry names keep applying at every level, per Q7.
  - 1c6c1ad deletes `'` and `’` before splitting words in `generate_code`, per Q8.
- Copied-catalogue probe (16 of 34 MEDAL clips filled; `PB` on the Games page; live hash unchanged): accepted from the Response to R1.
Earlier findings:
- R1-A [should] fixed (ce6bbee), verified by the diff and the new Overwolf and NieR tests.
- R1-B [should] fixed (1c6c1ad), verified by the `PB` test.
- R1-C [note] → F20 (Home "Unknown" counts). R1-D [note] → F21.
Findings: none.
Owner accepted on 2026-12-11 ("accept, fix R1-A R1-B first").