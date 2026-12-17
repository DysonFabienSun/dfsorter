# P28 — Dismissed notifications stay dismissed across restarts
<!-- File plans/028-persistent-dismissed-problems.md; ID P28. IDs: DFDesign standards/ids.md. -->

Status: review
Base: 075f9a1
Created: 2026-12-17 · Approved: 2026-12-17

> **Executor:** read this whole file and `AGENTS.md` first. The Decisions are settled; don't relitigate them. Work the Steps in order, one commit per step where practical, and tick each box as it lands. Record baseline, results, deviations and follow-ups under Execution notes only. Stop and ask if a step conflicts with the code. Set Status to `review` when every step is done.

## Goal
Once a notification problem is dismissed, it stays hidden on later launches. It comes back, and its suppression is removed, only when the underlying thing changes: a damaged file's size or modification time, or an error's text.

## Context
Owner, 2026-12-17: "keep a list of suppressed notifications when dismissed, so that it doesn't appear literally every time. If the clip updates and etc, it should reappear and the suppressed list should be removed. Maintain a data structure for this."

Verified at Base:
- **The suppression list already exists, in memory only.** In `src/dfsorter/notifications.py`, `Notifications._dismissed` maps problem key → signature.
  - `dismiss(key)` stores the problem's signature (line 114).
  - `_report` drops a report whose key and signature match a dismissal. When the signature differs, it deletes the dismissal and shows the problem again (lines 70–79).
  - P23 Q8 kept this in memory on purpose ("Nothing is persisted: problems, dismissals and messages last for this run"), and spec `dfsorter-specs-clean.md:595–599` says "for the current run". So every launch re-probes and shows the same damaged files again. That is the "every time".
- **Signatures and keys:**
  - File problems use key `file:<path>`, signature `(size, mtime_ns)`, and are reported through `replace_file_problems(folder_ids, problems)`. `folder_controller.py:513` calls it after each scan with `metrics["scanned_folder_ids"]` and `metrics["file_problems"]` (each problem a dict with `path`, `folder_id`, `size`, `mtime_ns` and `error`, built in `scanning.py:237`).
  - Other problems use signature `(title, reason)`. Their keys include `scan:<message>`, `ffprobe`, `config`, `settings` and `error:<message>`, reported from `folder_controller.py`, `ui.py:834`/`2087`, `browse.py:944` and `project_export_dialog.py:438`.
- **Catalog:** `src/dfsorter/catalogue.py` creates tables with `CREATE TABLE IF NOT EXISTS` in one `executescript` (line 54 on) and sets `PRAGMA user_version = 12` (line 183). It rejects `version > 12` (line 50). There is a `state` key/value table, and `remove_folder(folder_id, purge=True)` is at line 819. `folders.folder_id` is TEXT.
- **Shared database:** DFSorter (live tag build) and DFSorter Dev share this checkout's `data/dfsorter.db` (P5 Q1). A version bump made by Dev would lock the live build out.
- `Notifications(self)` is constructed at `ui.py:240`, after `self.catalogue` (line 237).
- Existing tests: `tests/test_ui.py::test_notification_bell_badge_and_open`, `::test_notification_replacement_and_message_limit`, `::test_scan_notifications_name_failed_file`; migration test `tests/test_core.py` around line 354–386 asserts `user_version == 12`.

## Decisions
- Q1 Persist the existing list: keep the reappear-on-change rules exactly as they are and make the suppression list survive restarts (owner: Q1a). The data structure exists; the missing piece is persistence.
- Q2 Scope: all problem types. File problems match on path plus `(size, mtime_ns)`. Others match on key plus `(title, reason)`, so any wording change brings them back (owner: Q2a).
- Q3 Storage: a new catalog table, so catalog backups include it (owner: Q3a):
  ```sql
  CREATE TABLE IF NOT EXISTS dismissed_problems (
      key TEXT PRIMARY KEY,
      signature TEXT NOT NULL,      -- JSON array of the signature tuple
      folder_id TEXT,               -- file problems only
      dismissed_at TEXT NOT NULL    -- ISO 8601 local time
  );
  ```
  Signatures are stored as JSON arrays and compared as tuples after loading (`tuple(json.loads(...))`).
- Q4 No schema version bump: add the table in the existing `CREATE TABLE IF NOT EXISTS` script and keep `user_version = 12` and the `> 12` check. Older builds ignore the extra table, so the live DFSorter keeps opening the shared catalog (owner: Q4a).
- Q5 Cleanup: prune vanished files (owner: Q5, prune chosen; no restore control, no expiry).
  - After each scan, for every folder in `scanned_folder_ids`, delete the folder's `file:` dismissals whose path no longer exists on disk.
  - `remove_folder` deletes the folder's dismissals in both purge modes.
  - Non-file dismissals are removed only when their problem reappears with a different signature.
- Q6 Lifecycle (repo: follows Q1):
  - Dismiss writes the row; the in-memory dict mirrors the table.
  - A report with a different signature deletes the row and shows the problem.
  - `resolve(key)` does not touch dismissals, as now.
  - At startup `Notifications` loads all rows once. There is no reload during a run.
- Q7 Failure: if the catalog write or delete raises `sqlite3.Error` or `OSError`, keep the in-memory change, so the dismissal still lasts for this run. Don't show UI or crash. This adds no new UI strings (repo: matches P23's quiet model).
- Q8 Ownership: `Notifications` takes an optional `store` (the `Catalogue`). With no store, as in some tests, it behaves exactly as now. `Window` passes `self.catalogue`. File problems carry their `folder_id` so the dismissal can record it (repo).

## Constraints
- Catalog `user_version` stays 12; existing data and the live build are unaffected.
- No change to the bell, badge, seen state, Messages or menu layout.
- No new user-facing strings.

## Steps
- [x] S1 Catalog storage (Q3, Q4). Add the `dismissed_problems` table to the creation script and add these methods:
  - `dismissed_problems()` → `{key: signature tuple}`
  - `save_dismissed_problem(key, signature, folder_id=None)`
  - `forget_dismissed_problems(keys)`
  - `prune_dismissed_files(folder_id)`, which deletes `file:` rows for that folder whose path does not exist
  - `remove_folder` also deletes the folder's rows.

  — check: focused tests in `tests/test_core.py`. A save/load round trip returns tuples. `forget` removes rows. Prune keeps an existing path and drops a missing one. `remove_folder` (both `purge` values) clears its rows. A catalog at version 12 created before this change opens, gains the table, and still reports `user_version == 12`.
- [x] S2 Notifications persistence (Q1, Q2, Q5–Q8). `Notifications(parent=None, store=None)` loads dismissals from the store. `dismiss` saves (with `folder_id` for file problems; add it to `Problem`). `_report` forgets the row when the signature changed. `replace_file_problems` prunes the scanned folders. Writes follow Q7. `ui.py:240` passes the catalogue. — check: focused tests:
  - A dismissed file problem stays hidden for a new `Notifications` on the same catalogue with the same `(size, mtime_ns)`.
  - It reappears and its row is gone when `mtime_ns` changes.
  - A dismissed `scan:` problem stays hidden after a restart and reappears when its reason text changes.
  - A store whose save raises still hides the problem for the run.
  - Existing `test_notification_*` and `test_scan_notifications_name_failed_file` still pass.
- [x] S3 Spec. Update `specs/dfsorter-specs-clean.md:595–599`: problems and confirmations last for the current run, while dismissals are kept in the catalog across restarts until the problem's signature changes, its file disappears from a scanned folder, or its folder is removed. — check: diff review.

## Acceptance checks
- [x] `uv run pytest -q tests/test_core.py -k dismissed` and the new S2 tests → pass, plus `uv run pytest -q tests/test_ui.py -k "notification"` → pass.
- [x] `uv run pytest -q tests/test_core.py -k migrat` → pass, with `user_version` still 12.
- [ ] Manual (owner, DFSorter Dev): dismiss a damaged-file problem, restart, rescan, and it stays dismissed. Touch or replace the file, rescan, and it shows again.

## Out of scope
- A "Restore dismissed" control or expiry (not chosen in Q5).
- Persisting problems themselves, seen state or Messages.
- Changing which conditions raise problems.

## Execution notes

Baseline: `5cbb14a`, 2026-12-17. The only commit since `075f9a1` added this plan and its index entry. The working tree was clean. `uv run pytest -q tests/test_core.py -k migrat` → 7 passed, 131 deselected. `uv run pytest -q tests/test_ui.py -k notification` → 6 passed, 400 deselected. `uv run pytest -q tests/test_core.py -k dismissed` → 138 deselected (no dismissal tests yet).

- S1: `cdabe27`. `uv run pytest -q tests/test_core.py -k 'dismissed or migrat or test_remove_folder_purges_catalogue_without_deleting_sources'` → 13 passed, 130 deselected. `uv run ruff check src/dfsorter/catalogue.py tests/test_core.py` → passed.
- S2: `6100865`. `uv run pytest -q tests/test_notifications.py tests/test_ui.py -k notification` → 13 passed, 400 deselected. `uv run pytest -q tests/test_ui.py::test_home_removes_folder_entries_after_confirmation` → 1 passed in Dark mode. Ruff and whitespace checks passed.
- S3: `7598d30`. Reviewed `git diff -- specs/dfsorter-specs-clean.md` against Q1, Q2 and Q5. `git diff --check` passed.

Automated acceptance at `7598d30`

- `uv run pytest -q tests/test_core.py -k dismissed` → 5 passed, 138 deselected.
- `uv run pytest -q tests/test_notifications.py` → 7 passed.
- `uv run pytest -q tests/test_ui.py -k notification` → 6 passed, 400 deselected.
- `uv run pytest -q tests/test_core.py -k migrat` → 8 passed, 135 deselected. The version 12 migration case verified the version remained 12 and existing clips were preserved.
- `uv run ruff check src/dfsorter/catalogue.py src/dfsorter/notifications.py src/dfsorter/ui.py src/dfsorter/folder_controller.py tests/test_core.py tests/test_notifications.py tests/test_ui.py` and `git diff --check 5cbb14a..HEAD` passed.

Follow-ups:

- Owner manual acceptance in DFSorter Dev is pending.
- The existing `scan:<message>` and `error:<message>` producers use message text in the key. Changed text is shown under a new key, so the earlier dismissal row survives under its old key. Clearing those rows when the same source reports different text would require stable producer keys and was outside P28's key-preservation decision.

Blocked: None.

Summary: Dismissals load once per launch from the catalog. Signature changes, vanished files in scanned folders and folder removal clear matching suppressions. Folder removal returns the deleted keys so the running application can clear its in-memory copy without reloading. Catalog write errors preserve in-memory dismiss and reappearance behavior. All three implementation steps and automated acceptance passed.

## Review

### R1 — 2026-12-17
Verdict: pass
Reviewed: 5cbb14a..79d353b (P28 commits cdabe27, 6100865, 7598d30, 79d353b; b21e93c and c806695 belong to other plan work)
Checks run:
- `uv run pytest -q tests/test_notifications.py tests/test_core.py -k "dismiss or notification"` at 79d353b → 12 passed (run by the reviewer).
- `tests/test_core.py -k migrat` → 8 passed with `user_version` 12; `tests/test_ui.py -k notification` → 6 passed; Dark folder-removal regression → 1 passed. Accepted from Execution notes at 7598d30 (79d353b changes only the plan files).
- Diff review:
  - The table sits in the existing `CREATE TABLE IF NOT EXISTS` script, with no version bump (Q4).
  - `Notifications` loads dismissals once, saves on Dismiss with `folder_id`, and forgets a row when the signature changes (Q6).
  - Scans prune vanished files per scanned folder, and `remove_folder` deletes and returns its keys, so the running app clears them too (Q5).
  - Every write is wrapped in `suppress(sqlite3.Error, OSError)` (Q7). No new UI strings.
Findings:
- **R1-A** [note] Keys built from message text (`scan:<message>`, `error:<message>`, `ui.py:834`, `browse.py:944`, `folder_controller.py:498`) never match again once the wording changes, so their dismissal rows stay in `dismissed_problems` indefinitely. The table is small, but it only grows. Follow-up: give those producers stable keys, or drop non-file rows not reported for a set period. Goes to Ideas.
- **R1-B** [note] Dismissing a generic error now hides that exact error text on every later launch too. That matches Q2, but the owner should know: a recurring error with the same wording won't resurface after Dismiss.
Owner check left: the manual DFSorter Dev check in Acceptance.
