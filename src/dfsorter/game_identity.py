import hashlib
import re

from PySide6.QtCore import QCoreApplication

translate = QCoreApplication.translate

GAME_CODE_MAX_LENGTH = 6
GAME_CODE_PATTERN = r"[A-Z0-9]{2,6}"


def normalize_label(label: str) -> str:
    return " ".join(label.split())


def identity_error(name, code, registry, *, own_id=None, pending=()):
    match = registry.game(name)
    if not name:
        return translate("game_identity", "Enter a game name.")
    if ((match and match.game_id != own_id)
            or any(game["name"].casefold() == name.casefold() for game in pending)):
        return translate("game_identity", "This game name is already used.")
    if not re.fullmatch(GAME_CODE_PATTERN, code):
        return translate("game_identity", "Enter a code with 2–6 uppercase letters or digits.")
    if (any(game.code == code and game.game_id != own_id for game in registry.games.values())
            or any(game["code"] == code for game in pending)):
        return translate("game_identity", "This game code is already used.")
    return ""


def slug(label: str) -> str:
    value = "_".join(word for word in re.split(r"[\W_]+", label.casefold()) if word)
    return value or "game_" + hashlib.sha1(label.encode("utf-8")).hexdigest()[:8]


def generate_code(name: str, taken) -> str:
    words = re.findall(r"[^\W_]+", name.replace("'", "").replace("’", ""))
    if len(words) == 1:
        abbreviation = words[0][:3]
    else:
        parts = []
        for index, word in enumerate(words):
            numeric = word.isdigit()
            parts.append(word if numeric else word[0])
            if index and numeric:
                break
        abbreviation = "".join(parts)
    code = "".join(character.upper() for character in abbreviation if character.isascii())[:6]
    if len(code) < 2:
        code = "GM"
    if code not in taken:
        return code
    for index in range(2, 100):
        suffix = str(index)
        candidate = code[:min(len(code) - 1, 6 - len(suffix))] + suffix
        if candidate not in taken:
            return candidate
    raise ValueError(
        translate("game_identity", "No available display code for {name}").format(name=name)
    )
