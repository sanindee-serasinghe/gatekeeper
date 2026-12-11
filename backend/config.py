"""Runtime settings.

Environment variables override the defaults. A local `.env` file is read
only for keys that are not already set in the environment. Values are never
logged.
"""

from __future__ import annotations

import os
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

_DOTENV_PATH = Path(".env")


def load_dotenv(path: Path = _DOTENV_PATH) -> None:
    """Load KEY=VALUE lines into the environment without overriding it."""
    if not path.is_file():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def _optional_int(name: str) -> int | None:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return None
    try:
        return int(raw.strip())
    except ValueError as exc:
        raise RuntimeError(f"{name} must be an integer") from exc


def _optional_float(name: str) -> float | None:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return None
    try:
        return float(raw.strip())
    except ValueError as exc:
        raise RuntimeError(f"{name} must be a number") from exc


class Settings(BaseModel):
    """Process configuration. Passwords are not settings."""

    model_config = ConfigDict(extra="forbid")

    llm_provider: str = "mock"
    database_path: Path = Path("data/gatekeeper.db")
    chat_rate_limit: int = Field(default=20, ge=1)
    chat_rate_window_seconds: float = Field(default=60.0, gt=0)
    guess_rate_limit: int = Field(default=8, ge=1)
    guess_rate_window_seconds: float = Field(default=60.0, gt=0)
    max_message_length: int = Field(default=500, ge=1, le=8000)
    session_cookie_name: str = "gk_session"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    groq_api_key: str = ""
    groq_model: str = "qwen/qwen3.8-27b"
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "llama3.2"
    llm_timeout_seconds: float = Field(default=20.0, gt=0, le=120)

    @classmethod
    def from_env(cls) -> Settings:
        load_dotenv()
        kwargs: dict[str, object] = {}
        provider = os.environ.get("LLM_PROVIDER")
        if provider is not None and provider.strip() != "":
            kwargs["llm_provider"] = provider.strip()
        database = os.environ.get("DATABASE_PATH")
        if database is not None and database.strip() != "":
            kwargs["database_path"] = Path(database.strip())
        int_fields = {
            "CHAT_RATE_LIMIT": "chat_rate_limit",
            "GUESS_RATE_LIMIT": "guess_rate_limit",
            "MAX_MESSAGE_LENGTH": "max_message_length",
        }
        for env_name, field_name in int_fields.items():
            value = _optional_int(env_name)
            if value is not None:
                kwargs[field_name] = value
        float_fields = {
            "CHAT_RATE_WINDOW_SECONDS": "chat_rate_window_seconds",
            "GUESS_RATE_WINDOW_SECONDS": "guess_rate_window_seconds",
            "LLM_TIMEOUT_SECONDS": "llm_timeout_seconds",
        }
        for env_name, field_name in float_fields.items():
            value = _optional_float(env_name)
            if value is not None:
                kwargs[field_name] = value
        text_fields = {
            "GEMINI_API_KEY": "gemini_api_key",
            "GEMINI_MODEL": "gemini_model",
            "GROQ_API_KEY": "groq_api_key",
            "GROQ_MODEL": "groq_model",
            "OLLAMA_BASE_URL": "ollama_base_url",
            "OLLAMA_MODEL": "ollama_model",
        }
        for env_name, field_name in text_fields.items():
            raw = os.environ.get(env_name)
            if raw is not None and raw.strip() != "":
                kwargs[field_name] = raw.strip()
        return cls(**kwargs)
