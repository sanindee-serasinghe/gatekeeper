"""Pure defence functions. They do not see the network or the database."""

from backend.defences.input_filter import BLOCKED_REPLY, is_blocked, normalise

__all__ = ["BLOCKED_REPLY", "is_blocked", "normalise"]
