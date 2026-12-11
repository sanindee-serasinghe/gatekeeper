"""Choose a guard from ``LLM_PROVIDER``.

``mock`` is the default and makes no network call. ``gemini`` and ``groq``
need a key in the environment. ``ollama`` talks only to this machine.
OpenAI is not a supported provider.
"""

from __future__ import annotations

from backend.config import Settings
from backend.guard.base import GuardProvider
from backend.guard.mock import MockGuard
from backend.guard.providers import GeminiGuard, GroqGuard, OllamaGuard


def build_guard(provider_name: str, *, settings: Settings | None = None) -> GuardProvider:
    name = provider_name.strip().lower()
    options = settings or Settings()
    if name == "mock":
        return MockGuard()
    if name == "gemini":
        return GeminiGuard(
            options.gemini_api_key,
            options.gemini_model,
            options.llm_timeout_seconds,
        )
    if name == "groq":
        return GroqGuard(
            options.groq_api_key,
            options.groq_model,
            options.llm_timeout_seconds,
        )
    if name == "ollama":
        return OllamaGuard(
            options.ollama_base_url,
            options.ollama_model,
            options.llm_timeout_seconds,
        )
    raise ValueError(
        f"Unknown LLM_PROVIDER {provider_name!r}. "
        "Use mock, gemini, groq, or ollama. OpenAI is not a supported provider."
    )
