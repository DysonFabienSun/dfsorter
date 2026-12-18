import os
from dataclasses import dataclass, field
from pathlib import Path

from .nvidia_profiles import profile_key


def rule_key(relative_path):
    return os.path.normcase(str(relative_path).replace("/", "\\"))


def relative_folder(folder, root):
    return str(folder.relative_to(root)).replace("/", "\\")


def recorder_folder_label(parent, root, source):
    parts = parent.relative_to(root).parts
    return parts[0] if parts and parts[0].casefold() not in source.no_game_folders else None


def folder_decision(parent, root, registry, rules, profiles=None, *, source=None):
    immediate_parent = parent
    if source and recorder_folder_label(parent, root, source) is None:
        if parent != root or not (
            source.allow_root_profile and profiles and profile_key(parent.name) in profiles
        ):
            return parent, None, None
    while parent.is_relative_to(root):
        if source and parent == root and not source.allow_root_profile:
            break
        if rules:
            key = rule_key(parent.relative_to(root))
            if key in rules:
                return parent, rules[key], None
        game = registry.resolve(parent.name)
        if game is not None:
            return parent, game, None
        if parent == immediate_parent and profiles and (name := profiles.get(profile_key(parent.name))) is not None:
            return parent, name, parent.name
        if parent == root:
            break
        parent = parent.parent
    return immediate_parent, None, None


def effective_game(path, root, registry, rules, profiles=None):
    return folder_decision(Path(path).parent, Path(root), registry, rules, profiles)[1]


@dataclass
class GameFolderRow:
    folder: Path
    relative_path: str
    game: str | None
    items: list[dict] = field(default_factory=list)


def game_folder_rows(found, root, registry, rules, profiles=None):
    root = Path(root)
    rows = {}
    for item in found:
        parent = Path(item.get("path") or item["source_path"]).parent
        if not parent.is_relative_to(root):
            continue
        folder, game, _ = folder_decision(parent, root, registry, rules, profiles)
        relative = relative_folder(folder, root)
        key = rule_key(relative)
        if key not in rows:
            rows[key] = GameFolderRow(folder, relative, game)
        rows[key].items.append(item)
    return sorted(rows.values(), key=lambda row: (row.game is not None, row.relative_path.casefold()))
