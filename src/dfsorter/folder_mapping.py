import os
from dataclasses import dataclass, field
from pathlib import Path


def rule_key(relative_path):
    return os.path.normcase(str(relative_path).replace("/", "\\"))


def relative_folder(folder, root):
    return str(folder.relative_to(root)).replace("/", "\\")


def _decision(parent, root, registry, rules):
    immediate_parent = parent
    while parent.is_relative_to(root):
        if rules:
            key = rule_key(parent.relative_to(root))
            if key in rules:
                return parent, rules[key]
        game = registry.resolve(parent.name)
        if game is not None:
            return parent, game
        if parent == root:
            break
        parent = parent.parent
    return immediate_parent, None


def effective_game(path, root, registry, rules):
    return _decision(Path(path).parent, Path(root), registry, rules)[1]


@dataclass
class GameFolderRow:
    folder: Path
    relative_path: str
    game: str | None
    items: list[dict] = field(default_factory=list)


def game_folder_rows(found, root, registry, rules):
    root = Path(root)
    rows = {}
    for item in found:
        parent = Path(item.get("path") or item["source_path"]).parent
        if not parent.is_relative_to(root):
            continue
        folder, game = _decision(parent, root, registry, rules)
        relative = relative_folder(folder, root)
        key = rule_key(relative)
        if key not in rows:
            rows[key] = GameFolderRow(folder, relative, game)
        rows[key].items.append(item)
    return sorted(rows.values(), key=lambda row: (row.game is not None, row.relative_path.casefold()))
