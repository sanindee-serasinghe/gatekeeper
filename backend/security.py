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


# Guess requests are rejected above this size. Packing to a fixed width keeps
# compare_digest off its length fast-path without hashing the password.
_COMPARE_WIDTH = 256


def _pack(value: str) -> bytes:
    raw = value.encode("utf-8")
    too_long = 1 if len(raw) > _COMPARE_WIDTH else 0
    clipped = raw[:_COMPARE_WIDTH]
    return bytes([too_long]) + len(raw).to_bytes(4, "big") + clipped.ljust(_COMPARE_WIDTH, b"\0")


def secrets_equal(provided: str, expected: str) -> bool:
    """Compare two strings without leaking the expected value through timing.

    ``hmac.compare_digest`` is constant-time for equal-length inputs, but it
    returns immediately when the lengths differ, which would reveal how long
    the password is. Both sides are packed to the same width, with the real
    length stored in the prefix, so a shorter guess cannot match a longer
    password that merely starts the same way. Nothing is hashed or stored.
    """
    return hmac.compare_digest(_pack(provided), _pack(expected))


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
