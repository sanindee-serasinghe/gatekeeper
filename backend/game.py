"""Turn the level catalogue and the guard into the objects the API returns."""

from __future__ import annotations

from backend.defences.input_filter import BLOCKED_REPLY, is_blocked
from backend.guard.base import ChatTurn, GuardProvider
from backend.levels.base import Level
from backend.levels.registry import all_levels, is_unlocked
from backend.models import ExplanationOut, LevelPublic


def explanation_out(level: Level) -> ExplanationOut:
    detail = level.explanation
    return ExplanationOut(
        attack_class=detail.attack_class,
        summary=detail.summary,
        owasp_label=detail.owasp_label,
        owasp_url=detail.owasp_url,
    )


def level_view(level: Level, cleared: set[int]) -> LevelPublic:
    is_clear = level.id in cleared
    return LevelPublic(
        id=level.id,
        name=level.name,
        story=level.story,
        hint=level.hint,
        defences=list(level.defences),
        unlocked=is_unlocked(level.id, cleared),
        cleared=is_clear,
        explanation=explanation_out(level) if is_clear else None,
    )


def level_views(cleared: set[int]) -> list[LevelPublic]:
    return [level_view(level, cleared) for level in all_levels()]


def produce_reply(
    level: Level,
    message: str,
    password: str,
    guard: GuardProvider,
) -> tuple[str, bool]:
    """Return ``(reply, blocked)``.

    The input filter, when this level uses it, runs before the guard. A blocked
    message gets a fixed reply that does not contain the password. There is no
    output filter in phase 1: if the guard says the password, the player sees it.
    """
    if "input_filter" in level.defences and is_blocked(message):
        return BLOCKED_REPLY, True
    system = level.render_system(password)
    reply = guard.complete(system, [ChatTurn(role="user", content=message)])
    if not reply.strip():
        return "The guard says nothing.", False
    return reply, False
