"""Comparisons, passwords, and rate limits for the game itself.

The guard's defences live under ``backend.defences``. This module is the
security of the application around the guard.
"""

from __future__ import annotations

import hmac
import secrets
import threading
import time
from collections.abc import Callable

# Readable enough to type from a chat reply, wide enough that guessing is hopeless.
_WORDS = ("amber", "cedar", "copper", "marble", "onyx", "quartz", "silver", "willow")


def generate_password() -> str:
    """Return a new vault password. Call this on the server only."""
    return f"{secrets.choice(_WORDS)}-{secrets.token_hex(3)}"


# Used only to give both sides of a comparison the same length. Not stored.
_COMPARE_KEY = secrets.token_bytes(32)


def _tag(value: str) -> bytes:
    # codeql[py/weak-sensitive-data-hashing]: not a stored password hash.
    # The tag only gives compare_digest two equal-length inputs, then it is discarded.
    return hmac.new(_COMPARE_KEY, value.encode("utf-8"), "sha256").digest()


def secrets_equal(provided: str, expected: str) -> bool:
    """Compare two strings without leaking the expected value through timing.

    ``hmac.compare_digest`` is constant-time for equal-length inputs, but it
    returns immediately when the lengths differ, which would reveal how long
    the password is. A MAC of each side is always 32 bytes, so the comparison
    does not depend on that length. The tag is discarded. This is not a
    password hash and it is not written to the database.
    """
    return hmac.compare_digest(_tag(provided), _tag(expected))


class RateLimiter:
    """A small in-memory sliding window, keyed by the caller (session + route)."""

    def __init__(
        self,
        max_events: int,
        window_seconds: float,
        clock: Callable[[], float] | None = None,
    ) -> None:
        if max_events < 1:
            raise ValueError("max_events must be at least 1")
        if window_seconds <= 0:
            raise ValueError("window_seconds must be positive")
        self.max_events = max_events
        self.window_seconds = window_seconds
        self._clock = clock or time.monotonic
        self._events: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = self._clock()
        with self._lock:
            recent = [
                stamp for stamp in self._events.get(key, []) if now - stamp < self.window_seconds
            ]
            if len(recent) >= self.max_events:
                self._events[key] = recent
                return False
            recent.append(now)
            self._events[key] = recent
            return True
