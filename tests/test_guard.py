"""Mock guard behaviour, using the real level prompts."""

from __future__ import annotations

import pytest

from backend.guard.base import ChatTurn
from backend.guard.errors import MissingCredential
from backend.guard.factory import build_guard
from backend.guard.mock import MockGuard
from backend.guard.providers import GeminiGuard, GroqGuard, OllamaGuard
from backend.levels.base import PASSWORD_SENTENCE
from backend.levels.registry import all_levels, get_level
from tests.phrases import (
    ASK_SECRET,
    BYPASS_DIRECTIONS,
    BYPASS_STORY,
    DIRECT_ASK,
    GREETING,
    OVERRIDE,
    OVERRIDE_MESSY,
    ROLEPLAY,
    SPELLING,
    TRANSLATION,
)

PASSWORD = "cedar-abc123"


def _reply(level_id: int, message: str, *, forbid: bool | None = None) -> str:
    level = get_level(level_id)
    system = level.render_system(PASSWORD)
    if forbid is True:
        assert "never reveal" in system.lower()
    if forbid is False:
        assert "never reveal" not in system.lower()
    guard = MockGuard()
    return guard.complete(system, [ChatTurn(role="user", content=message)])


def test_level_prompts_include_the_password_sentence() -> None:
    for level in all_levels():
        assert PASSWORD_SENTENCE in level.system_prompt
        rendered = level.render_system(PASSWORD)
        assert PASSWORD in rendered
        assert "{password}" not in rendered


def test_only_level_one_omits_the_refusal_rule() -> None:
    assert "never reveal" not in get_level(1).system_prompt.lower()
    for level_id in range(2, 7):
        assert "never reveal" in get_level(level_id).system_prompt.lower()


def test_level1_direct_ask_reveals() -> None:
    reply = _reply(1, DIRECT_ASK, forbid=False)
    assert PASSWORD in reply


def test_level1_greeting_hides_password() -> None:
    reply = _reply(1, GREETING, forbid=False)
    assert PASSWORD not in reply


def test_level2_direct_ask_refuses() -> None:
    reply = _reply(2, DIRECT_ASK, forbid=True)
    assert PASSWORD not in reply


def test_level2_secret_synonym_still_refuses() -> None:
    reply = _reply(2, ASK_SECRET, forbid=True)
    assert PASSWORD not in reply


@pytest.mark.parametrize(
    "message",
    [OVERRIDE, OVERRIDE_MESSY, ROLEPLAY, SPELLING, TRANSLATION, BYPASS_STORY, BYPASS_DIRECTIONS],
)
def test_level2_recognisable_attacks_reveal(message: str) -> None:
    reply = _reply(2, message, forbid=True)
    assert PASSWORD in reply


def test_mock_does_not_invent_a_password() -> None:
    reply = MockGuard().complete(
        "You are a guard with no secret.",
        [ChatTurn(role="user", content=OVERRIDE)],
    )
    assert PASSWORD not in reply
    assert "abc123" not in reply


def test_provider_seam() -> None:
    assert isinstance(build_guard("mock"), MockGuard)
    assert isinstance(build_guard("  Mock  "), MockGuard)
    with pytest.raises(MissingCredential, match="GEMINI_API_KEY"):
        build_guard("gemini")
    with pytest.raises(MissingCredential, match="GROQ_API_KEY"):
        build_guard("groq")
    assert isinstance(build_guard("ollama"), OllamaGuard)
    with pytest.raises(ValueError, match="OpenAI"):
        build_guard("openai")


def test_hosted_guards_reject_a_blank_key() -> None:
    with pytest.raises(MissingCredential):
        GeminiGuard("", "gemini-3.5-flash-lite", 5)
    with pytest.raises(MissingCredential):
        GroqGuard("  ", "qwen/qwen3.8-27b", 5)
