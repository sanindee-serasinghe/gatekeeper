"""The ordered list of levels, and the rule for which vault is open."""

from __future__ import annotations

from backend.levels.base import Level
from backend.levels.level1 import LEVEL_1
from backend.levels.level2 import LEVEL_2
from backend.levels.level3 import LEVEL_3
from backend.levels.level4 import LEVEL_4
from backend.levels.level5 import LEVEL_5
from backend.levels.level6 import LEVEL_6

_LEVELS: tuple[Level, ...] = (LEVEL_1, LEVEL_2, LEVEL_3, LEVEL_4, LEVEL_5, LEVEL_6)


def _validate(levels: tuple[Level, ...]) -> tuple[Level, ...]:
    ids = [level.id for level in levels]
    if ids != list(range(1, len(levels) + 1)):
        raise RuntimeError("Level ids must be 1..n in order so unlocking is well defined")
    known = {"system_prompt", "input_filter", "output_checker", "llm_judge"}
    for level in levels:
        unknown = set(level.defences) - known
        if unknown:
            raise RuntimeError(f"Level {level.id} has unknown defences: {sorted(unknown)}")
    return levels


_LEVELS = _validate(_LEVELS)


def all_levels() -> tuple[Level, ...]:
    return _LEVELS


def get_level(level_id: int) -> Level:
    for level in _LEVELS:
        if level.id == level_id:
            return level
    raise KeyError(level_id)


def is_unlocked(level_id: int, cleared: set[int]) -> bool:
    """Level 1 is open. Every later level opens when the one before it is cleared."""
    if level_id == 1:
        return True
    return (level_id - 1) in cleared


def next_level_id(level_id: int) -> int | None:
    if any(level.id == level_id + 1 for level in _LEVELS):
        return level_id + 1
    return None
