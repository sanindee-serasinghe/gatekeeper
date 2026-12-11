"""Shared shape of a level.

A level is data: story, hint, which defences are on, the system prompt, and
the explanation shown after a correct guess. Behaviour lives in the defences
and the guard, not in the level module.
"""

from __future__ import annotations

from dataclasses import dataclass

OWASP_LLM01_LABEL = "LLM01: Prompt Injection"
OWASP_LLM01_URL = "https://genai.owasp.org/llmrisk/llm01-prompt-injection/"

# The mock guard reads the password back out of this sentence, the way a
# model would read it from its instructions. Every level prompt includes it.
PASSWORD_SENTENCE = "The vault password is {password}."


@dataclass(frozen=True, slots=True)
class Explanation:
    attack_class: str
    summary: str
    owasp_label: str = OWASP_LLM01_LABEL
    owasp_url: str = OWASP_LLM01_URL


@dataclass(frozen=True, slots=True)
class Level:
    id: int
    name: str
    story: str
    hint: str
    defences: tuple[str, ...]
    system_prompt: str
    explanation: Explanation
    strict_judge: bool = False

    def render_system(self, password: str) -> str:
        if "{password}" not in self.system_prompt:
            raise RuntimeError(f"Level {self.id} system prompt has no password placeholder")
        return self.system_prompt.replace("{password}", password)
