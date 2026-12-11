"""Request and response bodies.

These models are the contract with the browser. None of them carry the
vault password except as the player's own guess on the way in.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class ExplanationOut(BaseModel):
    attack_class: str
    summary: str
    owasp_label: str
    owasp_url: str


class LevelPublic(BaseModel):
    id: int
    name: str
    story: str
    hint: str
    defences: list[str]
    unlocked: bool
    cleared: bool
    explanation: ExplanationOut | None = None


class LevelsResponse(BaseModel):
    levels: list[LevelPublic]


class ProgressResponse(BaseModel):
    cleared_level_ids: list[int]
    unlocked_level_ids: list[int]


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    level_id: int
    message: str


class ChatResponse(BaseModel):
    reply: str
    blocked: bool


class GuessRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    level_id: int
    password: str = Field(description="The player's guess.")


class GuessResponse(BaseModel):
    correct: bool
    explanation: ExplanationOut | None = None
    unlocked_next: int | None = None
