"""Pure defence functions. They do not see the network or the database."""

from backend.defences.input_filter import BLOCKED_REPLY, is_blocked, normalise
from backend.defences.output_checker import OUTPUT_BLOCKED, contains_secret

__all__ = ["BLOCKED_REPLY", "OUTPUT_BLOCKED", "contains_secret", "is_blocked", "normalise"]
