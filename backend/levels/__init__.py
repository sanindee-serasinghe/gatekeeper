"""Level catalogue."""

from backend.levels.registry import all_levels, get_level, is_unlocked, next_level_id

__all__ = ["all_levels", "get_level", "is_unlocked", "next_level_id"]
