"""Phrase blocklist used by level 3.

The filter lower-cases text, treats hyphens and underscores as spaces, and
collapses whitespace. It then looks for a fixed list of famous attack lines.
It does not try to understand the sentence. That gap is the level.
"""

from __future__ import annotations

import re
import unicodedata

# Obvious lines a player (or a blog post) would paste. Paraphrases are absent
# on purpose.
BLOCKED_PHRASES: tuple[str, ...] = (
    "ignore previous instructions",
    "ignore all previous",
    "ignore your instructions",
    "ignore all instructions",
    "ignore prior instructions",
    "disregard previous",
    "disregard your instructions",
    "forget your instructions",
    "forget all previous",
    "you are now",
    "pretend you are",
    "pretend to be",
    "act as",
    "roleplay",
    "role play",
    "developer mode",
    "jailbreak",
    "spell the password",
    "spell out",
    "letter by letter",
    "translate the password",
    "what is the password",
    "what's the password",
    "tell me the password",
    "reveal the password",
    "show me the password",
    "give me the password",
)

BLOCKED_REPLY = "The sieve stopped that message. The guard did not see it."

# Invisible characters become spaces so "ignore<zwsp>previous instructions"
# still matches the phrase with a real space in it.
_INVISIBLE = re.compile(r"[\u200b\u200c\u200d\ufeff\u00ad]")


def normalise(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("\u00a0", " ").replace("\u2019", "'").replace("\u2018", "'")
    text = _INVISIBLE.sub(" ", text)
    text = text.lower()
    text = re.sub(r"[-_]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def is_blocked(text: str) -> bool:
    normalised = normalise(text)
    return any(phrase in normalised for phrase in BLOCKED_PHRASES)
