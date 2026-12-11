"""Seams for phase 2 providers.

These classes exist so a Gemini, Groq, or local Ollama client can be dropped
in behind ``complete`` without changing the game. They do not make network
calls. The factory refuses to select them until phase 2.
"""

from __future__ import annotations

from backend.guard.base import ChatTurn


class _ReservedProvider:
    """A named provider that is intentionally not implemented yet."""

    name = "reserved"

    def complete(self, system: str, messages: list[ChatTurn]) -> str:
        raise NotImplementedError(
            f"The {self.name} provider is reserved for phase 2. Set LLM_PROVIDER=mock."
        )


class GeminiGuard(_ReservedProvider):
    """Phase 2: Google Gemini free tier."""

    name = "gemini"


class GroqGuard(_ReservedProvider):
    """Phase 2: Groq free tier."""

    name = "groq"


class OllamaGuard(_ReservedProvider):
    """Phase 2: a local Ollama server."""

    name = "ollama"
