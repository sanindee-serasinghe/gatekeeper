"""The only method a guard provider must implement."""

from __future__ import annotations

from typing import Protocol

from pydantic import BaseModel, ConfigDict


class ChatTurn(BaseModel):
    """One turn in the conversation handed to the provider.

    Phase 1 sends a single user turn. The history stays in the browser, because
    a stored transcript can contain the password.
    """

    model_config = ConfigDict(extra="forbid")

    role: str
    content: str


class GuardProvider(Protocol):
    def complete(self, system: str, messages: list[ChatTurn]) -> str:
        """Return the guard's next reply as plain text."""
        ...
