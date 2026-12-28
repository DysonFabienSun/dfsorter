import json
import logging
import os
import re
import sqlite3
from collections import defaultdict
from contextlib import contextmanager, nullcontext, suppress
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import QCoreApplication

from .folder_assignment import validate_assignment
from .folder_mapping import rule_key
from .game_identity import GAME_CODE_PATTERN, generate_code, normalize_label, slug
from .recorder_sources import kinds, source as recorder_source

translate = QCoreApplication.translate


def normalized(path) -> str:
    """Resolve a stored path without discarding its filesystem capitalization."""
    return str(Path(path).resolve())


def now():
    return datetime.now(timezone.utc).isoformat()


def folder_overlaps(root, folders, *, exclude=None):
    return any(
        folder["folder_id"] != exclude
        and (root.is_relative_to(Path(folder["path"])) or Path(folder["path"]).is_relative_to(root))
        for folder in folders
    )


class Catalogue:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self.undo_stack = []
        self.redo_stack = []
        self.membership_revisions = defaultdict(int)
        self.invalidated_clip_histories = set()
        self.removed_clip_ids = set()
        with self.connection() as database:
            version = database.execute("PRAGMA user_version").fetchone()[0]
        if version > 13:
            raise ValueError(
                translate("catalogue", "This catalog requires a newer DFSorter version")
            )
        upgrading = 0 < version < 13
        if upgrading:
            self.backup()
        with self.connection() as database:
            if upgrading:
                database.execute("PRAGMA foreign_keys = OFF")
            database.executescript("""
                BEGIN IMMEDIATE;
                CREATE TABLE IF NOT EXISTS clips (
                    clip_id TEXT PRIMARY KEY, source_path TEXT UNIQUE NOT NULL,
                    game TEXT, triage TEXT CHECK(triage IN ('keep','discard')),
                    rating INTEGER CHECK(rating BETWEEN 1 AND 5),
                    tag TEXT, mainline TEXT, description TEXT,
                    metadata TEXT NOT NULL DEFAULT '{}', in_ms INTEGER, out_ms INTEGER,
                    catalogue_modified_at TEXT NOT NULL,
                    CHECK((in_ms IS NULL AND out_ms IS NULL) OR
                          (in_ms >= 0 AND out_ms > in_ms))
                );
                CREATE TABLE IF NOT EXISTS folders (
                    folder_id TEXT PRIMARY KEY, path TEXT UNIQUE NOT NULL,
                    enabled INTEGER NOT NULL DEFAULT 1, forced_game TEXT
                );
                CREATE TABLE IF NOT EXISTS sources (
                    folder_id TEXT REFERENCES folders ON DELETE CASCADE,
                    clip_id TEXT REFERENCES clips ON DELETE CASCADE,
                    PRIMARY KEY(folder_id, clip_id)
                );
                CREATE TABLE IF NOT EXISTS folder_rules (
                    folder_id TEXT NOT NULL REFERENCES folders ON DELETE CASCADE,
                    relative_path TEXT NOT NULL, game TEXT,
                    PRIMARY KEY(folder_id, relative_path)
                );
                CREATE TABLE IF NOT EXISTS projects (
                    project_id TEXT PRIMARY KEY, name TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS members (
                    project_id TEXT REFERENCES projects ON DELETE CASCADE,
                    clip_id TEXT REFERENCES clips ON DELETE CASCADE,
                    PRIMARY KEY(project_id, clip_id)
                );
                CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS dismissed_problems (
                    key TEXT PRIMARY KEY, signature TEXT NOT NULL,
                    folder_id TEXT, dismissed_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS games (
                    game_id TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE, code TEXT NOT NULL UNIQUE,
                    aliases TEXT NOT NULL DEFAULT '[]', nvidia_cms_id TEXT,
                    source TEXT NOT NULL, created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS game_overlays (
                    game_id TEXT PRIMARY KEY, aliases TEXT NOT NULL DEFAULT '[]', nvidia_cms_id TEXT
                );
                CREATE TABLE IF NOT EXISTS deleted_sources (
                    clip_id TEXT PRIMARY KEY REFERENCES clips ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS media_cache (
                    path TEXT PRIMARY KEY, size INTEGER NOT NULL, mtime_ns INTEGER NOT NULL,
                    duration REAL, created TEXT, error TEXT, inspected_at REAL NOT NULL,
                    hdr INTEGER
                );
                CREATE TABLE IF NOT EXISTS picture_cache (
                    path TEXT PRIMARY KEY, size INTEGER NOT NULL, mtime_ns INTEGER NOT NULL,
                    rule_version INTEGER NOT NULL, result TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS export_jobs (
                    job_id TEXT PRIMARY KEY, manifest TEXT NOT NULL,
                    status TEXT NOT NULL, created_at TEXT NOT NULL
                );
            """)
            version = database.execute("PRAGMA user_version").fetchone()[0]
            if version < 4:
                columns = {row["name"] for row in database.execute("PRAGMA table_info(clips)")}
                if "technical_condition" in columns:
                    database.execute("ALTER TABLE clips RENAME COLUMN technical_condition TO tag")
            if version < 8 and "hdr" not in {
                row["name"] for row in database.execute("PRAGMA table_info(media_cache)")
            }:
                database.execute("ALTER TABLE media_cache ADD COLUMN hdr INTEGER")
            if version < 3:
                for table, column in [
                    ("folders", "path"),
                    ("clips", "source_path"),
                    ("media_cache", "path"),
                ]:
                    rows = database.execute(f"SELECT {column} FROM {table}").fetchall()
                    for row in rows:
                        try:
                            restored = normalized(row[0])
                        except (OSError, RuntimeError):
                            continue
                        if restored != row[0]:
                            database.execute(
                                f"UPDATE {table} SET {column}=? WHERE {column}=?",
                                (restored, row[0]),
                            )
            if os.name == "nt":
                database.execute(
                    "CREATE UNIQUE INDEX IF NOT EXISTS clip_path_identity "
                    "ON clips(source_path COLLATE NOCASE)"
                )
            database.execute(
                "CREATE INDEX IF NOT EXISTS tag_casefold_identity "
                "ON clips(casefold(tag)) WHERE tag IS NOT NULL"
            )
            if version < 9:
                if "output_preferences" not in {
                    row["name"] for row in database.execute("PRAGMA table_info(projects)")
                }:
                    database.execute(
                        "ALTER TABLE projects ADD COLUMN output_preferences TEXT NOT NULL DEFAULT '{}'"
                    )
                legacy = database.execute(
                    "SELECT value FROM state WHERE key='active_project'"
                ).fetchone()
                legacy_id = json.loads(legacy[0]) if legacy else None
                if isinstance(legacy_id, str) and database.execute(
                    "SELECT 1 FROM projects WHERE project_id=?", (legacy_id,)
                ).fetchone():
                    database.execute(
                        "INSERT OR IGNORE INTO state VALUES ('review_destination', ?)", (legacy[0],)
                    )
                database.execute("DELETE FROM state WHERE key='active_project'")
            if "assignment_mode" not in {
                row["name"] for row in database.execute("PRAGMA table_info(folders)")
            }:
                database.execute(
                    "ALTER TABLE folders ADD COLUMN assignment_mode TEXT NOT NULL DEFAULT 'automatic'"
                )
                database.execute(
                    "UPDATE folders SET assignment_mode='single_game' "
                    "WHERE forced_game IS NOT NULL AND forced_game != ''"
                )
            if "kind" not in {
                row["name"] for row in database.execute("PRAGMA table_info(folders)")
            }:
                database.execute(
                    "ALTER TABLE folders ADD COLUMN kind TEXT NOT NULL DEFAULT 'manual'"
                )
            if 0 < version < 13:
                self._migrate_recorder_tables(database)
            if os.name == "nt":
                database.execute(
                    "CREATE UNIQUE INDEX IF NOT EXISTS folder_path_identity "
                    "ON folders(path COLLATE NOCASE)"
                )
            database.execute("PRAGMA user_version = 13")

    @staticmethod
    def _migrate_recorder_tables(database):
        database.execute("""
            CREATE TABLE folders_new (
                folder_id TEXT PRIMARY KEY, path TEXT UNIQUE NOT NULL,
                enabled INTEGER NOT NULL DEFAULT 1, forced_game TEXT,
                assignment_mode TEXT NOT NULL DEFAULT 'automatic',
                kind TEXT NOT NULL DEFAULT 'manual'
            )
        """)
        database.execute("""
            CREATE TABLE games_new (
                game_id TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE, code TEXT NOT NULL UNIQUE,
                aliases TEXT NOT NULL DEFAULT '[]', nvidia_cms_id TEXT,
                source TEXT NOT NULL, created_at TEXT NOT NULL
            )
        """)
        database.execute("""
            INSERT INTO folders_new
            SELECT folder_id, path, enabled, forced_game, assignment_mode, kind FROM folders
        """)
        database.execute("""
            INSERT INTO games_new
            SELECT game_id, name, code, aliases, nvidia_cms_id, source, created_at FROM games
        """)
        database.execute("DROP TABLE folders")
        database.execute("DROP TABLE games")
        database.execute("ALTER TABLE folders_new RENAME TO folders")
        database.execute("ALTER TABLE games_new RENAME TO games")
        violations = database.execute("PRAGMA foreign_key_check").fetchall()
        if violations:
            raise ValueError(f"Catalog migration found foreign key violations: {[tuple(row) for row in violations]}")

    def games(self, *, database=None):
        if database is not None:
            return self._games(database, "SELECT * FROM games ORDER BY name")
        with self.connection() as connection:
            return self.games(database=connection)

    def game_overlays(self, *, database=None):
        if database is not None:
            return self._games(database, "SELECT * FROM game_overlays")
        with self.connection() as connection:
            return self.game_overlays(database=connection)

    @staticmethod
    def _games(database, query, parameters=()):
        return [
            {**row, "aliases": json.loads(row["aliases"])}
            for row in database.execute(query, parameters)
        ]

    def learn_game(self, game_id, name, *, aliases=(), nvidia_cms_id=None, source="nvidia",
                   taken=(), code=None, database=None):
        if source not in ("folder", *kinds()):
            raise ValueError(f"Invalid learned game source: {source!r}")
        if database is None:
            with self.connection() as transaction:
                transaction.execute("BEGIN IMMEDIATE")
                return self.learn_game(game_id, name, aliases=aliases, nvidia_cms_id=nvidia_cms_id,
                                       source=source, taken=taken, code=code, database=transaction)
        games = self._games(database, "SELECT * FROM games ORDER BY name")
        name_key = normalize_label(name).casefold()
        match = next(
            (game for game in games if normalize_label(game["name"]).casefold() == name_key),
            None,
        )
        if match is None:
            match = next(
                (game for game in games if game["game_id"] == game_id or name_key in {
                    normalize_label(label).casefold() for label in game["aliases"]
                }),
                None,
            )
        if code is not None:
            if match:
                raise ValueError(translate("catalogue", "This game name is already used"))
            if not re.fullmatch(GAME_CODE_PATTERN, code):
                raise ValueError(
                    translate(
                        "catalogue", "The code must contain 2–6 uppercase ASCII letters or digits"
                    )
                )
            if code in taken or any(game["code"] == code for game in games):
                raise ValueError(translate("catalogue", "This game code is already used"))
        if match:
            updated = self._game_aliases(match["name"], match["aliases"], (name, *aliases))
            cms_id = match["nvidia_cms_id"] or nvidia_cms_id
            database.execute(
                "UPDATE games SET aliases=?, nvidia_cms_id=? WHERE game_id=?",
                (json.dumps(updated), cms_id, match["game_id"]),
            )
            return {**match, "aliases": updated, "nvidia_cms_id": cms_id}
        game = dict(
            game_id=game_id, name=name, code=code or generate_code(name, {*taken, *(g["code"] for g in games)}),
            aliases=self._game_aliases(name, aliases), nvidia_cms_id=nvidia_cms_id,
            source=source, created_at=now(),
        )
        database.execute(
            "INSERT INTO games VALUES (:game_id,:name,:code,:aliases,:nvidia_cms_id,:source,:created_at)",
            {**game, "aliases": json.dumps(game["aliases"])},
        )
        return game

    @staticmethod
    def _game_aliases(name, *groups):
        return list(dict.fromkeys(alias for group in groups for alias in group if alias != name))

    def rename_game(self, old, name, code):
        name = normalize_label(name)
        if not name:
            raise ValueError(translate("catalogue", "A game name is required"))
        if not re.fullmatch(GAME_CODE_PATTERN, code):
            raise ValueError(
                translate(
                    "catalogue", "The code must contain 2–6 uppercase ASCII letters or digits"
                )
            )
        with self.connection() as database:
            database.execute("BEGIN IMMEDIATE")
            games = self._games(database, "SELECT * FROM games")
            source = next((game for game in games if game["name"] == old), None)
            if source is None:
                raise ValueError(translate("catalogue", "Game no longer exists"))
            for game in games:
                if game is source:
                    continue
                if game["code"] == code:
                    raise ValueError(translate("catalogue", "This game code is already used"))
                if normalize_label(name).casefold() in {
                    normalize_label(label).casefold() for label in [game["name"], *game["aliases"]]
                }:
                    raise ValueError(translate("catalogue", "This game name is already used"))
            aliases = self._game_aliases(name, source["aliases"], (old,))
            database.execute(
                "UPDATE games SET name=?,code=?,aliases=? WHERE game_id=?",
                (name, code, json.dumps(aliases), source["game_id"]),
            )
            if old != name:
                self._rewrite_game(database, source, name)

    def merge_game(self, source, target, *, config_id=None):
        with self.connection() as database:
            database.execute("BEGIN IMMEDIATE")
            matches = self._games(database, "SELECT * FROM games WHERE name=?", (source,))
            if not matches or source == target:
                raise ValueError(translate("catalogue", "Choose two different games"))
            if config_id is not None:
                self._fold_game(database, matches[0], target, config_id)
                return
            destinations = self._games(database, "SELECT * FROM games WHERE name=?", (target,))
            if not destinations:
                raise ValueError(translate("catalogue", "Destination game no longer exists"))
            old, survivor = matches[0], destinations[0]
            aliases = self._game_aliases(target, survivor["aliases"], (source,), old["aliases"])
            database.execute(
                "UPDATE games SET aliases=?,nvidia_cms_id=COALESCE(nvidia_cms_id,?) WHERE game_id=?",
                (json.dumps(aliases), old["nvidia_cms_id"], survivor["game_id"]),
            )
            self._rewrite_game(database, old, target)
            database.execute("DELETE FROM games WHERE game_id=?", (old["game_id"],))

    @staticmethod
    def _rewrite_game(database, source, target):
        if source["name"] != target:
            database.execute(
                "UPDATE clips SET game=?,catalogue_modified_at=? WHERE game=?",
                (target, now(), source["name"]),
            )
            database.execute("UPDATE folders SET forced_game=? WHERE forced_game=?", (target, source["name"]))
            database.execute("UPDATE folder_rules SET game=? WHERE game=?", (target, source["name"]))

    def fold_into_config(self, learned_id, config_name, *, database=None):
        if database is None:
            with self.connection() as transaction:
                transaction.execute("BEGIN IMMEDIATE")
                self.fold_into_config(learned_id, config_name, database=transaction)
            return
        rows = self._games(database, "SELECT * FROM games WHERE game_id=?", (learned_id,))
        if rows:
            self._fold_game(database, rows[0], config_name, slug(config_name))

    def _fold_game(self, database, source, target, config_id):
        self._save_game_overlay(
            database, config_id, target, (source["name"], *source["aliases"]), source["nvidia_cms_id"],
        )
        self._rewrite_game(database, source, target)
        database.execute("DELETE FROM games WHERE game_id=?", (source["game_id"],))

    def _save_game_overlay(self, database, game_id, name, aliases, nvidia_cms_id):
        rows = self._games(database, "SELECT * FROM game_overlays WHERE game_id=?", (game_id,))
        existing = rows[0] if rows else {"aliases": [], "nvidia_cms_id": None}
        aliases = self._game_aliases(name, existing["aliases"], aliases)
        database.execute(
            "INSERT INTO game_overlays VALUES (?,?,?) ON CONFLICT(game_id) DO UPDATE SET "
            "aliases=excluded.aliases,nvidia_cms_id=excluded.nvidia_cms_id",
            (game_id, json.dumps(aliases), existing["nvidia_cms_id"] or nvidia_cms_id),
        )

    def restore_orphan_games(self, registry, *, database):
        names = database.execute("""
            SELECT game AS name FROM clips
            UNION SELECT game FROM folder_rules
            UNION SELECT forced_game FROM folders
            ORDER BY name
        """)
        orphans = [name for (name,) in names if name and registry.game(name) is None]
        if not orphans:
            return []

        games = self.games(database=database)
        taken_ids = {game["game_id"] for game in games}
        taken_ids.update(game.game_id for game in registry.games.values())
        taken_codes = {game["code"] for game in games}
        taken_codes.update(game.code for game in registry.games.values())
        overlays = {row["game_id"]: row for row in self.game_overlays(database=database)}

        for name in orphans:
            base_id = game_id = slug(name)
            suffix = 2
            while game_id in taken_ids:
                game_id = f"{base_id}_{suffix}"
                suffix += 1
            code = generate_code(name, taken_codes)
            overlay = overlays.pop(base_id, None)
            aliases = overlay["aliases"] if overlay else []
            cms_id = overlay["nvidia_cms_id"] if overlay else None
            database.execute(
                "INSERT INTO games (game_id,name,code,aliases,nvidia_cms_id,source,created_at) "
                "VALUES (?,?,?,?,?,?,?)",
                (game_id, name, code, json.dumps(aliases), cms_id, "nvidia" if cms_id else "folder", now()),
            )
            if overlay is not None:
                database.execute("DELETE FROM game_overlays WHERE game_id=?", (base_id,))
            taken_ids.add(game_id)
            taken_codes.add(code)
        return orphans

    def export_jobs(self):
        return [
            {"job_id": row["job_id"], "manifest": json.loads(row["manifest"]),
             "status": row["status"]}
            for row in self.rows("SELECT * FROM export_jobs ORDER BY created_at")
        ]

    def save_export_job(self, job_id, manifest, status):
        with self.connection() as database:
            database.execute(
                "INSERT INTO export_jobs(job_id,manifest,status,created_at) "
                "VALUES(?,?,?,?) ON CONFLICT(job_id) DO UPDATE SET "
                "manifest=excluded.manifest,status=excluded.status",
                (job_id, json.dumps(manifest), status, now()),
            )

    def delete_export_job(self, job_id):
        with self.connection() as database:
            database.execute("DELETE FROM export_jobs WHERE job_id=?", (job_id,))

    def hidden_deleted_ids(self):
        """Hide intentional deletions until their current (possibly relinked) source returns."""
        rows = self.rows("SELECT clip_id, source_path FROM deleted_sources JOIN clips USING(clip_id)")
        restored = {row["clip_id"] for row in rows if Path(row["source_path"]).is_file()}
        if restored:
            with self.connection() as database:
                database.executemany(
                    "DELETE FROM deleted_sources WHERE clip_id=?", [(clip_id,) for clip_id in restored]
                )
        return {row["clip_id"] for row in rows} - restored

    def media_cache(self):
        return {row["path"]: row for row in self.rows("SELECT * FROM media_cache")}

    def cache_media(self, entries, invalidated=()):
        with self.connection() as database:
            database.executemany(
                "DELETE FROM media_cache WHERE path=?", [(path,) for path in invalidated]
            )
            database.executemany(
                "INSERT OR REPLACE INTO media_cache "
                "(path,size,mtime_ns,duration,created,error,inspected_at,hdr) VALUES "
                "(:path,:size,:mtime_ns,:duration,:created,:error,:inspected_at,:hdr)",
                [{**entry, "hdr": entry.get("hdr")} for entry in entries],
            )

    def cached_picture(self, path, identity, rule_version):
        rows = self.rows(
            "SELECT result FROM picture_cache WHERE path=? AND size=? AND mtime_ns=? "
            "AND rule_version=?", (str(path), *identity, rule_version),
        )
        return json.loads(rows[0]["result"]) if rows else None

    def cache_picture(self, path, identity, rule_version, result):
        with self.connection() as database:
            database.execute(
                "INSERT OR REPLACE INTO picture_cache (path,size,mtime_ns,rule_version,result) "
                "VALUES (?,?,?,?,?)", (str(path), *identity, rule_version, json.dumps(result)),
            )

    @contextmanager
    def connection(self):
        database = sqlite3.connect(self.path, timeout=10)
        database.row_factory = sqlite3.Row
        database.create_function(
            "casefold",
            1,
            lambda value: value.casefold() if isinstance(value, str) else value,
            deterministic=True,
        )
        database.execute("PRAGMA foreign_keys = ON")
        try:
            with database:
                yield database
        finally:
            database.close()

    def rows(self, sql, parameters=()):
        with self.connection() as database:
            return [dict(row) for row in database.execute(sql, parameters)]

    def clips(self):
        result = self.rows("SELECT * FROM clips ORDER BY source_path COLLATE NOCASE")
        for clip in result:
            clip["metadata"] = json.loads(clip["metadata"])
        return result

    def clip(self, clip_id):
        rows = self.rows("SELECT * FROM clips WHERE clip_id=?", (clip_id,))
        if not rows:
            raise ValueError(translate("catalogue", "Clip no longer exists"))
        clip = rows[0]
        clip["metadata"] = json.loads(clip["metadata"])
        return clip

    def tag_exists(self, tag):
        return bool(
            self.rows(
                "SELECT 1 FROM clips "
                "WHERE tag IS NOT NULL AND casefold(tag)=? LIMIT 1",
                (tag.casefold(),),
            )
        )

    def state(self, key, default=None):
        rows = self.rows("SELECT value FROM state WHERE key=?", (key,))
        return json.loads(rows[0]["value"]) if rows else default

    def set_state(self, key, value):
        with self.connection() as database:
            database.execute("INSERT OR REPLACE INTO state VALUES (?,?)", (key, json.dumps(value)))

    def dismissed_problems(self):
        return {
            row["key"]: tuple(json.loads(row["signature"]))
            for row in self.rows("SELECT key, signature FROM dismissed_problems")
        }

    def save_dismissed_problem(self, key, signature, folder_id=None):
        with self.connection() as database:
            database.execute(
                "INSERT OR REPLACE INTO dismissed_problems (key, signature, folder_id, dismissed_at) "
                "VALUES (?,?,?,?)",
                (key, json.dumps(signature), folder_id, datetime.now().astimezone().isoformat()),
            )

    def forget_dismissed_problems(self, keys):
        with self.connection() as database:
            database.executemany("DELETE FROM dismissed_problems WHERE key=?", ((key,) for key in keys))

    def prune_dismissed_files(self, folder_id):
        missing = set()
        for row in self.rows(
            "SELECT key FROM dismissed_problems WHERE folder_id=? AND key GLOB 'file:*'", (folder_id,)
        ):
            key = row["key"]
            try:
                Path(key.removeprefix("file:")).stat()
            except (FileNotFoundError, NotADirectoryError):
                missing.add(key)
        if missing:
            # Return vanished keys for in-memory cleanup even if the catalog cannot be written.
            with suppress(sqlite3.Error, OSError):
                with self.connection() as database:
                    database.executemany(
                        "DELETE FROM dismissed_problems WHERE folder_id=? AND key=?",
                        ((folder_id, key) for key in missing),
                    )
        return missing

    def folders(self):
        return self.rows("SELECT * FROM folders ORDER BY path COLLATE NOCASE")

    def folder_rules(self, folder_id):
        return {
            row["relative_path"]: row["game"] for row in self.rows(
                "SELECT relative_path,game FROM folder_rules WHERE folder_id=?", (folder_id,),
            )
        }

    def save_folder_mapping(self, folder_id, rules, reassignments, new_games, *, database=None):
        """Replace a folder's rules and apply guarded (clip ID, old game, new game) edits."""
        if database is None:
            with self.connection() as transaction:
                transaction.execute("BEGIN IMMEDIATE")
                self.save_folder_mapping(folder_id, rules, reassignments, new_games, database=transaction)
            return
        folder = database.execute("SELECT kind FROM folders WHERE folder_id=?", (folder_id,)).fetchone()
        if folder is None or folder["kind"] != "manual":
            raise ValueError(
                translate("catalogue", "Game mappings require a manual capture folder")
            )
        for game in new_games:
            self.learn_game(**game, source="folder", database=database)
        database.execute("DELETE FROM folder_rules WHERE folder_id=?", (folder_id,))
        database.executemany(
            "INSERT INTO folder_rules VALUES (?,?,?)",
            [(folder_id, rule_key(path), game) for path, game in rules.items()],
        )
        database.executemany(
            "UPDATE clips SET game=?,catalogue_modified_at=? WHERE clip_id=? "
            "AND (game IS NULL OR game=?) AND game IS NOT ? "
            "AND EXISTS (SELECT 1 FROM sources WHERE folder_id=? AND sources.clip_id=clips.clip_id)",
            [(new, now(), clip_id, old, new, folder_id) for clip_id, old, new in reassignments if old != new],
        )

    def clip_folder_names(self):
        return {
            row["clip_id"]: Path(row["path"]).name
            for row in self.rows(
                "SELECT sources.clip_id, folders.path "
                "FROM sources JOIN folders USING(folder_id)"
            )
        }

    def session_excluded_ids(self):
        return {
            row["clip_id"]
            for row in self.rows(
                "SELECT DISTINCT clip_id FROM sources JOIN folders USING(folder_id) WHERE enabled=0"
            )
        }

    def add_folder(self, path, forced_game=None, *, assignment_mode=None, kind="manual", database=None):
        if kind not in ("manual", *kinds()):
            raise ValueError(f"Invalid capture folder kind: {kind!r}")
        assignment_mode, forced_game = validate_assignment(assignment_mode, forced_game)
        recorder = recorder_source(kind)
        if recorder and assignment_mode != "automatic":
            raise ValueError(translate("catalogue", recorder.locked_note))
        path = Path(normalized(path))
        if not path.is_dir():
            raise ValueError(translate("catalogue", "Capture folder does not exist"))
        folder_id = uuid4().hex
        with self.connection() if database is None else nullcontext(database) as transaction:
            if database is None:
                transaction.execute("BEGIN IMMEDIATE")
            if folder_overlaps(path, transaction.execute("SELECT * FROM folders")):
                raise ValueError(translate("catalogue", "Capture folders must not overlap"))
            transaction.execute(
                "INSERT INTO folders(folder_id,path,enabled,forced_game,assignment_mode,kind) "
                "VALUES (?,?,1,?,?,?)", (folder_id, str(path), forced_game, assignment_mode, kind),
            )
        return folder_id

    def convert_source_root(self, kind, root):
        recorder = recorder_source(kind)
        if kind not in ("manual", *kinds()):
            raise ValueError(f"Invalid capture folder kind: {kind!r}")
        if recorder is None or root is None:
            return None
        root = Path(normalized(root))
        with self.connection() as database:
            database.execute("BEGIN IMMEDIATE")
            folders = database.execute("SELECT folder_id,path FROM folders WHERE kind='manual'")
            match = next((row for row in folders if Path(row["path"]) == root), None)
            if match is None:
                return None
            folder_id = match["folder_id"]
            database.execute(
                "UPDATE folders SET kind=?,assignment_mode='automatic',forced_game=NULL "
                "WHERE folder_id=?", (kind, folder_id),
            )
        logging.info("Converted existing capture folder to %s: %s", recorder.display_name, root)
        return folder_id

    def set_folder_assignment(self, folder_id, mode, game=None, *, games):
        mode, game = validate_assignment(mode, game, games)
        self.update_folder(folder_id, mode=mode, game=game, games=games)

    def enable_folder(self, folder_id, enabled):
        with self.connection() as database:
            database.execute(
                "UPDATE folders SET enabled=? WHERE folder_id=?", (int(enabled), folder_id)
            )

    def ingest(self, folder_id, discovered, cancelled=lambda: False, *, game_candidates=None,
               taken_codes=(), database=None):
        """Ingest one scan, or join the existing transaction for a newly added folder."""
        removed = []
        discovered_paths = set()
        learned = {}
        with self.connection() if database is None else nullcontext(database) as transaction:
            if database is None:
                transaction.execute("BEGIN IMMEDIATE")
            for label, candidate in (game_candidates or {}).items():
                if cancelled():
                    raise InterruptedError(translate("catalogue", "Scan canceled"))
                if candidate.get("configured"):
                    name = candidate["name"]
                    self._save_game_overlay(
                        transaction, candidate["game_id"], name,
                        candidate["aliases"], candidate["nvidia_cms_id"],
                    )
                else:
                    name = self.learn_game(**candidate, taken=taken_codes, database=transaction)["name"]
                learned[label] = name
            for item in discovered:
                if cancelled():
                    raise InterruptedError(translate("catalogue", "Scan canceled"))
                path = normalized(item["path"])
                game = learned.get(item.get("learned_label"), item["game"])
                discovered_paths.add(os.path.normcase(path))
                transaction.execute(
                    """INSERT OR IGNORE INTO clips
                    (clip_id,source_path,game,catalogue_modified_at) VALUES (?,?,?,?)""",
                    (uuid4().hex, path, game, now()),
                )
                clip_id = transaction.execute(
                    "SELECT clip_id FROM clips WHERE source_path=?"
                    + (" COLLATE NOCASE" if os.name == "nt" else ""),
                    (path,),
                ).fetchone()[0]
                if game is not None:
                    transaction.execute(
                        "UPDATE clips SET game=?,catalogue_modified_at=? "
                        "WHERE clip_id=? AND game IS NULL",
                        (game, now(), clip_id),
                    )
                transaction.execute("INSERT OR IGNORE INTO sources VALUES (?,?)", (folder_id, clip_id))
            if cancelled():
                raise InterruptedError(translate("catalogue", "Scan canceled"))
            candidates = transaction.execute(
                "SELECT clips.* FROM clips JOIN sources USING(clip_id) "
                "WHERE sources.folder_id=? AND NOT EXISTS "
                "(SELECT 1 FROM members WHERE members.clip_id=clips.clip_id) AND NOT EXISTS "
                "(SELECT 1 FROM deleted_sources WHERE deleted_sources.clip_id=clips.clip_id) "
                "AND triage IS NULL AND rating IS NULL AND tag IS NULL "
                "AND mainline IS NULL AND description IS NULL AND metadata='{}' "
                "AND in_ms IS NULL AND out_ms IS NULL",
                (folder_id,),
            ).fetchall()
            for clip in candidates:
                if cancelled():
                    raise InterruptedError(translate("catalogue", "Scan canceled"))
                path = clip["source_path"]
                if os.path.normcase(path) in discovered_paths:
                    continue
                try:
                    Path(path).stat()
                except FileNotFoundError:
                    removed.append((clip["clip_id"], clip["game"] or None))
                except OSError:
                    continue
            if removed:
                self._purge_clips(transaction, [clip_id for clip_id, _game in removed])
            if cancelled():
                raise InterruptedError(translate("catalogue", "Scan canceled"))
        if learned:
            for item in discovered:
                item["game"] = learned.get(item.get("learned_label"), item["game"])
        if removed:
            self._invalidate_removed_clips(clip_id for clip_id, _game in removed)
            self.undo_stack.clear()
            self.redo_stack.clear()
        return removed

    def unlinked_clips(self):
        linked = {row["clip_id"] for row in self.rows("SELECT DISTINCT clip_id FROM sources")}
        return [clip for clip in self.clips() if clip["clip_id"] not in linked]

    def backup(self):
        directory = self.path.parent / "backups"
        directory.mkdir(exist_ok=True)
        target = directory / f"catalogue-{datetime.now():%Y%m%d-%H%M%S-%f}.db"
        with self.connection() as source, sqlite3.connect(target) as destination:
            source.backup(destination)
        return target

    def _purge_clips(self, database, clip_ids):
        clip_ids = set(clip_ids)
        database.executemany(
            "DELETE FROM media_cache WHERE path=(SELECT source_path FROM clips WHERE clip_id=?)",
            [(clip_id,) for clip_id in clip_ids],
        )
        database.executemany(
            "DELETE FROM clips WHERE clip_id=?", [(clip_id,) for clip_id in clip_ids]
        )
        row = database.execute("SELECT value FROM state WHERE key='session'").fetchone()
        session = json.loads(row[0]) if row else None
        if session:
            previous = session["ids"]
            ids = [clip_id for clip_id in previous if clip_id not in clip_ids]
            current = next(
                (clip_id for clip_id in previous[session["index"] :] if clip_id not in clip_ids),
                ids[-1] if ids else None,
            )
            session = {"ids": ids, "index": ids.index(current)} if ids else None
            database.execute("UPDATE state SET value=? WHERE key='session'", (json.dumps(session),))

    def _invalidate_removed_clips(self, clip_ids):
        clip_ids = set(clip_ids)
        self.invalidated_clip_histories.update(clip_ids)
        self.removed_clip_ids.update(clip_ids)

    def remove_unlinked(self, clip_ids):
        with self.connection() as database:
            database.execute("BEGIN IMMEDIATE")
            unlinked = {
                row[0]
                for row in database.execute(
                    "SELECT clip_id FROM clips WHERE NOT EXISTS "
                    "(SELECT 1 FROM sources WHERE sources.clip_id=clips.clip_id)"
                )
            }
            if not set(clip_ids) <= unlinked:
                raise ValueError(
                    translate(
                        "catalogue",
                        "Some clips are linked to a folder now. Review the selection again.",
                    )
                )
            self._purge_clips(database, clip_ids)
        self._invalidate_removed_clips(clip_ids)
        self.undo_stack.clear()
        self.redo_stack.clear()

    def remove_unavailable(self, clip_ids):
        clip_ids = set(clip_ids)
        if not clip_ids:
            return
        with self.connection() as database:
            database.execute("BEGIN IMMEDIATE")
            rows = database.execute(
                "SELECT clip_id, source_path FROM clips WHERE clip_id IN ("
                + ",".join("?" for _ in clip_ids) + ")",
                tuple(clip_ids),
            ).fetchall()
            if len(rows) != len(clip_ids) or any(
                Path(row["source_path"]).is_file() for row in rows
            ):
                raise ValueError(
                    translate("catalogue", "Clip availability changed. Review the list again.")
                )
            self._purge_clips(database, clip_ids)
        self._invalidate_removed_clips(clip_ids)
        self.undo_stack.clear()
        self.redo_stack.clear()

    def reassociate_unavailable(self, matches, destination):
        destination = Path(normalized(destination))
        if not destination.is_dir():
            raise ValueError(translate("catalogue", "Replacement folder is unavailable"))
        matches = dict(matches)
        if not matches:
            return
        folders = self.folders()
        linked_folder = next(
            (folder for folder in folders if destination.is_relative_to(Path(folder["path"]))),
            None,
        )
        if linked_folder is None and any(
            Path(folder["path"]).is_relative_to(destination) for folder in folders
        ):
            raise ValueError(
                translate("catalogue", "Replacement folder overlaps a registered capture folder")
            )
        with self.connection() as database:
            database.execute("BEGIN IMMEDIATE")
            rows = database.execute(
                "SELECT clip_id, source_path FROM clips WHERE clip_id IN ("
                + ",".join("?" for _ in matches) + ")",
                tuple(matches),
            ).fetchall()
            if len(rows) != len(matches):
                raise ValueError(
                    translate("catalogue", "Clip list changed. Review the matches again.")
                )
            old_paths = {row["clip_id"]: row["source_path"] for row in rows}
            target_paths = [normalized(path) for _old, path, _size in matches.values()]
            if len({path.casefold() for path in target_paths}) != len(target_paths) or any(
                old_paths[clip_id] != old
                or Path(old).is_file()
                or not Path(path).is_file()
                or (size is not None and Path(path).stat().st_size != size)
                or Path(path).parent != destination
                for clip_id, (old, path, size) in matches.items()
            ):
                raise ValueError(
                    translate("catalogue", "Source availability changed. Review the matches again.")
                )
            existing = database.execute("SELECT clip_id, source_path FROM clips").fetchall()
            occupied = {row["source_path"].casefold(): row["clip_id"] for row in existing}
            if any(
                occupied.get(path.casefold()) not in (None, clip_id)
                for clip_id, path in zip(matches, target_paths)
            ):
                raise ValueError(
                    translate(
                        "catalogue", "Replacement files already belong to other catalog clips"
                    )
                )
            if linked_folder is None:
                folder_id = uuid4().hex
                database.execute(
                    "INSERT INTO folders(folder_id,path,enabled,forced_game) VALUES (?,?,1,NULL)",
                    (folder_id, str(destination))
                )
            else:
                folder_id = linked_folder["folder_id"]
            for clip_id, path in zip(matches, target_paths):
                database.execute("DELETE FROM media_cache WHERE path IN (?,?)", (old_paths[clip_id], path))
                database.execute("UPDATE clips SET source_path=? WHERE clip_id=?", (path, clip_id))
                database.execute("DELETE FROM sources WHERE clip_id=?", (clip_id,))
                database.execute("INSERT INTO sources VALUES (?,?)", (folder_id, clip_id))
                database.execute("DELETE FROM deleted_sources WHERE clip_id=?", (clip_id,))

    def remove_folder(self, folder_id, purge=True):
        with self.connection() as database:
            database.execute("BEGIN IMMEDIATE")
            if purge:
                ids = [
                    row[0]
                    for row in database.execute(
                        "SELECT clip_id FROM sources WHERE folder_id=?", (folder_id,)
                    )
                ]
                self._purge_clips(database, ids)
            database.execute("DELETE FROM folders WHERE folder_id=?", (folder_id,))
            dismissed = {row[0] for row in database.execute(
                "DELETE FROM dismissed_problems WHERE folder_id=? RETURNING key", (folder_id,)
            )}
        if purge:
            self._invalidate_removed_clips(ids)
            self.undo_stack.clear()
            self.redo_stack.clear()
        return dismissed

    def migration_plan(self, folder_id, destination, *, database=None):
        if database is None:
            with self.connection() as database:
                return self.migration_plan(folder_id, destination, database=database)
        folders = {folder["folder_id"]: dict(folder) for folder in database.execute("SELECT * FROM folders")}
        if folder_id not in folders:
            raise ValueError(translate("catalogue", "Capture folder no longer exists"))
        old = Path(folders[folder_id]["path"])
        new = Path(normalized(destination))
        if not new.is_dir():
            raise ValueError(translate("catalogue", "Destination capture folder does not exist"))
        if folder_overlaps(new, folders.values(), exclude=folder_id):
            raise ValueError(translate("catalogue", "Capture folders must not overlap"))
        rows = [dict(row) for row in database.execute(
            "SELECT clips.* FROM clips JOIN sources USING(clip_id) WHERE folder_id=?", (folder_id,)
        )]
        updates = [
            (normalized(new / Path(row["source_path"]).relative_to(old)), row["clip_id"])
            for row in rows
        ]
        targets = [path for path, clip_id in updates]
        existing = {Path(clip["source_path"]): clip["clip_id"] for clip in database.execute("SELECT * FROM clips")}
        if len(targets) != len({Path(path) for path in targets}) or any(
            Path(path) in existing and existing[Path(path)] != clip_id for path, clip_id in updates
        ):
            raise ValueError(
                translate("catalogue", "Migration would collide with an existing source identity")
            )
        return str(new), rows, updates

    def migrate(self, folder_id, destination):
        self.update_folder(folder_id, destination=destination)

    def update_folder(self, folder_id, *, mode=None, game=None, games=None, destination=None,
                      mapping=None):
        """Commit assignment and relinking together, preserving scanning and clip identity."""
        if mode is not None:
            mode, game = validate_assignment(mode, game, games)
        with self.connection() as database:
            database.execute("BEGIN IMMEDIATE")
            row = database.execute("SELECT kind FROM folders WHERE folder_id=?", (folder_id,)).fetchone()
            if row is None:
                raise ValueError(translate("catalogue", "Capture folder no longer exists"))
            if row["kind"] not in ("manual", *kinds()):
                raise ValueError(f"Invalid capture folder kind: {row['kind']!r}")
            recorder = recorder_source(row["kind"])
            if recorder and mode is not None and mode != "automatic":
                raise ValueError(translate("catalogue", recorder.locked_note))
            if destination is not None:
                new, rows, updates = self.migration_plan(folder_id, destination, database=database)
                database.executemany(
                    "DELETE FROM media_cache WHERE path=?",
                    [(row["source_path"],) for row in rows] + [(path,) for path, _ in updates],
                )
                database.executemany("UPDATE clips SET source_path=? WHERE clip_id=?", updates)
                database.execute("UPDATE folders SET path=? WHERE folder_id=?", (new, folder_id))
                restored = [
                    (row["clip_id"],) for row in database.execute(
                        "SELECT clip_id, source_path FROM deleted_sources JOIN clips USING(clip_id)"
                    ) if Path(row["source_path"]).is_file()
                ]
                database.executemany("DELETE FROM deleted_sources WHERE clip_id=?", restored)
            if mode is not None:
                database.execute(
                    "UPDATE folders SET assignment_mode=?,forced_game=? WHERE folder_id=?",
                    (mode, game, folder_id),
                )
            if mapping is not None:
                self.save_folder_mapping(folder_id, *mapping, database=database)

    def projects(self):
        return [
            {**row, "output_preferences": json.loads(row["output_preferences"])}
            for row in self.rows("SELECT * FROM projects ORDER BY name COLLATE NOCASE")
        ]

    def save_project(self, name, project_id=None):
        if not name.strip():
            raise ValueError(translate("catalogue", "Project name cannot be empty"))
        project_id = project_id or uuid4().hex
        with self.connection() as database:
            database.execute(
                "INSERT INTO projects(project_id,name) VALUES (?,?) ON CONFLICT(project_id) "
                "DO UPDATE SET name=excluded.name",
                (project_id, name.strip()),
            )
        return project_id

    def delete_project(self, project_id):
        with self.connection() as database:
            database.execute("BEGIN IMMEDIATE")
            affected = {row[0] for row in database.execute(
                "SELECT clip_id FROM members WHERE project_id=?", (project_id,)
            )}
            database.execute("DELETE FROM projects WHERE project_id=?", (project_id,))
            database.execute(
                "DELETE FROM state WHERE key IN ('review_destination','workspace_project') "
                "AND value=?", (json.dumps(project_id),)
            )
        self.membership_revisions[project_id] += 1
        self.invalidated_clip_histories.update(affected)
        self.undo_stack.clear()
        self.redo_stack.clear()

    def update_range(self, clip_id, start, end, *, expected):
        """Save only range columns, without Editing collection side effects."""
        if (start, end) != (None, None) and (
            not isinstance(start, int) or not isinstance(end, int) or not 0 <= start < end
        ):
            raise ValueError(translate("catalogue", "In must be earlier than Out"))
        with self.connection() as database:
            database.execute("BEGIN IMMEDIATE")
            row = database.execute(
                "SELECT in_ms, out_ms FROM clips WHERE clip_id=?", (clip_id,)
            ).fetchone()
            if row is None or tuple(row) != tuple(expected):
                raise ValueError(
                    translate("catalogue", "Saved range changed; range update is stale")
                )
            if tuple(row) == (start, end):
                return False
            database.execute(
                "UPDATE clips SET in_ms=?, out_ms=? WHERE clip_id=?", (start, end, clip_id)
            )
        self.invalidated_clip_histories.add(clip_id)
        for stack in (self.undo_stack, self.redo_stack):
            stack[:] = [operation for operation in stack if operation[0][0]["clip_id"] != clip_id]
        return True

    def batch_membership(self, project_id, clip_ids, include, *, expected=None):
        """Change only the requested pairs, atomically; return exactly the changed IDs.

        expected is an optional boolean membership precondition for history replay.
        """
        ids = tuple(dict.fromkeys(clip_ids))
        with self.connection() as database:
            database.execute("BEGIN IMMEDIATE")
            if not database.execute(
                "SELECT 1 FROM projects WHERE project_id=?", (project_id,)
            ).fetchone():
                raise ValueError(translate("catalogue", "Project no longer exists"))
            existing = {row[0] for row in database.execute("SELECT clip_id FROM clips")}
            if not set(ids) <= existing:
                raise ValueError(
                    translate("catalogue", "Clip selection changed; no memberships were changed")
                )
            members = {
                row[0]
                for row in database.execute(
                    "SELECT clip_id FROM members WHERE project_id=?", (project_id,)
                )
            }
            if expected is not None and any((clip_id in members) != expected for clip_id in ids):
                raise ValueError(
                    translate(
                        "catalogue", "Membership history is stale; no memberships were changed"
                    )
                )
            changed = tuple(clip_id for clip_id in ids if (clip_id in members) != include)
            database.executemany(
                "INSERT INTO members VALUES (?,?)" if include else
                "DELETE FROM members WHERE project_id=? AND clip_id=?",
                [(project_id, clip_id) for clip_id in changed],
            )
        if changed:
            self.membership_revisions[project_id] += 1
            affected = set(changed)
            self.invalidated_clip_histories.update(affected)
            for stack in (self.undo_stack, self.redo_stack):
                stack[:] = [operation for operation in stack
                            if operation[0][0]["clip_id"] not in affected]
        return changed

    def enqueue_project_export(self, project_id, job_id, manifest, preferences, *, expected_clips):
        """Commit a prepared job and preferences only if its input snapshot is still current."""
        with self.connection() as database:
            database.execute("BEGIN IMMEDIATE")
            rows = database.execute(
                "SELECT clips.* FROM clips JOIN members USING(clip_id) WHERE project_id=?",
                (project_id,),
            ).fetchall()
            current = {row["clip_id"]: {**dict(row), "metadata": json.loads(row["metadata"])}
                       for row in rows}
            if current != {clip["clip_id"]: clip for clip in expected_clips}:
                raise ValueError(
                    translate(
                        "catalogue", "Project changed during export preparation; review setup again"
                    )
                )
            if not manifest.get("items") and not manifest.get("validation_errors"):
                raise ValueError(translate("catalogue", "No exportable clips"))
            updated = database.execute(
                "UPDATE projects SET output_preferences=? WHERE project_id=?",
                (json.dumps(preferences), project_id),
            )
            if not updated.rowcount:
                raise ValueError(translate("catalogue", "Project no longer exists"))
            database.execute(
                "INSERT INTO export_jobs VALUES (?,?,?,?)",
                (job_id, json.dumps(manifest), "Queued", now()),
            )

    def member_ids(self, project_id):
        return {
            row["clip_id"]
            for row in self.rows("SELECT clip_id FROM members WHERE project_id=?", (project_id,))
        }

    def memberships(self, clip_id):
        return [
            row["project_id"]
            for row in self.rows("SELECT project_id FROM members WHERE clip_id=?", (clip_id,))
        ]

    def _snapshot(self, clip_id):
        return self.clip(clip_id), sorted(self.memberships(clip_id))

    def snapshot(self, clip_id):
        return deepcopy(self._snapshot(clip_id))

    def draft_snapshot(
        self, snapshot, patch, *, editing=False, replace_metadata=False, membership=None,
        auto_add_destination=None,
    ):
        before = deepcopy(snapshot)
        after = deepcopy(snapshot)
        clip, memberships = after
        allowed = {
            "game",
            "triage",
            "rating",
            "tag",
            "mainline",
            "description",
            "metadata",
            "in_ms",
            "out_ms",
        }
        if set(patch) - allowed:
            raise ValueError(translate("catalogue", "Unsupported metadata field"))
        for key, value in patch.items():
            if key == "metadata" and not replace_metadata:
                clip[key].update(value)
            else:
                clip[key] = value
        if clip["triage"] not in {None, "keep", "discard"}:
            raise ValueError(translate("catalogue", "Invalid triage"))
        if clip["rating"] is not None and (
            type(clip["rating"]) is not int or clip["rating"] not in range(1, 6)
        ):
            raise ValueError(translate("catalogue", "Rating must be 1 through 5"))
        start, end = clip["in_ms"], clip["out_ms"]
        if not (start is None and end is None) and not (
            isinstance(start, int) and isinstance(end, int) and 0 <= start < end
        ):
            raise ValueError(translate("catalogue", "In/Out range must have 0 <= In < Out"))
        if (
            editing and clip["triage"] == "keep" and before[0]["triage"] != "keep"
            and auto_add_destination
        ):
            if auto_add_destination not in memberships:
                memberships.append(auto_add_destination)
        if membership:
            project_id, include = membership
            if include and project_id not in memberships:
                memberships.append(project_id)
            if not include and project_id in memberships:
                memberships.remove(project_id)
        memberships.sort()
        return after

    def _restore(self, snapshot):
        clip, memberships = snapshot
        previous_memberships = set(self.memberships(clip["clip_id"]))
        fields = [
            "game",
            "triage",
            "rating",
            "tag",
            "mainline",
            "description",
            "metadata",
            "in_ms",
            "out_ms",
        ]
        values = [json.dumps(clip[key]) if key == "metadata" else clip[key] for key in fields]
        with self.connection() as database:
            database.execute(
                "UPDATE clips SET "
                + ",".join(f"{key}=?" for key in fields)
                + ",catalogue_modified_at=? WHERE clip_id=?",
                [*values, now(), clip["clip_id"]],
            )
            database.execute("DELETE FROM members WHERE clip_id=?", (clip["clip_id"],))
            database.executemany(
                "INSERT INTO members VALUES (?,?)",
                [(project_id, clip["clip_id"]) for project_id in memberships],
            )
        for project_id in previous_memberships.symmetric_difference(memberships):
            self.membership_revisions[project_id] += 1

    def commit_snapshot(self, baseline, draft):
        if baseline == draft:
            return False
        clip_id = baseline[0]["clip_id"]
        if draft[0]["clip_id"] != clip_id:
            raise ValueError(translate("catalogue", "Atomic edit snapshot does not match the clip"))
        current = self._snapshot(clip_id)
        current[1].sort()
        expected = deepcopy(baseline)
        expected[1].sort()
        if current != expected:
            raise ValueError(
                translate(
                    "catalogue",
                    "Clip or project membership changed outside Editing. Review the newer catalog state before saving.",
                )
            )
        fields = [
            "game", "triage", "rating", "tag", "mainline", "description",
            "metadata", "in_ms", "out_ms",
        ]
        clip, memberships = draft
        values = [json.dumps(clip[key]) if key == "metadata" else clip[key] for key in fields]
        with self.connection() as database:
            database.execute("BEGIN IMMEDIATE")
            persisted = database.execute("SELECT * FROM clips WHERE clip_id=?", (clip_id,)).fetchone()
            if persisted is None:
                raise ValueError(translate("catalogue", "Clip no longer exists"))
            persisted_clip = dict(persisted)
            persisted_clip["metadata"] = json.loads(persisted_clip["metadata"])
            persisted_memberships = sorted(
                row[0] for row in database.execute(
                    "SELECT project_id FROM members WHERE clip_id=?", (clip_id,)
                )
            )
            if (persisted_clip, persisted_memberships) != expected:
                raise ValueError(
                    translate(
                        "catalogue",
                        "Clip or project membership changed outside Editing. Review the newer catalog state before saving.",
                    )
                )
            project_ids = {
                row[0] for row in database.execute("SELECT project_id FROM projects")
            }
            if not set(memberships) <= project_ids:
                raise ValueError(
                    translate(
                        "catalogue",
                        "A staged project no longer exists. Review project membership before saving.",
                    )
                )
            database.execute(
                "UPDATE clips SET " + ",".join(f"{key}=?" for key in fields)
                + ",catalogue_modified_at=? WHERE clip_id=?",
                [*values, now(), clip_id],
            )
            database.execute("DELETE FROM members WHERE clip_id=?", (clip_id,))
            database.executemany(
                "INSERT INTO members VALUES (?,?)",
                [(project_id, clip_id) for project_id in memberships],
            )
        after = self._snapshot(clip_id)
        for project_id in set(baseline[1]).symmetric_difference(after[1]):
            self.membership_revisions[project_id] += 1
        self.undo_stack.append((deepcopy(baseline), after))
        self.redo_stack.clear()
        return True

    def patch(self, clip_id, patch, editing=False, replace_metadata=False, membership=None,
              *, auto_add_destination=None):
        before = self._snapshot(clip_id)
        after = self.draft_snapshot(
            before, patch, editing=editing, replace_metadata=replace_metadata,
            membership=membership, auto_add_destination=auto_add_destination,
        )
        if before == after:
            return
        self._restore(after)
        self.undo_stack.append((before, after))
        self.redo_stack.clear()

    def undo(self, redo=False):
        source, destination = (
            (self.redo_stack, self.undo_stack) if redo else (self.undo_stack, self.redo_stack)
        )
        if source:
            operation = source[-1]
            self._restore(operation[1 if redo else 0])
            destination.append(source.pop())

    def create_session(self, ids, replace=False):
        if self.state("session") and not replace:
            raise ValueError(
                translate("catalogue", "End or explicitly replace the existing review")
            )
        existing = {clip["clip_id"] for clip in self.clips()}
        if not ids or len(ids) != len(set(ids)) or any(clip_id not in existing for clip_id in ids):
            raise ValueError(
                translate("catalogue", "A review requires at least one existing clip and no duplicates")
            )
        if self.session_excluded_ids().intersection(ids):
            raise ValueError(
                translate(
                    "catalogue", "Clips from disabled capture folders cannot be added to a review"
                )
            )
        clips = {clip["clip_id"]: clip for clip in self.clips()}
        if any(clips[clip_id]["triage"] is not None for clip_id in ids):
            raise ValueError(translate("catalogue", "Only pending clips can be added to a review"))
        self.set_state("session", {"ids": ids, "index": 0})

    def remove_from_session(self, clip_id):
        session = self.state("session")
        if not session or clip_id not in session["ids"]:
            raise ValueError(translate("catalogue", "Clip is not in the current review"))
        previous = session["ids"]
        ids = [candidate for candidate in previous if candidate != clip_id]
        current = next(
            (candidate for candidate in previous[session["index"] :] if candidate != clip_id),
            ids[-1] if ids else None,
        )
        updated = {"ids": ids, "index": ids.index(current)} if ids else None
        self.set_state("session", updated)
        return updated

    def navigate(self, index):
        session = self.state("session")
        if not session:
            return
        session["index"] = max(0, min(index, len(session["ids"]) - 1))
        self.set_state("session", session)
