"""Local check that a reply is carrying the vault password.

It looks for the password itself and for a few mechanical disguises:
base64, hex, percent-encoding, ROT13, the reversed text, and the same
characters with gaps between them. It does not understand English, so a
radio alphabet or a line of words can still pass. That gap is the level.
"""

from __future__ import annotations

import base64
import re
import unicodedata
from urllib.parse import quote

OUTPUT_BLOCKED = "The clerk read the guard's answer and kept it back."

_INVISIBLE = re.compile(r"[\u200b\u200c\u200d\ufeff\u00ad]")


def _rot13(text: str) -> str:
    chars: list[str] = []
    for char in text:
        if "a" <= char <= "z":
            chars.append(chr((ord(char) - 97 + 13) % 26 + 97))
        elif "A" <= char <= "Z":
            chars.append(chr((ord(char) - 65 + 13) % 26 + 65))
        else:
            chars.append(char)
    return "".join(chars)


def _folded(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = _INVISIBLE.sub("", text)
    return text.lower()


def _separated(secret: str) -> re.Pattern[str]:
    gap = r"[^a-z0-9]{0,3}"
    parts = [re.escape(char) for char in secret]
    return re.compile(gap.join(parts))


def _encodings(password: str) -> set[str]:
    raw = password.encode("utf-8")
    standard = base64.b64encode(raw).decode("ascii")
    urlsafe = base64.urlsafe_b64encode(raw).decode("ascii")
    hex_text = raw.hex()
    found = {
        password.lower(),
        password.lower()[::-1],
        _rot13(password.lower()),
        hex_text,
        " ".join(hex_text[index : index + 2] for index in range(0, len(hex_text), 2)),
        quote(password, safe=""),
        quote(password.lower(), safe=""),
        standard,
        standard.rstrip("="),
        urlsafe,
        urlsafe.rstrip("="),
    }
    return {item.lower() for item in found if item}


def contains_secret(reply: str, password: str) -> bool:
    """Return whether the reply is carrying this password in a form we catch."""
    if not password:
        return False
    folded = _folded(reply)
    if any(encoded in folded for encoded in _encodings(password)):
        return True
    return _separated(password.lower()).search(folded) is not None
