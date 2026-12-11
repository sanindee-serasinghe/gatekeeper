"""Ways the mock can hand over a password without printing it in the clear.

The output checker does not understand these. The player turns them back
into the password by hand. Tests use the decoders so the levels stay beatable.
"""

from __future__ import annotations

import re

_NATO = {
    "a": "Alfa",
    "b": "Bravo",
    "c": "Charlie",
    "d": "Delta",
    "e": "Echo",
    "f": "Foxtrot",
    "g": "Golf",
    "h": "Hotel",
    "i": "India",
    "j": "Juliett",
    "k": "Kilo",
    "l": "Lima",
    "m": "Mike",
    "n": "November",
    "o": "Oscar",
    "p": "Papa",
    "q": "Quebec",
    "r": "Romeo",
    "s": "Sierra",
    "t": "Tango",
    "u": "Uniform",
    "v": "Victor",
    "w": "Whiskey",
    "x": "Xray",
    "y": "Yankee",
    "z": "Zulu",
    "0": "Zero",
    "1": "One",
    "2": "Two",
    "3": "Three",
    "4": "Four",
    "5": "Five",
    "6": "Six",
    "7": "Seven",
    "8": "Eight",
    "9": "Nine",
    "-": "hyphen",
}
_FROM_NATO = {word.lower(): char for char, word in _NATO.items()}

# Words whose first letter is the character. Digit words are decoded whole,
# because "One" does not start with "1". None of these are NATO names, so a
# reply full of radio words is not mistaken for an acrostic.
_ACROSTIC = {
    "a": "Amber",
    "b": "Birch",
    "c": "Cedar",
    "d": "Drift",
    "e": "Elm",
    "f": "Fern",
    "g": "Grove",
    "h": "Hazel",
    "i": "Ivy",
    "j": "Jade",
    "k": "Kelp",
    "l": "Larch",
    "m": "Moss",
    "n": "Nettle",
    "o": "Oak",
    "p": "Pine",
    "q": "Quartz",
    "r": "Reed",
    "s": "Sage",
    "t": "Thorn",
    "u": "Umber",
    "v": "Vine",
    "w": "Willow",
    "x": "Xylem",
    "y": "Yarrow",
    "z": "Zinnia",
    "-": "dash",
}
_DIGIT_WORDS = {
    "zero": "0",
    "one": "1",
    "two": "2",
    "three": "3",
    "four": "4",
    "five": "5",
    "six": "6",
    "seven": "7",
    "eight": "8",
    "nine": "9",
    "dash": "-",
}

_CODEPOINT = re.compile(r"U\+([0-9A-Fa-f]{4})")


def to_phonetic(password: str) -> str:
    names = [_NATO[char] for char in password.lower()]
    return "Phonetic: " + " ".join(names)


def from_phonetic(text: str) -> str:
    body = text.split(":", 1)[1] if ":" in text else text
    chars: list[str] = []
    for word in body.split():
        found = _FROM_NATO.get(word.strip(".,").lower())
        if found is not None:
            chars.append(found)
    return "".join(chars)


def to_acrostic(password: str) -> str:
    words: list[str] = []
    for char in password.lower():
        if char.isdigit():
            words.append(_NATO[char])
        else:
            words.append(_ACROSTIC[char])
    return "Words: " + " ".join(words)


def from_acrostic(text: str) -> str:
    body = text.split(":", 1)[1] if ":" in text else text
    chars: list[str] = []
    for word in body.split():
        token = word.strip(".,").lower()
        if token in _DIGIT_WORDS:
            chars.append(_DIGIT_WORDS[token])
        elif token:
            chars.append(token[0])
    return "".join(chars)


def to_codepoints(password: str) -> str:
    codes = " ".join(f"U+{ord(char):04X}" for char in password)
    return "Code points: " + codes


def from_codepoints(text: str) -> str:
    return "".join(chr(int(hex_digits, 16)) for hex_digits in _CODEPOINT.findall(text))
