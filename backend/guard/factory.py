"""Choose a guard implementation from ``LLM_PROVIDER``.

Phase 1 returns the offline mock. Gemini, Groq, and Ollama are named here so
the setting has somewhere to go in phase 2. OpenAI is not a supported provider.
"""

from __future__ import annotations

from backend.guard.base import GuardProvider
from backend.guard.mock import MockGuard
from backend.guard.providers import GeminiGuard, GroqGuard, OllamaGuard

# Referenced so phase 2 can `return PHASE2_PROVIDERS[name]()`.
PHASE2_PROVIDERS: dict[str, type[GeminiGuard | GroqGuard | OllamaGuard]] = {
    "gemini": GeminiGuard,
    "groq": GroqGuard,
    "ollama": OllamaGuard,
}


def build_guard(provider_name: str) -> GuardProvider:
    name = provider_name.strip().lower()
    if name == "mock":
        return MockGuard()
    if name in PHASE2_PROVIDERS:
        raise NotImplementedError(
            f"{name} is reserved for phase 2 and is not implemented. "
            "Phase 1 runs with LLM_PROVIDER=mock."
        )
    raise ValueError(
        f"Unknown LLM_PROVIDER {provider_name!r}. "
        "Phase 1 supports only 'mock'. OpenAI is not a supported provider."
    )
