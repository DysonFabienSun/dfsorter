import logging
import sqlite3
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path

from PySide6.QtCore import QCoreApplication

from . import nvidia, nvidia_profiles
from .app_paths import tool
from .catalogue import normalized
from .game_identity import normalize_label, slug
from .media import discover_paths, inspect_media

translate = QCoreApplication.translate


def game_candidates(registry, root, found, *, kind):
    labels = {
        item["learned_label"]: item.get("profile_name") for item in found if "learned_label" in item
    }
    if not labels:
        return {}
    tracker = nvidia.tracker_index(root) if kind == "nvidia" else {}
    names = nvidia.display_names() if tracker else {}
    config_ids = {
        game.game_id: game for game in registry.games.values() if game.source == "config"
    }
    candidates, configured = {}, {}
    for label, profile in labels.items():
        normalized_label = normalize_label(label) or label
        short_name, cms_id = tracker.get(normalized_label.casefold(), (None, None))
        game_id = slug(profile) if profile else short_name or slug(label)
        name = names.get(cms_id, profile or normalized_label)
        match = registry.game(name) or config_ids.get(game_id)
        if match and match.source == "config" and profile:
            candidates[label] = dict(
                game_id=match.game_id, name=match.name, aliases=(name, label),
                nvidia_cms_id=cms_id, configured=True,
            )
        elif match and match.source == "config":
            configured[label] = match.name
        else:
            candidates[label] = dict(
                game_id=game_id, name=name, aliases=(label,), nvidia_cms_id=cms_id,
            )
    for item in found:
        label = item.get("learned_label")
        if label in configured:
            item["game"] = configured[label]
    return candidates


class ScanCoordinator:
    def __init__(
        self, catalogue, registry, cancelled=lambda: False, progress=lambda text: None, force=False
    ):
        self.catalogue = catalogue
        self.registry = registry
        self.cancelled = cancelled
        self.progress = progress
        self.force = force
        self.executable = tool("ffprobe")
        self.cache = catalogue.media_cache()
        self.metrics = dict(
            traversal=0.0, probing=0.0, database=0.0, hits=0, probes=0, warnings=0, updates=0
        )
        self.last_progress = 0.0

    def report(self, phase, force=False):
        current = time.monotonic()
        if force or current - self.last_progress >= 0.1:
            self.progress(
                translate(
                    "scanning",
                    "{phase}\nCached: {hits} · Inspected: {probes} · Warnings: {warnings} · Catalog updates: {updates}",
                ).format(
                    phase=phase,
                    hits=self.metrics["hits"],
                    probes=self.metrics["probes"],
                    warnings=self.metrics["warnings"],
                    updates=self.metrics["updates"],
                )
            )
            self.last_progress = current

    def inspect(self, item):
        path = Path(item["path"])
        empty = dict(duration=None, created=None, error=None, hdr=None)
        probed = False
        signature = dict(size=None, mtime_ns=None)
        try:
            before = path.stat()
            signature = dict(size=before.st_size, mtime_ns=before.st_mtime_ns)
            cached = self.cache.get(item["path"])
            if (
                not self.force
                and cached
                and (cached["size"], cached["mtime_ns"]) == (before.st_size, before.st_mtime_ns)
                and (
                    time.time() - cached["inspected_at"] < 86400
                    if cached["error"] else cached["hdr"] is not None
                )
            ):
                return {**cached, **item}, None, True, False
            if not self.executable:
                return {**item, **empty}, None, False, False
            probed = True
            info = inspect_media(path, self.executable, self.cancelled)
            info.setdefault("hdr", 0)
            if info.get("tool_unavailable"):
                return {**item, **info}, None, False, True
            after = path.stat()
            signature = dict(size=after.st_size, mtime_ns=after.st_mtime_ns)
            if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                return (
                    {
                        **item,
                        **empty,
                        **signature,
                        "error": translate(
                            "scanning", "File changed during inspection; retry next scan"
                        ),
                    },
                    None,
                    False,
                    True,
                )
            entry = dict(
                path=item["path"],
                **signature,
                inspected_at=time.time(),
                **info,
            )
            return {**item, **info, **signature}, entry, False, True
        except InterruptedError:
            raise
        except FileNotFoundError:
            return {**item, **empty}, None, False, probed
        except OSError as error:
            return {**item, **empty, **signature, "error": str(error)}, None, False, probed

    def folder(self, folder, *, profiles=None):
        started = time.perf_counter()
        self.report(translate("scanning", "Discovering files"), True)
        kind = folder.get("kind", "manual")
        folder_id = folder.get("folder_id")
        rules = (
            self.catalogue.folder_rules(folder_id)
            if folder_id and kind == "manual" and folder.get("assignment_mode") == "automatic"
            else None
        )
        found = discover_paths(
            Path(folder["path"]),
            self.registry,
            folder.get("forced_game"),
            self.cancelled,
            self.report,
            assignment_mode=folder.get("assignment_mode"),
            kind=kind,
            rules=rules,
            profiles=profiles,
        )
        for item in found:
            item["path"] = normalized(item["path"])
        self.metrics["traversal"] += time.perf_counter() - started
        entries = []
        invalidated = []
        started = time.perf_counter()
        self.report(translate("scanning", "Inspecting media"), True)
        try:
            with ThreadPoolExecutor(max_workers=2) as pool:
                pending = {}
                remaining = iter(enumerate(found))
                exhausted = False
                while pending or not exhausted:
                    if self.cancelled():
                        for future in pending:
                            future.cancel()
                        raise InterruptedError(translate("scanning", "Scan canceled"))
                    while len(pending) < 2 and not exhausted:
                        next_item = next(remaining, None)
                        if next_item is None:
                            exhausted = True
                        else:
                            index, item = next_item
                            pending[pool.submit(self.inspect, item)] = index
                    completed, _ = wait(pending, timeout=0.1, return_when=FIRST_COMPLETED)
                    for future in completed:
                        index = pending.pop(future)
                        item, entry, hit, probed = future.result()
                        found[index] = item
                        if entry:
                            entries.append(entry)
                        elif not hit:
                            invalidated.append(item["path"])
                        self.metrics["hits"] += hit
                        self.metrics["probes"] += probed
                        self.metrics["warnings"] += bool(item["error"])
                    self.report(translate("scanning", "Inspecting media"))
        finally:
            self.metrics["probing"] += time.perf_counter() - started
            started = time.perf_counter()
            self.catalogue.cache_media(entries, invalidated)
            for path in invalidated:
                self.cache.pop(path, None)
            self.cache.update((entry["path"], entry) for entry in entries)
            self.metrics["database"] += time.perf_counter() - started
        if self.cancelled():
            raise InterruptedError(translate("scanning", "Scan canceled"))
        return found

    def run(self, folders):
        results, errors = [], []
        scanned_folder_ids, file_problems, folder_errors = [], [], []
        deleted = []
        profiles = None
        self.metrics["learned_games"] = False
        ffprobe_unavailable = not self.executable
        if ffprobe_unavailable:
            errors.append(ffprobe_unavailable_message())
            self.metrics["warnings"] += 1
        for folder in folders:
            try:
                if profiles is None and folder.get("assignment_mode", "automatic") == "automatic":
                    profiles = nvidia_profiles.driver_profile_index()
                found = self.folder(folder, profiles=profiles)
                self.report(translate("scanning", "Updating catalog"), True)
                started = time.perf_counter()
                candidates = game_candidates(
                    self.registry, folder["path"], found, kind=folder.get("kind", "manual"),
                )
                removed = self.catalogue.ingest(
                    folder["folder_id"], found, self.cancelled, game_candidates=candidates,
                    taken_codes={game.code for game in self.registry.games.values()},
                )
                self.metrics["learned_games"] |= bool(candidates)
                deleted.extend((folder["folder_id"], game) for _clip_id, game in removed)
                self.metrics["database"] += time.perf_counter() - started
                self.metrics["updates"] += len(found)
                results.extend(found)
                folder_id = folder["folder_id"]
                scanned_folder_ids.append(folder_id)
                for item in found:
                    if item.get("tool_unavailable"):
                        ffprobe_unavailable = True
                    elif item["error"]:
                        file_problems.append(dict(
                            path=item["path"], folder_id=folder_id, error=item["error"],
                            size=item["size"], mtime_ns=item["mtime_ns"],
                        ))
            except InterruptedError:
                errors.append(
                    translate("scanning", "Scan canceled; current folder was not ingested")
                )
                break
            except (OSError, ValueError, sqlite3.Error) as error:
                errors.append(str(error))
                folder_errors.append(str(error))
                self.metrics["warnings"] += 1
        self.report(translate("scanning", "Scan finished"), True)
        self.metrics["deleted"] = deleted
        logging.info("Scan metrics: %s", self.metrics)
        return results, errors, dict(
            self.metrics, scanned_folder_ids=scanned_folder_ids, file_problems=file_problems,
            folder_errors=folder_errors, ffprobe_unavailable=ffprobe_unavailable,
        )


def ffprobe_unavailable_message():
    return translate(
        "scanning", "ffprobe unavailable; uncached media metadata cannot be inspected"
    )
