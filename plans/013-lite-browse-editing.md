# P13 — Lite: titles, Keep and Delete later in Browse

Status: review
Base: c7237af
Created: 2026-12-12 · Approved: 2026-12-12

> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal
In Lite mode (P12), clips are named, sorted and cleaned up without leaving Browse:
- give a clip a plain title;
- mark it **★ Keep** or **Delete later**;
- move unwanted recordings to the Windows Recycle Bin, one at a time or all marked clips at once.

New games added in Lite take canonical NVIDIA driver-profile names. Full mode is unchanged.

## Context
Verified at c7237af.

### Lite mode (P12)
- `Window.lite` and `Window.interface_pages` (`src/dfsorter/ui.py`), `interface_mode.py`.
- Browse's Edit clip… is hidden in Lite (`browse.py:91`).
- Full's Browse is read-only by spec §10.1 (`specs/dfsorter-specs-clean.md:486`). The new Lite spec section is §9.6, added by P12-S5.

### Clip data
- `clips.mainline` is free text. `clips.triage` is NULL/`keep`/`discard`, checked in `catalogue.py:52`.
- For games without fields the working title is `<CODE> <mainline>`, with a filename fallback (`config.title`/`source_fallback`, `config.py:269-300`).
- Edits go through `Catalogue.draft_snapshot(snapshot, patch, …)` (`catalogue.py:1005`) and are restored by `_restore`.

### Undo
- Per-clip history: `EditHistory` (`history.py`), `window.editing_histories[clip_id]` and `editing_page.editing_state` (`editing.py:97-110`).
- `editing_action` (`editing.py:39-66`) records one user action and is gated on `current_panel == "Editing"`.
- `ClipActions.undo` (`clip_actions.py`) and `Window.update_history_controls` manage the Undo/Redo buttons, which are disabled in Browse today.

### Browse (`src/dfsorter/browse.py`)
- `load(clip)` (`:251`), `render_title` (`:276`), `handle_key(event, focus)` (`:290`).
- Delete source… is `delete_source` (`:442`): permanent, using `deletion.delete_original`.
- Inline Share uses `self.custom_title` (`:100`).

### Library (`src/dfsorter/clip_library.py`)
- The Clips filter options are `[("Pending", None), ("Keep", "keep"), ("Discard", "discard")]` (`:44`), filtered at `:345`.
- The card's verdict dot is painted by the shared clip-card painter, `theme.py`/`widgets.py` (search `triage`/`verdict`).
- The Home search placeholder "Search or game:VAL agent:Jett kill:>=4" is at `:695` (P12 R1-A).
- Opening a Home clip in Browse picks another clip when Browse's filters exclude it (P12 R1-D).

### Bulk deletion
- `ClipActions.delete_rejected` and `review_deletion` (`clip_actions.py:22-70`) are blocked while Browse is current.
- `deletion.preview`, `delete_original` and `delete_reviewed` (`deletion.py:62-200`) delete permanently through a verified handle (spec §19.1, `:1252`).
- `DeletionDialog` shows the grouped preview.

### New game in capture-folder mapping
- `folder_mapping_table.NewFolderGameDialog` (`folder_mapping_table.py:25`) takes a free-text name and a generated code.
- Driver profile names come from `nvidia_profiles.driver_profile_index()`, a key → name dict that is empty without an NVIDIA driver. Tests stub it to `{}` in `tests/conftest.py`.

### Mockup and verdict styles
- The approved mockup is `.scratch/2026-12-12-013-browse-editor/index.html`, variant **V1**.
- Theme roles `keep`/`discard` for checked buttons exist (`theme.py:366-367`), along with tokens `status.success`/`successSoft` and `status.danger`/`dangerSoft` (`specs/ui-layout-guide.md`, dark palette).

## Decisions
Owner, 2026-12-12; `ok` means the recommended options:
- Q17 Verdicts in Lite: **★ Keep** and **Delete later** toggles. Neither set means unsorted. They map to `keep`/`discard` and are mutually exclusive, so turning one on turns the other off. The immediate Delete stays as well (owner: Q17a).
- Q18 Lite deletion goes to the Windows Recycle Bin, for the immediate Delete and for Delete marked… alike. Full keeps permanent deletion (owner: Q18a).
- Q19 Full mode is unchanged. Splitting "not for export" from "delete later" in Full is recorded as a new idea (owner: Q19a).
- Q20 No per-clip game selector in Lite. Games come from detection, folder mappings and Merge (owner: Q20a).
- Q21 New game in Lite's capture-folder mapping table picks from a searchable list of driver-profile names. The name can't be typed, and the code is generated and editable. With no NVIDIA driver (empty index), the existing free-text field is used. The Games page "+" stays hidden in Lite, per P12-Q14 (owner: Q21a).
- Q22 Names are fixed in Lite; codes stay editable (owner: Q22a). P12 already implements this.
- Q23 Layout V1, inline (owner: Q23a), below the player:
  - **Title line:** a muted game-code label, then a title `QLineEdit` with the Editing working-title typography (14 px semibold, primary), then the existing red trash button on the right.
  - The filename line below, unchanged.
  - **Toggles row:** `★ Keep` and `Delete later`, checkable buttons using the existing `keep`/`discard` roles, each with a muted key hint (`K`, `D`), followed by a muted note "Unsorted when neither is on".
  - Then the existing divider and Share.

  The placeholder for an empty title is "Add a title".
- Q28 Keys in Lite Browse:
  - **K** toggles Keep and **D** toggles Delete later. Both ignore auto-repeat.
  - **F2** or **Enter** focuses the title field when no text field has focus.
  - In the title field, **Enter** saves and returns focus to the player, **Esc** reverts the field to the saved value and returns focus, and losing focus saves.
  - K and D type normally while any text field has focus.

  (owner: Q28a)
- Q29 After K or D, stay on the current clip (owner: Q29a).
- Q30 Share's custom title prefill: when a clip loads, or its title is saved, and the Share custom title is empty or still equals the previous auto-prefill, set it to the clip's title. Never overwrite text typed there by hand (owner: Q30a).
- Q31 Lite filter labels: the Clips menu shows **Unsorted / Keep / Delete later**, with the same values None/keep/discard. The default stays Unsorted + Keep, so clips marked for deletion are hidden until selected (owner: Q31a). The Clips button text uses the same labels. Full keeps Pending/Keep/Discard.
- Q32 Bulk deletion in Lite: a footer under Browse's library appears only when at least one clip is marked, reading "N marked for deletion" with a danger-styled **Delete marked…** button.
  - Clicking it runs the existing preview flow, now allowed while Browse is current in Lite.
  - The preview's confirm button reads "Move N files to Recycle Bin", plus the muted note "Space is freed when the Recycle Bin is emptied."
  - The settings-menu item is renamed **Delete marked clips…** in Lite and runs the same flow.

  (owner: Q32a)
- Q33 Home → Browse: when Browse's filters would exclude the opened clip, widen Browse's Clips/Games/Projects selections just enough to include it and show a status-bar message, "Filters widened to show this clip". This applies in both modes, because it fixes P12 R1-D (owner: Q33a).
- Q34 Recycle Bin mechanics, revised with coordinator approval within Q18:
  - New `deletion.recycle_original(path, expected)` re-checks `signature(source_stat(path)) == expected`, then binds the Windows Shell's `ITransferSource::RecycleItem` through a `ctypes` COM vtable and targets the Recycle Bin known folder. No new dependency is required.
  - A Shell failure or a result without a recycled item is reported as skipped. When the Shell reports an absent or disabled Recycle Bin, the reason is `No Recycle Bin on this drive`. Lite never falls back to permanent deletion.
  - After a successful move, the existing explicit-deletion marker and the unavailable-media behaviour apply exactly as for permanent deletion.
  - `delete_reviewed` takes a `remove=` callable, defaulting to `delete_original`, so Lite passes `recycle_original`.
- Q35 Undo in Lite Browse: title and verdict changes are recorded in the clip's `editing_histories` entry, one undo step per saved title, per K/D press and per toggle click, so Ctrl+Z and the nav Undo/Redo work in Lite's Browse. Generalise `editing_action`'s gate to "Editing, or Browse in Lite"; don't duplicate it. Full's Browse keeps undo disabled. Deletions are not undoable, as today.
- Q36 Card states in Lite: Keep shows a `status.success` ★ glyph in place of the verdict dot; Delete later shows a `status.danger` trash glyph and a muted title; unsorted keeps the grey dot. Full cards are unchanged.

## Constraints
- **Full mode** is pixel- and behaviour-identical to Base. The existing test selections named in the Acceptance checks pass unchanged.
- **Storage:** no catalogue or settings schema change. Lite writes only `mainline` and `triage`.
- **Dependencies:** none new. The Recycle Bin goes through `ctypes`.
- **Tests never move real files to the Recycle Bin.** Mock the recycle call at the `deletion` module boundary.
- **Style:** theme tokens and shared widgets only; Dark-only UI tests; impersonal text.
- **Live data:** never touch the owner's live `data/`.

## Steps
- [x] S1 Lite clip edits and undo (Q17, Q35): a small Browse-side API, for example `ClipActions.set_lite_fields(clip_id, **patch)` with `mainline` and/or `triage`, built on `draft_snapshot` and recorded through the generalised `editing_action` gate. The Undo/Redo controls are enabled in Lite's Browse. — check: new `tests/test_lite_browse.py` covering:
  - a title save then Ctrl+Z restores the old title;
  - Keep then Delete later leaves triage `discard`, and undoing twice returns to NULL;
  - Full's Browse undo stays disabled.
- [x] S2 V1 editor in Lite Browse (Q23, Q28–Q30): the title line, toggles row, key hints, keys, focus behaviour and Share prefill. Hidden in Full. — check, Dark tests:
  - typing a title then pressing Enter saves `mainline` and the card shows `VAL <title>`;
  - Esc reverts;
  - K/D toggle and are ignored while the title field has focus;
  - the clip doesn't change after K/D;
  - the Share prefill follows the rules and never overwrites typed text.

  Capture `.scratch/2026-12-12-013-lite-browse/browse-editor-lite-dark.png` and compare it with mockup V1.
- [x] S3 Library (Q31, Q33, Q36, P12 R1-A): the Lite Clips labels and button text; the Lite card glyphs; the Home search placeholder in Lite becomes "Search clips"; Home → Browse filter widening in both modes, with the status message. — check: tests for the Lite filter labels and default, a card glyph state per verdict (painter data or an accessible description), the widened filters selecting the opened clip, and the Full labels unchanged.
- [x] S4 Recycle Bin and bulk deletion (Q18, Q32, Q34): `recycle_original`, the `delete_reviewed(remove=…)` parameter, the immediate Delete in Lite using Recycle Bin wording ("Move to Recycle Bin…" confirmation), the footer, the renamed menu item, and the preview button text and note in Lite. Allow the flow while Browse is current in Lite only. — check, with mocked shell calls:
  - a successful recycle marks the clip deleted and unavailable;
  - a missing Recycle Bin is reported as skipped and the file is untouched;
  - a changed signature is skipped;
  - the footer appears only when N > 0, and its count follows K/D;
  - Full still uses `delete_original`, and "Delete rejected originals…" is unchanged.
- [x] S5 Driver-profile New game in Lite (Q21): `NewFolderGameDialog` in Lite shows a search field plus a list filtered from `driver_profile_index()` values, sorted case-insensitively and capped at about 200 visible results. Selecting an entry sets the name, and the code is generated as today. With an empty index it keeps the free-text field. Full is unchanged. — check: tests with a stubbed index of three names (search filters, a selection fills the name, Create stays disabled until a selection is made), with an empty index (free text), and Full unchanged.
- [x] S6 Spec and guide: extend §9.6 (Lite) with Q17–Q36, add the Recycle Bin exception to §19.1, and add layout-guide entries for the Lite Browse editor, the card glyphs and the footer. Add the index idea "Split Full's Discard into not-for-export and delete-later (P13 Q19)". — check: diff review, then `uv run pytest -q tests/test_lite_browse.py tests/test_interface_mode.py` → pass.

## Acceptance checks
- [x] `uv run pytest -q tests/test_lite_browse.py tests/test_interface_mode.py` → pass.
- [x] Full is unchanged: `uv run pytest -q tests/test_ui.py -k "browse_delete_confirmation or home_folder_hierarchy_and_summary or history_controls_availability or library_filter_menus"` → pass (Dark cases where parametrized).
- [x] `uv run pytest -q tests/test_core.py -k "delet"` → pass.
- [x] Lite Browse, Dark, with a titled Keep clip selected and two clips marked: `.scratch/2026-12-12-013-lite-browse/browse-editor-lite-dark.png` matches mockup V1 (title field typography = Editing working title, toggles in `keep`/`discard` roles, footer visible) per `specs/ui-layout-guide.md`.
- [x] `git grep -n "ITransferSource::RecycleItem" -- src` → only in `deletion.py`; `git grep -n "send2trash" -- src packaging pyproject.toml uv.lock` → no matches.

## Out of scope
- Localization (P14).
- Full's Discard semantics (new idea under Q19), rating, tag, description and the command bar in Lite.
- The Games page "+" in Lite.

## Execution notes
Baseline: `8b6ff43`, 2026-12-12. The working tree was clean. Compared with Base `c7237af`, only P13 and the plans index changed. `uv run pytest -q tests/test_interface_mode.py` → 10 passed. The specified `tests/test_ui.py` selection → 5 passed, 388 deselected. `uv run pytest -q tests/test_core.py -k delet` → 1 passed, 137 deselected. `tests/test_lite_browse.py` does not yet exist. `git grep -n SHFileOperationW src` found no matches. `git grep -n send2trash -- .` matched only the acceptance check in this plan.

- S1 (`13d6cec`): `uv run pytest -q tests/test_lite_browse.py` → 3 passed.
- S2 (`8b5f8a4`): `uv run pytest -q tests/test_lite_browse.py` → 6 passed. Compared the Dark editor with V1: title and game code share a row with the trash action, filename and verdict controls precede the divider, and Share follows it. Re-capture after the S4 footer lands.
- S3 (`93db66d`): `uv run pytest -q tests/test_lite_browse.py -k 'filter or glyph'` → 7 passed, 6 deselected.
- S4 (`5dffec0`): `uv run pytest -q tests/test_lite_browse.py -k 'recycl or footer or permanent'` → 5 passed, 13 deselected. `uv run pytest -q tests/test_deletion.py` → 14 passed. The Windows probe resolved the real source item, parent, Recycle Bin and transfer interface, then mocked the recycle vtable method, supplied a no-bin result and verified the source bytes were intact.
- S5 (`410b14f`): `uv run pytest -q tests/test_lite_browse.py -k 'profiles or folder_game'` → 3 passed, 18 deselected. Existing Full Dark mapping checks `test_folder_mapping_choices_and_new_game_validation_dark` and `test_folder_mapping_save_add_dark[success]` → 2 passed.
- S1 follow-through (`04a0aa3`): stopped retaining cards that match normally again and preserved Full's pending-range snapshot condition. `uv run pytest -q tests/test_lite_browse.py -k 'history or verdict_keys or title_undo or share_title'` → 4 passed, 17 deselected.
- S6 (`6f58a1a`): reviewed the spec, layout guide and idea-index diff. Lite and mode regression checks passed on this commit.

Approved deviation: S4 uses the recycle-only `ITransferSource::RecycleItem` API. A successful volume query only reports Recycle Bin contents, and the former `FOF_ALLOWUNDO` flags requested recycling where possible. The coordinator also approved updating the Shell API grep and limiting the dependency grep to source, packaging and dependency manifests. No live recycle operation was performed. [SHQueryRecycleBinW](https://learn.microsoft.com/en-us/windows/win32/api/shellapi/nf-shellapi-shqueryrecyclebinw), [SHFILEOPSTRUCTW flags](https://learn.microsoft.com/en-us/windows/win32/api/shellapi/ns-shellapi-shfileopstructw), [ITransferSource::RecycleItem](https://learn.microsoft.com/en-us/windows/win32/api/shobjidl_core/nf-shobjidl_core-itransfersource-recycleitem)

Acceptance at `6f58a1a`:
- `uv run pytest -q tests/test_lite_browse.py tests/test_interface_mode.py` → 31 passed.
- With `PYTHONPATH` pointing at the evidence folder, `uv run pytest -q -p force_dark tests/test_ui.py -k 'browse_delete_confirmation or home_folder_hierarchy_and_summary or history_controls_availability or library_filter_menus'` → 5 passed, 388 deselected. The scratch fixture keeps the existing tests unmodified and starts their temporary applications in Full Dark.
- `uv run pytest -q tests/test_core.py -k delet` → 1 passed, 137 deselected.
- Inspected the native Windows Dark capture against V1. Verified the focused 14 px semibold title field and muted code, the red trash action, filename, checked Keep role and unchecked Delete later role, key hints, divider and Share prefill, plus the visible footer for two marked clips.
- `git grep -n 'ITransferSource::RecycleItem' -- src` → one match in `src/dfsorter/deletion.py:239`. `git grep -n 'send2trash' -- src packaging pyproject.toml uv.lock` → no matches.
- `git diff --check c7237af HEAD` → clean. Ruff on changed source and test files reported only the pre-existing `config.py:8` F401 for `GAME_CODE_MAX_LENGTH`, which `config_editor.py` imports as a re-export.

Evidence: `.scratch/2026-12-12-013-lite-browse/browse-editor-lite-dark.png` and the non-destructive Shell binding probe `probe_recycle.py` in the same folder.

Follow-ups: F23 tracks the separate Full Discard semantics idea. Browse's independent availability setting still applies to unavailable Home clips.

Blocked: None.

Summary: Lite Browse supports inline titles, exclusive verdicts and per-clip undo, plus immediate and bulk recycling. Home opens available clips across mismatched Clips, Games and Projects selections in both modes. Lite manual folder mappings offer canonical driver profiles when available. Evidence used a scratch catalogue and synthetic recordings. No live data was accessed.

### Response to R1 — 2026-12-12

- R1-A [must] fixed in `a743a93`. All Shell checks accept nonnegative signed 32-bit HRESULTs. The recycle operation still requires a returned item and reports missing or disabled bins as skips. `uv run pytest -q tests/test_deletion.py -k recycle_item_hresult` → 2 passed, 14 deselected. `uv run pytest -q tests/test_lite_browse.py -k 'recycl or changed_signature'` → 3 passed, 18 deselected.
- R1-A live probe: the approved `probe.py` run used the application's `Worker` and recycled one fresh scratch file. The worker reported success, the source left its folder, and `Shell.Application` found exactly one matching filename and original folder in the Recycle Bin. Evidence: `.scratch/2026-12-12-013-recycle-probe/r1a-live-result.txt`. The probe left the dummy item in the bin.
- R1-B [must] fixed in `303b0af`. The shared button paints K and D as muted trailing hints inside their respective toggles, preserving the checked roles and keyboard behavior. `uv run pytest -q tests/test_lite_browse.py -k 'verdict or footer'` → 4 passed, 17 deselected. Re-captured and inspected `.scratch/2026-12-12-013-lite-browse/browse-editor-lite-dark.png` on native Windows in Dark mode.
- Ruff passed for the changed source and test files. No blockers.

## Review

### R1 — 2026-12-12
Verdict: fix needed (revised after the owner-approved live probe; see the addendum)
Reviewed: c7237af..92a0087
Checks run:
- `uv run pytest -q tests/test_lite_browse.py` → 21 passed (reviewer, at 92a0087; new tests).
- Diff reviewed against Q17–Q36 (reviewer):
  - **Editing gate:** `editing_action` is generalised through `editable_clip_id`, so Browse in Lite records per-clip history and Full's Browse stays disabled.
  - **Browse editor:** the V1 title line, the exclusive toggles in the `keep`/`discard` roles, and K/D/F2/Enter/Esc with auto-repeat ignored and text fields respected.
  - **Share prefill:** never overwrites typed text.
  - **Card glyphs:** Lite only (`verdict_glyph`); Full keeps the dot.
  - **Deletion:** `delete_reviewed(remove=…)` with `recycle_original` in Lite.
  - **Recycle Bin:** `ITransferSource::RecycleItem` through ctypes COM. The vtable slots check out: IShellItem::BindToHandler 3 and GetParent 4; ITransferSource::RecycleItem 8. "No Recycle Bin" results (COPYENGINE_E_RECYCLE_FORCE_NUKE / BIN_NOT_FOUND) raise `OSError`, so the file is skipped. There is no permanent fallback, and the signature is re-checked before the call.
  - **Full:** keeps `delete_original`.
- `.scratch/2026-12-12-013-lite-browse/browse-editor-lite-dark.png`, inspected (reviewer): it matches mockup V1, with the muted VAL code, the focused title field, the red trash button, checked ★ Keep, "Delete later", the hints, the Share custom title prefilled, and the "2 marked for deletion · Delete marked…" footer.
- Lite and mode 31 passed, the Full Dark selection 5 passed, core `delet` 1 passed, `test_deletion.py` 14 passed, both greps and the Shell binding probe (recycle call mocked): accepted from Execution notes at 6f58a1a. Only plan-file commits follow.
Findings:
- **R1-A** [should] `ITransferSource::RecycleItem` has only been exercised with its call mocked. No real file has ever been moved to the Recycle Bin, so the live COM call is unverified: apartment state on the worker thread, success HRESULT handling, and the returned item. Before Lite ships, run one live probe: create a dummy file under `.scratch/`, call `recycle_original` on it, then confirm it left the folder and appears in the Recycle Bin. This needs the owner's OK, because it adds one item to their Recycle Bin. Also run the probe from a `Worker` thread, the path that bulk deletion uses.
- **R1-B** [note] The K/D key hints sit immediately after each toggle with little spacing ("★ Keep K Delete later D"), denser than the mockup. Consider an 8 px gap before each next control in a polish pass.
- **R1-C** [note] Card titles in Lite use `CODE title` with a space (new `title(prefix_separator=…)`), while Full keeps `CODE_title`. This is intended by Q23, but generated filenames and Share outputs should keep their current rules. They do: `prefix_separator` defaults to `_`.
- **R1-D** [note] Executor follow-ups: F23 (Full Discard semantics), and Browse's independent availability setting still hides unavailable Home clips.

**Addendum (2026-12-12, after the owner's OK and request):**
- Live probe `.scratch/2026-12-12-013-recycle-probe/probe.py` (reviewer): `recycle_original` was run on dummy files from a `QThread` and from a plain thread.
  - Both files left the folder and appear in the Recycle Bin. `Shell.Application` NameSpace(10) lists `dfsorter-recycle-probe-{qthread,thread}.txt` with the original folder.
  - Both calls raised `OSError: Moving video to Recycle Bin failed (0x00270008)`.
- **R1-A** [must], replacing the earlier [should]: `deletion._check_recycle_result` treats every non-zero HRESULT as failure. `ITransferSource::RecycleItem` returned `0x00270008` (COPYENGINE_S_DONT_PROCESS_CHILDREN), a success code. The file is recycled, but the clip is reported as failed and never marked deleted.

  Expected:
  - treat `SUCCEEDED(hr)`, meaning the signed 32-bit value is ≥ 0, as success for every Shell call;
  - keep the `ppsiNewDest` confirmation;
  - keep mapping the FORCE_NUKE and BIN_NOT_FOUND failures to "No Recycle Bin on this drive".

  Add a unit test where the mocked RecycleItem returns `0x00270008` and assert success, and one where it returns `0x8027003A` and assert the file is skipped. Rerun the live probe once, after the fix, on a new dummy file. The owner has approved it, and it should report success.
- **R1-B** [must], promoted by the owner: the K and D key hints belong inside the toggle buttons, not after them.
  - Render each hint as a muted trailing part of the button's own content, for example "★ Keep" followed by a muted "K".
  - Reuse an existing in-button shortcut-hint pattern if the app has one; otherwise add a small shared helper.
  - Both checked and unchecked states keep the `keep`/`discard` roles. The hint uses `text.muted`, or the role's foreground at reduced emphasis when checked.
  - Remove the separate hint labels.

  Re-capture `browse-editor-lite-dark.png`.

### R2 — 2026-12-12
Verdict: pass
Reviewed: 4f6dd2d..f6ed3d5
Checks run:
- `uv run pytest -q tests/test_deletion.py tests/test_lite_browse.py` → 37 passed (reviewer, at f6ed3d5).
- `.scratch/2026-12-12-013-recycle-probe/r1a-live-result.txt` (reviewer read): the app `Worker` recycled a fresh dummy file and reported success. The source left its folder, and the Recycle Bin lists it with its original folder.
- Screenshot `browse-editor-lite-dark.png` re-inspected (reviewer): "★ Keep K" and "Delete later D" each carry their muted hint inside the button, the checked Keep keeps its success role, and the layout otherwise matches V1.
Earlier findings:
- R1-A [must] fixed (a743a93): `_check_recycle_result` accepts non-negative signed HRESULTs, `ppsiNewDest` is still required, and the no-bin codes still skip. Verified by the two HRESULT unit tests and the live Worker probe above.
- R1-B [must] fixed (303b0af): the shared `ShortcutHintButton` in `widgets.py` paints the hint inside, and the separate labels are gone. Verified by screenshot and `-k 'verdict or footer'`.
- R1-C, R1-D [note]: unchanged and tracked as F23.
Findings:
- **R2-A** [note] `CoInitializeEx` now fails the operation on any negative result, including `RPC_E_CHANGED_MODE` on a thread already in the MTA. It is safe because it skips rather than deletes, but such a thread could never recycle. Today's callers (the main thread, `Worker`/QThread and plain threads) all succeeded in probes.
