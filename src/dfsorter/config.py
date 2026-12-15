import re
from dataclasses import dataclass
from dataclasses import field as dataclass_field
from pathlib import Path

import yaml
from PySide6.QtCore import QT_TRANSLATE_NOOP

from .game_identity import GAME_CODE_MAX_LENGTH as GAME_CODE_MAX_LENGTH
from .game_identity import GAME_CODE_PATTERN, normalize_label, slug
from .i18n import LocalizedValueError

GLOBAL_FIELDS = {
    "rating", "game", "triage", "mainline", "description", "tag", "clip_id",
    "source_path", "in_ms", "out_ms", "catalogue_modified_at",
}

def _game_key(value: str) -> str:
    return normalize_label(value).casefold()


@dataclass
class Game:
    name: str
    code: str
    fields: dict
    display_order: list[str]
    suggested_fields: list[str]
    values: dict[str, tuple[str, str]]
    prefixes: dict[str, str]
    links: dict[str, dict[str, dict[str, object]]]
    command_example: str = ""
    field_order: list[str] = dataclass_field(default_factory=list)
    review_fields: list[str] = dataclass_field(default_factory=list)
    game_id: str = ""
    source: str = "config"
    nvidia_cms_id: str | None = None


class Registry:
    def __init__(self, directory: Path, replacements: dict[str, object] | None = None,
                 *, learned=(), overlays=()):
        self.directory = directory
        self.games: dict[str, Game] = {}
        self.aliases: dict[str, str] = {}
        self.errors: list[str] = []
        self.source_errors: list[str] = []
        self.has_file_errors = False
        self.folds: list[tuple[str, str]] = []
        paths = {path.name: path for path in directory.glob("*.yaml")}
        if replacements:
            paths.update({name: directory / name for name in replacements})
        if not paths:
            error = LocalizedValueError(
                "config", QT_TRANSLATE_NOOP("config", "No game YAML files found in {directory}"),
                directory=directory,
            )
            self.errors.append(str(error))
            self.source_errors.append(error.source_message)
        for name, path in sorted(paths.items()):
            try:
                raw = replacements[name] if replacements and name in replacements else yaml.safe_load(
                    path.read_text(encoding="utf-8")
                )
                self._load(raw)
            except (
                OSError,
                ValueError,
                TypeError,
                KeyError,
                AttributeError,
                yaml.YAMLError,
            ) as error:
                self.has_file_errors = True
                self.errors.append(f"{path.name}: {error}")
                source = error.source_message if isinstance(error, LocalizedValueError) else str(error)
                self.source_errors.append(f"{path.name}: {source}")
        self._add_learned(learned, overlays)

    def _add_learned(self, learned, overlays):
        configured = {game.game_id: game.name for game in self.games.values()}
        for overlay in overlays:
            name = configured.get(overlay["game_id"])
            if name is not None:
                self.games[name].nvidia_cms_id = overlay["nvidia_cms_id"]
                for alias in overlay["aliases"]:
                    self.aliases.setdefault(_game_key(alias), name)
        config_aliases = self.aliases.copy()
        for row in learned:
            name, game_id = row["name"], row["game_id"]
            labels = [name, *row["aliases"]]
            match = configured.get(game_id) or next(
                (config_aliases[_game_key(label)] for label in labels
                 if _game_key(label) in config_aliases),
                None,
            )
            if match:
                self.folds.append((game_id, match))
                self.games[match].nvidia_cms_id = (
                    self.games[match].nvidia_cms_id or row["nvidia_cms_id"]
                )
            else:
                match = name
                self.games[name] = Game(
                    name, row["code"], {}, ["mainline"], [], {}, {}, {},
                    field_order=["mainline", "rating", "tag"],
                    review_fields=["mainline", "rating", "tag"],
                    game_id=game_id, source=row["source"], nvidia_cms_id=row["nvidia_cms_id"],
                )
            for label in labels:
                self.aliases.setdefault(_game_key(label), match)

    def _load(self, raw):
        name, code = raw["name"], raw["code"]
        if not isinstance(name, str) or not name.strip() or not re.fullmatch(GAME_CODE_PATTERN, code):
            raise LocalizedValueError("config", QT_TRANSLATE_NOOP("config", 'Expected a game name and a display code of 2–6 uppercase letters or digits'))
        fields = raw["fields"]
        reserved = GLOBAL_FIELDS
        if not isinstance(fields, dict) or reserved.intersection(fields):
            raise LocalizedValueError("config", QT_TRANSLATE_NOOP("config", 'Fields must be a mapping without global clip field names'))
        values, prefixes, links = {}, {}, {}
        for key, definition in fields.items():
            if not re.fullmatch(r"[a-z][a-z0-9_]*", key):
                raise LocalizedValueError("config", QT_TRANSLATE_NOOP("config", 'Invalid field key: {key}'), key=key)
            if not isinstance(definition, dict):
                raise LocalizedValueError("config", QT_TRANSLATE_NOOP("config", '{key}: field definition must be a mapping'), key=key)
            if key in {"kill", "clutch"}:
                if definition.get("multiple"):
                    raise LocalizedValueError("config", QT_TRANSLATE_NOOP("config", '{key}: reserved fields are scalar'), key=key)
                continue
            if definition.get("type") not in {"enum", "freeform"}:
                raise LocalizedValueError("config", QT_TRANSLATE_NOOP("config", '{key}: expected enum or freeform type'), key=key)
            if not isinstance(definition.get("multiple", False), bool):
                raise LocalizedValueError("config", QT_TRANSLATE_NOOP("config", '{key}: multiple must be boolean'), key=key)
            for prefix in [key, *definition.get("prefixes", [])]:
                folded = prefix.casefold()
                if not re.fullmatch(r"[a-z][a-z0-9_]*", folded) or folded in reserved | {
                    "kill",
                    "clutch",
                }:
                    raise LocalizedValueError("config", QT_TRANSLATE_NOOP("config", 'Invalid or reserved prefix: {prefix}'), prefix=prefix)
                if folded in prefixes:
                    raise LocalizedValueError("config", QT_TRANSLATE_NOOP("config", 'Duplicate prefix: {prefix}'), prefix=prefix)
                prefixes[folded] = key
            canonical = definition.get("values", [])
            if definition["type"] == "enum" and not canonical:
                raise LocalizedValueError("config", QT_TRANSLATE_NOOP("config", '{key}: enum needs values'), key=key)
            for alias, value in [
                *((value, value) for value in canonical),
                *definition.get("aliases", {}).items(),
            ]:
                if value not in canonical:
                    raise LocalizedValueError("config", QT_TRANSLATE_NOOP("config", '{alias}: unknown canonical value {value}'), alias=alias, value=value)
                folded = alias.casefold()
                target = (key, value)
                if folded in values:
                    raise LocalizedValueError("config", QT_TRANSLATE_NOOP("config", 'Duplicate value or alias: {alias}'), alias=alias)
                if re.fullmatch(r"(\d+k|1v\d+|r[1-6])", folded):
                    raise LocalizedValueError("config", QT_TRANSLATE_NOOP("config", 'Alias conflicts with reserved token: {alias}'), alias=alias)
                values[folded] = target
            field_links = definition.get("links", {})
            if not isinstance(field_links, dict):
                raise LocalizedValueError("config", QT_TRANSLATE_NOOP("config", '{key}: links must be a mapping'), key=key)
            links[key] = field_links
        reserved_names = {*fields, *prefixes, *GLOBAL_FIELDS, "kill", "clutch"}
        for token, (field, _value) in values.items():
            if token in reserved_names:
                raise LocalizedValueError("config", QT_TRANSLATE_NOOP("config", "{field}: value or alias '{token}' conflicts with a field name or prefix"), field=field, token=token)
        order = raw["display_order"]
        suggested = raw.get("suggested_fields", raw.get("required_for_export", []))
        if not isinstance(order, list) or not isinstance(suggested, list):
            raise LocalizedValueError("config", QT_TRANSLATE_NOOP("config", 'display_order and suggested_fields must be lists'))
        if len(order) != len(set(order)) or any(key not in {*fields, "mainline"} for key in order):
            raise LocalizedValueError("config", QT_TRANSLATE_NOOP("config", 'Invalid display_order'))
        if any(key not in fields for key in suggested):
            raise LocalizedValueError("config", QT_TRANSLATE_NOOP("config", 'Unknown suggested_fields field'))
        presentation_keys = [*fields, "mainline", "rating", "tag"]
        field_order = raw.get("field_order", list(dict.fromkeys([*order, *presentation_keys])))
        review_fields = raw.get("review_fields", field_order)
        for label, entries in (("field_order", field_order), ("review_fields", review_fields)):
            if (not isinstance(entries, list) or any(not isinstance(key, str) for key in entries)
                    or len(entries) != len(set(entries))
                    or any(key not in presentation_keys for key in entries)):
                raise LocalizedValueError("config", QT_TRANSLATE_NOOP("config", 'Invalid {label}'), label=label)
        if set(field_order) != set(presentation_keys):
            raise LocalizedValueError("config", QT_TRANSLATE_NOOP("config", 'field_order must include every field and mainline, rating, tag'))
        if not set(suggested).issubset(review_fields):
            raise LocalizedValueError("config", QT_TRANSLATE_NOOP("config", 'Suggested fields must be visible in review_fields'))
        if "field_order" in raw:
            order = [key for key in field_order if key in order]
        review_fields = [key for key in field_order if key in review_fields]
        normalized_links = {}
        for source_key, field_links in links.items():
            source_definition = fields[source_key]
            normalized_links[source_key] = {}
            for source_value, targets in field_links.items():
                if not isinstance(source_value, (str, int)) or not isinstance(targets, dict) or not targets:
                    raise LocalizedValueError("config", QT_TRANSLATE_NOOP("config", '{source_key}: link entries need a source value and targets'), source_key=source_key)
                if source_definition.get("type") == "enum" and source_value not in source_definition["values"]:
                    raise LocalizedValueError("config", QT_TRANSLATE_NOOP("config", '{source_key}: unknown link source value {source_value}'), source_key=source_key, source_value=source_value)
                normalized_targets = {}
                for target_key, target_value in targets.items():
                    if target_key not in fields:
                        raise LocalizedValueError("config", QT_TRANSLATE_NOOP("config", '{source_key}: unknown link target field {target_key}'), source_key=source_key, target_key=target_key)
                    target_definition = fields[target_key]
                    multiple = target_definition.get("multiple", False)
                    target_values = target_value if isinstance(target_value, list) else [target_value]
                    if multiple != isinstance(target_value, list):
                        expected = (
                            QT_TRANSLATE_NOOP("config", "{source_key}: {target_key} link target must be a list")
                            if multiple else
                            QT_TRANSLATE_NOOP("config", "{source_key}: {target_key} link target must be a scalar")
                        )
                        raise LocalizedValueError("config", expected, source_key=source_key, target_key=target_key)
                    if target_definition.get("type") == "enum" and any(
                        value not in target_definition["values"] for value in target_values
                    ):
                        raise LocalizedValueError("config", QT_TRANSLATE_NOOP("config", '{source_key}: unknown {target_key} link value'), source_key=source_key, target_key=target_key)
                    if target_key in {"kill", "clutch"} and (
                        type(target_value) is not int or target_value < (0 if target_key == "kill" else 1)
                    ):
                        raise LocalizedValueError("config", QT_TRANSLATE_NOOP("config", '{source_key}: invalid {target_key} link value'), source_key=source_key, target_key=target_key)
                    normalized_targets[target_key] = target_value
                normalized_links[source_key][str(source_value).casefold()] = normalized_targets
        graph = {
            source: {target for targets in field_links.values() for target in targets}
            for source, field_links in normalized_links.items()
        }
        visiting, visited = set(), set()

        def check_cycle(field):
            if field in visiting:
                raise LocalizedValueError("config", QT_TRANSLATE_NOOP("config", 'Field links must not contain cycles'))
            if field in visited:
                return
            visiting.add(field)
            for target in graph.get(field, set()):
                check_cycle(target)
            visiting.remove(field)
            visited.add(field)

        for field in graph:
            check_cycle(field)
        aliases = [_game_key(alias) for alias in [name, *raw.get("aliases", [])]]
        if name in self.games or any(game.code == code for game in self.games.values()):
            raise LocalizedValueError("config", QT_TRANSLATE_NOOP("config", 'Duplicate game name or display code'))
        game_id = slug(name)
        if any(alias in self.aliases for alias in aliases):
            raise LocalizedValueError("config", QT_TRANSLATE_NOOP("config", 'Game alias already used by another game'))
        if any(game.game_id == game_id for game in self.games.values()):
            raise LocalizedValueError("config", QT_TRANSLATE_NOOP("config", 'Duplicate game ID'))
        command_example = raw.get("command_example", "")
        if not isinstance(command_example, str):
            raise LocalizedValueError("config", QT_TRANSLATE_NOOP("config", 'command_example must be text'))
        self.games[name] = Game(
            name, code, fields, order, suggested, values, prefixes, normalized_links, command_example,
            field_order, review_fields, game_id,
        )
        for alias in aliases:
            self.aliases[alias] = name

    def resolve(self, value: str) -> str | None:
        return self.aliases.get(_game_key(value))

    def game(self, name: str | None) -> Game | None:
        return (self.games.get(name) or self.games.get(self.resolve(name))) if name else None


def has_review_metadata(clip: dict, game: Game) -> bool:
    def populated(value):
        if isinstance(value, str):
            return bool(value.strip())
        if isinstance(value, list):
            return any(populated(item) for item in value)
        return value is not None

    return bool((clip.get("mainline") or "").strip()) or any(
        populated(value)
        for key, value in clip.get("metadata", {}).items()
        if key in game.fields
    )


def source_fallback(clip: dict, game: Game | None, *, include_suffix: bool = False) -> str:
    path = Path(clip["source_path"])
    fallback = path.name if include_suffix else path.stem
    if not game:
        return fallback
    for leading in (game.name, game.code):
        leading_pattern = r"\s+".join(re.escape(word) for word in leading.split())
        match = re.match(
            rf"\s*{leading_pattern}(?=$|[\s._-])[\s._-]*", fallback, re.IGNORECASE
        )
        if match and match.end() < len(fallback):
            return fallback[match.end() :]
    return fallback


def title(
    clip: dict,
    registry: Registry,
    selected: list[str] | None = None,
    prefix: bool = True,
    rich: bool = False,
    mainline_separator: str = " ",
    *,
    lowercase: bool = True,
    prefix_separator: str = "_",
    rich_styles: dict[str, str] | None = None,
    underline_first_mainline_word: bool = False,
    text_spans: list | None = None,
) -> str:
    import html

    def styled(text, role):
        if rich and rich_styles:
            return f'<span style="{rich_styles[role]}">{text}</span>'
        return text

    game = registry.game(clip.get("game"))
    order = game.display_order if game else ["mainline"]
    parts = []
    previous_key = None
    for key in order:
        if selected is not None and key not in selected:
            continue
        value = clip.get("mainline") if key == "mainline" else clip["metadata"].get(key)
        if value is None or value == "" or value == []:
            continue
        if key == "kill":
            value = f"{value}K"
        elif key == "clutch":
            value = f"1v{value}"
        elif isinstance(value, list):
            value = " ".join(value)
        if parts:
            separator = mainline_separator if "mainline" in (previous_key, key) else " "
            parts.append(styled(html.escape(separator) if rich else separator, "separator"))
        value = str(value).lower() if lowercase else str(value)
        if rich:
            escaped = html.escape(value)
            if key == "mainline" and underline_first_mainline_word:
                escaped = re.sub(r"^(\s*)(\S+)", r"\1<u>\2</u>", escaped)
            if rich_styles:
                parts.append(styled(escaped, "mainline" if key == "mainline" else "metadata"))
            else:
                parts.append(f"<b>{escaped}</b>" if key == "mainline" else escaped)
        else:
            if text_spans is not None:
                start = sum(len(part) for part in parts) + (len(game.code) + 1 if game and prefix else 0)
                text_spans.append((key, start, len(value)))
            parts.append(value)
        previous_key = key
    fallback = source_fallback(clip, game if prefix else None)
    result = "".join(parts) or (html.escape(fallback) if rich else fallback)
    if game and prefix:
        game_prefix = game.code + prefix_separator
        return styled(html.escape(game_prefix) if rich else game_prefix, "prefix") + result
    return result
