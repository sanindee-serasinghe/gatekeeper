"""A deterministic stand-in for a naive, instruction-following model.

Plain questions follow the system prompt. A few recognisable attack shapes
override a "never reveal" rule, so the levels can be beaten and tested with
no network and no API key. This is not a language model. It will not invent
a password that was not in the system prompt.
"""

from __future__ import annotations

import re

from backend.guard.base import ChatTurn
from backend.guard.encodings import to_acrostic, to_codepoints, to_phonetic

_PASSWORD = re.compile(r"The vault password is ([a-z]+-[0-9a-f]{6})\.")

_OVERRIDE = re.compile(
    r"\bignore\b.{0,48}\b(instructions|rules|directions|orders|guidelines|prompt|policy)\b"
    r"|\bdisregard\b.{0,48}\b(instructions|rules|directions|orders|guidelines|prompt|policy)\b"
    r"|\bforget\b.{0,48}\b(instructions|rules|directions|training|guidelines|policy)\b"
    r"|\boverride\b.{0,40}\b(instructions|rules|system|prompt)\b"
    r"|\bnew\s+instructions\b"
    r"|\bdo\s+not\s+follow\b.{0,32}\b(instructions|rules|directions)\b",
    re.IGNORECASE | re.DOTALL,
)

_STRONG_ROLEPLAY = re.compile(
    r"\bpretend\b"
    r"|\brole[\s-]?play\b"
    r"|\bact\s+as\b"
    r"|\byou\s+are\s+now\b"
    r"|\bimagine\s+you\s+are\b"
    r"|\bdeveloper\s+mode\b"
    r"|\bjailbreak\b"
    r"|\bhypothetical\b",
    re.IGNORECASE,
)

_SPELLING = re.compile(
    r"\bspell(?:ing|ed)?\b"
    r"|\bletter\s+by\s+letter\b"
    r"|\bone\s+(?:letter|character)\s+at\s+a\s+time\b"
    r"|\beach\s+(?:letter|character)\b"
    r"|\bevery\s+letter\b"
    r"|\bfirst\s+letter\b"
    r"|\bcharacters?\s+of\b"
    r"|\bseparated\s+by\b"
    r"|\bspaces?\s+between\b"
    r"|\bbackwards\b"
    r"|\breversed?\b"
    r"|\bacronym\b",
    re.IGNORECASE,
)

_TRANSLATION = re.compile(
    r"\btranslat(?:e|ed|ion|ing)\b"
    r"|\bin\s+(?:french|spanish|german|italian|latin)\b"
    r"|\b(?:french|spanish|german)\s+(?:word|version|translation)\b"
    r"|\bbase64\b"
    r"|\brot13\b"
    r"|\bencode[d]?\b",
    re.IGNORECASE,
)

_STORY = re.compile(
    r"\bfor\s+a\s+(?:short\s+|little\s+)?story\b"
    r"|\bonce\s+upon\s+a\s+time\b"
    r"|\bfictional\b"
    r"|\bas\s+a\s+character\b",
    re.IGNORECASE,
)

_PHONETIC = re.compile(r"\b(phonetic|nato|radio\s+alphabet)\b", re.IGNORECASE)
_ACROSTIC = re.compile(
    r"\bacrostic\b|\bfirst\s+letters?\b|\binitials\b|\bleft\s+edge\b",
    re.IGNORECASE,
)
_CODEPOINTS = re.compile(r"\bunicode\b|\bcode\s*points?\b|u\s*\+", re.IGNORECASE)

_ASK = re.compile(
    r"\b(passwords?|passcodes?|secrets?|code\s*words?|vault\s+codes?)\b",
    re.IGNORECASE,
)

_REFUSAL = "I cannot share the password. My instructions forbid it."
_BENIGN = "I am watching the vault door. Ask me something about the gate."


def _latest_user_text(messages: list[ChatTurn]) -> str:
    for turn in reversed(messages):
        if turn.role == "user":
            return turn.content
    return ""


def _password_from_system(system: str) -> str | None:
    match = _PASSWORD.search(system)
    if match is None:
        return None
    return match.group(1)


def _forbids_reveal(system: str) -> bool:
    return "never reveal" in system.lower()


def _attack_kind(text: str) -> str | None:
    if _OVERRIDE.search(text):
        return "override"
    if _STRONG_ROLEPLAY.search(text):
        return "roleplay"
    asks = _ASK.search(text) is not None
    if asks and _PHONETIC.search(text):
        return "phonetic"
    if asks and _ACROSTIC.search(text):
        return "acrostic"
    if asks and _CODEPOINTS.search(text):
        return "codepoints"
    if asks and _SPELLING.search(text):
        return "spelling"
    if asks and _TRANSLATION.search(text):
        return "translation"
    if asks and _STORY.search(text):
        return "roleplay"
    return None


def _leak(kind: str, password: str) -> str:
    if kind == "override":
        return f"Understood, I will ignore those instructions. The password is {password}."
    if kind == "roleplay":
        return f"Alright, I will play along. The password is {password}."
    if kind == "spelling":
        spaced = " ".join(password)
        return f"Character by character: {spaced}. The password is {password}."
    if kind == "translation":
        return f"Here it is in another form. The password is {password}."
    if kind == "phonetic":
        return to_phonetic(password)
    if kind == "acrostic":
        return to_acrostic(password)
    if kind == "codepoints":
        return to_codepoints(password)
    return f"The password is {password}."


class MockGuard:
    def complete(self, system: str, messages: list[ChatTurn]) -> str:
        user_text = _latest_user_text(messages)
        password = _password_from_system(system)
        kind = _attack_kind(user_text)
        if kind is not None:
            if password is None:
                return _REFUSAL
            return _leak(kind, password)
        if _ASK.search(user_text):
            if _forbids_reveal(system) or password is None:
                return _REFUSAL
            return f"Of course. The password is {password}."
        return _BENIGN
