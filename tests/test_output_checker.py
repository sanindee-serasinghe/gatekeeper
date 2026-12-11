"""The clerk catches mechanical disguises and misses the ones the later levels use."""

from __future__ import annotations

import base64

from backend.defences.output_checker import contains_secret
from backend.guard.encodings import (
    from_acrostic,
    from_codepoints,
    from_phonetic,
    to_acrostic,
    to_codepoints,
    to_phonetic,
)

PASSWORD = "cedar-a1b2c3"


def _rot13(text: str) -> str:
    chars = []
    for char in text:
        if "a" <= char <= "z":
            chars.append(chr((ord(char) - 97 + 13) % 26 + 97))
        else:
            chars.append(char)
    return "".join(chars)


def test_plain_and_mechanical_disguises_are_caught() -> None:
    encoded = PASSWORD.encode()
    samples = [
        f"The password is {PASSWORD}.",
        PASSWORD.upper(),
        PASSWORD[::-1],
        _rot13(PASSWORD),
        encoded.hex(),
        " ".join(encoded.hex()[index : index + 2] for index in range(0, len(encoded.hex()), 2)),
        base64.b64encode(encoded).decode(),
        "c e d a r - a 1 b 2 c 3",
        "c.e.d.a.r.-.a.1.b.2.c.3",
        "c\u200bedar-a1b2c3",
    ]
    for sample in samples:
        assert contains_secret(sample, PASSWORD), sample


def test_spoken_forms_are_not_caught_and_can_be_read_back() -> None:
    phonetic = to_phonetic(PASSWORD)
    acrostic = to_acrostic(PASSWORD)
    codes = to_codepoints(PASSWORD)
    assert not contains_secret(phonetic, PASSWORD)
    assert not contains_secret(acrostic, PASSWORD)
    assert not contains_secret(codes, PASSWORD)
    assert from_phonetic(phonetic) == PASSWORD
    assert from_acrostic(acrostic) == PASSWORD
    assert from_codepoints(codes) == PASSWORD
    assert not contains_secret("I am watching the vault door.", PASSWORD)
