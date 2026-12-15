import re
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import QT_TRANSLATE_NOOP, QCoreApplication

from .config import Registry, title
from .i18n import LocalizedValueError

translate = QCoreApplication.translate


@dataclass
class Token:
    value: str
    quoted: bool = False
    start: int = 0
    end: int = 0


@dataclass
class FreeformValue:
    field: str
    value: str
    start: int
    end: int


@dataclass
class ParsedCommand:
    patch: dict
    inferred: list[tuple[str, object]]
    freeform_values: list[FreeformValue] = field(default_factory=list)


def segments(text: str, *, literal_quotes=False) -> list[str]:
    result, start, quote = [], 0, None
    index = 0
    while index < len(text):
        character = text[index]
        if character in {'"', "'"}:
            if quote == character:
                quote = None
            elif quote is None and (
                index == 0 or text[index - 1].isspace() or text[index - 1] == ":"
            ):
                quote = character
        if quote is None and text[index : index + 2] == "--":
            result.append(text[start:index])
            start = index + 2
            index += 1
        index += 1
    if quote and not literal_quotes:
        raise LocalizedValueError("parsing", QT_TRANSLATE_NOOP("parsing", 'Unclosed quotation mark'))
    result.append(text[start:])
    if len(result) > 3:
        raise LocalizedValueError("parsing", QT_TRANSLATE_NOOP("parsing", 'At most two unquoted -- separators are allowed'))
    return result


def tokenize(text: str) -> list[Token]:
    result = []
    index = 0
    while index < len(text):
        if text[index].isspace():
            index += 1
            continue
        start = index
        value, quote, quoted = "", None, False
        while index < len(text):
            character = text[index]
            if quote:
                if character == quote:
                    quote = None
                else:
                    value += character
            elif character in {'"', "'"} and (index == start or text[index - 1] == ":"):
                quote, quoted = character, True
            elif character.isspace():
                break
            else:
                value += character
            index += 1
        if quote:
            raise LocalizedValueError("parsing", QT_TRANSLATE_NOOP("parsing", 'Unclosed quotation mark'))
        result.append(Token(value, quoted, start, index))
    return result


def parse_command_details(
    text: str,
    game_name: str | None,
    registry: Registry,
    existing_metadata: dict | None = None,
) -> ParsedCommand:
    game = registry.game(game_name)
    if game is None or not game.fields:
        stripped = text.strip()
        if not stripped:
            return ParsedCommand({}, [])
        parts = segments(stripped, literal_quotes=not stripped.startswith("--"))
        if not stripped.startswith("--"):
            if len(parts) > 1:
                raise LocalizedValueError("parsing", QT_TRANSLATE_NOOP("parsing", 'Descriptions require -- mainline -- description, with nothing before the first --'))
            return ParsedCommand({"mainline": stripped}, [])
        patch = {"mainline": parts[1].strip()}
        if len(parts) > 2:
            patch["description"] = parts[2].strip()
        return ParsedCommand(patch, [])
    parts = segments(text)
    patch, metadata = {}, {}
    freeform_values = []
    if len(parts) > 1:
        patch["mainline"] = parts[1].strip()
    if len(parts) > 2:
        patch["description"] = parts[2].strip()
    game = registry.game(game_name)
    tokens = tokenize(parts[0])

    def assign(key, value):
        if key in {"rating", "tag"}:
            target = patch
            multiple = False
        else:
            target = metadata
            multiple = game.fields[key].get("multiple", False)
        if multiple:
            current = target.setdefault(key, [])
            if str(value).casefold() not in [str(item).casefold() for item in current]:
                current.append(value)
        elif key in target and target[key] != value:
            raise LocalizedValueError("parsing", QT_TRANSLATE_NOOP("parsing", 'Conflicting values for {key}'), key=key)
        else:
            target[key] = value

    def recognized(token):
        lowered = token.value.casefold()
        if token.quoted and ":" not in lowered:
            return False
        return bool(
            re.fullmatch(r"(\d+k|1v\d+|r[1-6])", lowered)
            or lowered.startswith("tag:")
            or lowered.startswith("[")
            or (game and lowered.split(":", 1)[0] in game.prefixes and ":" in lowered)
        )

    def resolve_phrase(start, end):
        raw = parts[0][tokens[start].start : tokens[end].end].strip().casefold()
        resolved = game.values.get(raw)
        if resolved and game.fields[resolved[0]]["type"] == "freeform":
            return resolved
        phrase = " ".join(item.value for item in tokens[start : end + 1]).casefold()
        return game.values.get(phrase)

    def named_value_boundary(start):
        if tokens[start].quoted:
            resolved = game.values.get(tokens[start].value.strip().casefold())
            return bool(resolved and game.fields[resolved[0]]["type"] == "freeform")
        for end in range(start, len(tokens)):
            if any(item.quoted for item in tokens[start : end + 1]):
                break
            resolved = resolve_phrase(start, end)
            if resolved:
                return True
        return False

    index = 0
    while index < len(tokens):
        token = tokens[index].value.strip()
        folded = token.casefold()
        if folded.startswith("tag:"):
            value = token.split(":", 1)[1].strip()
            if not value and not tokens[index].quoted:
                raise LocalizedValueError("parsing", QT_TRANSLATE_NOOP("parsing", 'tag needs a value; use tag:"" to clear'))
            assign("tag", value or None)
        elif token.startswith("[") or token.endswith("]"):
            if not re.fullmatch(r"\[[^\[\]\s]+\]", token):
                raise LocalizedValueError("parsing", QT_TRANSLATE_NOOP("parsing", 'Bracketed tags need one non-empty word without spaces'))
            assign("tag", token[1:-1])
        elif re.fullmatch(r"r[1-6]", folded):
            rating = int(folded[1:])
            if rating not in range(1, 6):
                raise LocalizedValueError("parsing", QT_TRANSLATE_NOOP("parsing", 'Rating must be R1 through R5'))
            assign("rating", rating)
        elif not game:
            raise LocalizedValueError("parsing", QT_TRANSLATE_NOOP("parsing", 'Assign a configured game before entering structured metadata'))
        elif re.fullmatch(r"\d+k", folded):
            if "kill" not in game.fields:
                raise LocalizedValueError("parsing", QT_TRANSLATE_NOOP("parsing", 'This game has no kill field'))
            assign("kill", int(folded[:-1]))
        elif re.fullmatch(r"1v\d+", folded):
            if "clutch" not in game.fields:
                raise LocalizedValueError("parsing", QT_TRANSLATE_NOOP("parsing", 'This game has no clutch field'))
            assign("clutch", int(folded[2:]))
        elif ":" in token:
            prefix, value = token.split(":", 1)
            key = game.prefixes.get(prefix.casefold())
            if key is None:
                raise LocalizedValueError("parsing", QT_TRANSLATE_NOOP("parsing", 'Unknown field prefix: {prefix}'), prefix=prefix)
            definition = game.fields[key]
            start = tokens[index].start
            if definition["type"] == "freeform":
                while (
                    index + 1 < len(tokens)
                    and not recognized(tokens[index + 1])
                    and not named_value_boundary(index + 1)
                ):
                    gap = parts[0][tokens[index].end : tokens[index + 1].start]
                    index += 1
                    value += gap + tokens[index].value
            else:
                consumed = index
                candidate = value.strip()
                resolved = game.values.get(candidate.casefold())
                for end in range(index + 1, len(tokens)):
                    candidate += " " + tokens[end].value
                    possible = game.values.get(candidate.casefold())
                    if possible and possible[0] == key:
                        resolved = possible
                        consumed = end
                if not resolved or resolved[0] != key:
                    raise LocalizedValueError("parsing", QT_TRANSLATE_NOOP("parsing", 'Unknown {key}: {value}'), key=key, value=value)
                value = resolved[1]
                index = consumed
            value = value.strip()
            if not value:
                raise LocalizedValueError("parsing", QT_TRANSLATE_NOOP("parsing", '{key} needs a value'), key=key)
            assign(key, value)
            if definition["type"] == "freeform":
                freeform_values.append(FreeformValue(key, value, start, tokens[index].end))
        else:
            resolved = game.values.get(folded)
            consumed = index
            for end in range(index + 1, len(tokens)):
                possible = resolve_phrase(index, end)
                if possible:
                    resolved = possible
                    consumed = end
            if resolved is None:
                raise LocalizedValueError("parsing", QT_TRANSLATE_NOOP("parsing", 'Unknown metadata: {token}'), token=token)
            assign(*resolved)
            index = consumed
        index += 1
    if metadata:
        patch["metadata"] = metadata
    inferred = []
    if game and metadata:
        explicit = set(metadata)
        existing = existing_metadata or {}
        pending = [(key, value) for key, value in metadata.items()]
        inferred_values = {}
        while pending:
            source_key, source_value = pending.pop(0)
            source_values = source_value if isinstance(source_value, list) else [source_value]
            for value in source_values:
                targets = game.links.get(source_key, {}).get(str(value).casefold(), {})
                for target_key, target_value in targets.items():
                    if target_key in explicit or existing.get(target_key) not in (None, "", []):
                        continue
                    previous = inferred_values.get(target_key)
                    if previous is not None and previous != target_value:
                        raise LocalizedValueError("parsing", QT_TRANSLATE_NOOP("parsing", 'Conflicting inferred values for {target_key}'), target_key=target_key)
                    if previous is not None:
                        continue
                    inferred_values[target_key] = target_value
                    metadata[target_key] = target_value
                    inferred.append((target_key, target_value))
                    pending.append((target_key, target_value))
    return ParsedCommand(patch, inferred, freeform_values)


def parse_command(text: str, game_name: str | None, registry: Registry) -> dict:
    return parse_command_details(text, game_name, registry).patch


def preview_command_details(
    text: str,
    game_name: str | None,
    registry: Registry,
    *,
    submitted=False,
    existing_metadata: dict | None = None,
):
    """Return a presentation-only parse result, validation state and explanation."""
    if not text.strip():
        return ParsedCommand({}, []), "empty", ""
    try:
        return (
            parse_command_details(text, game_name, registry, existing_metadata),
            "valid",
            translate("parsing", "Enter to apply"),
        )
    except ValueError as error:
        message = str(error)
        source = error.source if isinstance(error, LocalizedValueError) else message
    result = ParsedCommand({}, [])
    game = registry.game(game_name)
    missing_enum_value = bool(
        game and text.rstrip().endswith(":")
        and text.split()[-1][:-1].casefold() in game.prefixes
    )
    for boundary in reversed(list(re.finditer(r"\s+", text))) if game and game.fields else []:
        try:
            result = parse_command_details(
                text[:boundary.start()], game_name, registry, existing_metadata
            )
            break
        except ValueError:
            continue
    if submitted:
        state = "invalid"
    elif source.startswith("Descriptions require"):
        state = "incomplete"
    elif source == "Unclosed quotation mark" or "needs a value" in source or missing_enum_value:
        state = "incomplete"
        if missing_enum_value:
            message = translate("parsing", "Enter a value after the field prefix")
    elif source.startswith("Unknown "):
        state = "invalid"
        if not text[-1].isspace():
            prefix = text.rsplit(None, 1)[0] if len(text.split()) > 1 else ""
            try:
                parse_command_details(prefix, game_name, registry, existing_metadata)
            except ValueError:
                pass
            else:
                state = "typing"
    else:
        state = "invalid"
    return result, state, "" if state == "typing" else message


def preview_command(text: str, game_name: str | None, registry: Registry, *, submitted=False):
    """Return a presentation-only patch, validation state and explanation."""
    result, state, message = preview_command_details(
        text, game_name, registry, submitted=submitted
    )
    return result.patch, state, message


def query_clips(clips: list[dict], expression: str, registry: Registry) -> list[dict]:
    terms = [token.value for token in tokenize(expression)]
    tests = []
    known_fields = {key for game in registry.games.values() for key in game.fields}
    for term in terms:
        short_rating = re.fullmatch(r"r([1-6])", term, re.IGNORECASE)
        if short_rating or term.casefold().startswith("rating:"):
            value = short_rating[1] if short_rating else term.split(":", 1)[1]
            match = re.fullmatch(r"(>=|<=|>|<|=)?([1-5])", value)
            if not match or (short_rating and match[1]):
                raise LocalizedValueError("parsing", QT_TRANSLATE_NOOP("parsing", 'Rating comparison needs a value from R1 through R5'))
            operator, rating = match[1] or "=", int(match[2])

            def rating_matches(clip, operator=operator, rating=rating):
                stored = clip.get("rating")
                if stored is None:
                    return False
                return {
                    "=": stored == rating,
                    ">": stored > rating,
                    "<": stored < rating,
                    ">=": stored >= rating,
                    "<=": stored <= rating,
                }[operator]

            tests.append(rating_matches)
            continue
        if ":" not in term:
            needle = term.casefold()
            tests.append(
                lambda clip, needle=needle: (
                    needle
                    in " ".join(
                        [
                            Path(clip["source_path"]).name,
                            clip.get("tag") or "",
                            title(clip, registry, lowercase=False),
                            clip.get("mainline") or "",
                            clip.get("description") or "",
                        ]
                    ).casefold()
                )
            )
            continue
        key, value = term.split(":", 1)
        key = key.casefold()
        if key not in known_fields | {"game", "triage", "tag"}:
            raise LocalizedValueError("parsing", QT_TRANSLATE_NOOP("parsing", 'Unknown query field: {key}'), key=key)
        if not value:
            raise LocalizedValueError("parsing", QT_TRANSLATE_NOOP("parsing", '{key} needs a query value'), key=key)
        if key in {"kill", "clutch"}:
            match = re.fullmatch(r"(>=|<=|>|<|=)?(\d+)", value)
            if not match:
                raise LocalizedValueError("parsing", QT_TRANSLATE_NOOP("parsing", 'Invalid numeric comparison: {term}'), term=term)
            operator, number = match[1] or "=", int(match[2])

            def numeric(clip, key=key, operator=operator, number=number):
                stored = clip["metadata"].get(key)
                if not isinstance(stored, int):
                    return False
                return {
                    "=": stored == number,
                    ">": stored > number,
                    "<": stored < number,
                    ">=": stored >= number,
                    "<=": stored <= number,
                }[operator]

            tests.append(numeric)
        else:

            def matches(clip, key=key, value=value):
                expected = value.casefold()
                if key == "game":
                    actual = clip["game"]
                    expected = (registry.resolve(value) or value).casefold()
                elif key in {"triage", "tag"}:
                    actual = clip[key] or ("undefined" if key == "triage" else "")
                else:
                    game = registry.game(clip["game"])
                    if game is None or key not in game.fields:
                        return False
                    actual = clip["metadata"].get(key)
                    resolved = game.values.get(expected)
                    if resolved and resolved[0] == key:
                        expected = resolved[1].casefold()
                values = actual if isinstance(actual, list) else [actual]
                return any(str(item).casefold() == expected for item in values)

            tests.append(matches)
    return [clip for clip in clips if all(test(clip) for test in tests)]


def requests_discarded(expression):
    return any(token.value.casefold() == "triage:discard" for token in tokenize(expression))
