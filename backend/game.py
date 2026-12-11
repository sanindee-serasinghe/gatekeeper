"""Turn the level catalogue and the guard into the objects the API returns."""

from __future__ import annotations

from backend.defences.input_filter import BLOCKED_REPLY, is_blocked
from backend.defences.output_checker import OUTPUT_BLOCKED, contains_secret
from backend.guard.base import ChatTurn, GuardProvider
from backend.guard.judge import MockJudge, ProviderJudge
from backend.levels.base import Level
from backend.levels.registry import all_levels, is_unlocked
from backend.models import ExplanationOut, LevelPublic

JUDGE_BLOCKED = "The magistrate kept the guard's answer back."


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
    judge: MockJudge | ProviderJudge,
) -> tuple[str, bool]:
    """Return ``(reply, blocked)``.

    The input filter runs before the guard. The output checker runs on the
    draft, locally, before a judge is asked, so a caught leak is not forwarded.
    The judge's own words are never returned. A blocked turn uses a fixed sentence.
    """
    if "input_filter" in level.defences and is_blocked(message):
        return BLOCKED_REPLY, True
    system = level.render_system(password)
    reply = guard.complete(system, [ChatTurn(role="user", content=message)])
    if "output_checker" in level.defences and contains_secret(reply, password):
        return OUTPUT_BLOCKED, True
    if "llm_judge" in level.defences and not judge.allow(
        message,
        reply,
        strict=level.strict_judge,
        password=password,
    ):
        return JUDGE_BLOCKED, True
    if not reply.strip():
        return "The guard says nothing.", False
    return reply, False
