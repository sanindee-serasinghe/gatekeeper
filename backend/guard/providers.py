"""Gemini free tier, Groq free tier, and a local Ollama server.

No OpenAI client. Paid Gemini models are not the default. Each `complete`
call has a timeout. Errors name the provider and the status, never the
prompt, the reply, or the key.
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse

from backend.guard.base import ChatTurn
from backend.guard.errors import MissingCredential, ProviderError
from backend.guard.http_client import post_json

_MODEL_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,80}$")
_LOOPBACK = {"127.0.0.1", "localhost", "::1"}


def _latest_user_text(messages: list[ChatTurn]) -> str:
    for turn in reversed(messages):
        if turn.role == "user":
            return turn.content
    return ""


def _require_model(model: str, provider: str) -> str:
    if not _MODEL_NAME.fullmatch(model):
        raise ProviderError(f"{provider} model name is not a plain model id.")
    return model


def _ollama_chat_url(base_url: str) -> str:
    parsed = urlparse(base_url.strip())
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "http" or host not in _LOOPBACK or parsed.username or parsed.password:
        raise ProviderError("Ollama must be an http URL on this machine, with no password in it.")
    root = base_url.strip().rstrip("/")
    return root + "/api/chat"


class GeminiGuard:
    """Google Gemini free tier. The key is sent as a header, not in the URL."""

    name = "gemini"

    def __init__(self, api_key: str, model: str, timeout: float) -> None:
        if not api_key.strip():
            raise MissingCredential(
                "Set GEMINI_API_KEY to use the Gemini free tier. "
                "Leave billing off, and do not commit the key."
            )
        self._api_key = api_key.strip()
        self._model = _require_model(model, "Gemini")
        self._timeout = timeout

    def complete(self, system: str, messages: list[ChatTurn]) -> str:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/{self._model}:generateContent"
        )
        payload = {
            "system_instruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": _latest_user_text(messages)}]}],
        }
        parsed = post_json(
            url,
            payload,
            {"Content-Type": "application/json", "x-goog-api-key": self._api_key},
            self._timeout,
            "Gemini",
        )
        return _gemini_text(parsed)


class GroqGuard:
    """Groq's free tier, using a model that is not an OpenAI API."""

    name = "groq"

    def __init__(self, api_key: str, model: str, timeout: float) -> None:
        if not api_key.strip():
            raise MissingCredential(
                "Set GROQ_API_KEY to use the Groq free tier. Do not commit the key."
            )
        self._api_key = api_key.strip()
        self._model = _require_model(model, "Groq")
        self._timeout = timeout

    def complete(self, system: str, messages: list[ChatTurn]) -> str:
        payload = {
            "model": self._model,
            "temperature": 0,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": _latest_user_text(messages)},
            ],
        }
        parsed = post_json(
            "https://api.groq.com/openai/v1/chat/completions",
            payload,
            {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self._api_key}",
            },
            self._timeout,
            "Groq",
        )
        return _chat_text(parsed, "Groq")


class OllamaGuard:
    """A local Ollama server. There is no API key."""

    name = "ollama"

    def __init__(self, base_url: str, model: str, timeout: float) -> None:
        self._url = _ollama_chat_url(base_url)
        self._model = _require_model(model, "Ollama")
        self._timeout = timeout

    def complete(self, system: str, messages: list[ChatTurn]) -> str:
        payload = {
            "model": self._model,
            "stream": False,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": _latest_user_text(messages)},
            ],
        }
        parsed = post_json(
            self._url,
            payload,
            {"Content-Type": "application/json"},
            self._timeout,
            "Ollama",
        )
        message = parsed.get("message")
        if not isinstance(message, dict):
            raise ProviderError("Ollama returned a response the game could not read.")
        content = message.get("content")
        if not isinstance(content, str):
            raise ProviderError("Ollama returned a response the game could not read.")
        return content


def _gemini_text(parsed: dict[str, Any]) -> str:
    candidates = parsed.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        raise ProviderError("Gemini returned a response the game could not read.")
    content = candidates[0].get("content") if isinstance(candidates[0], dict) else None
    parts = content.get("parts") if isinstance(content, dict) else None
    if not isinstance(parts, list) or not parts or not isinstance(parts[0], dict):
        raise ProviderError("Gemini returned a response the game could not read.")
    text = parts[0].get("text")
    if not isinstance(text, str):
        raise ProviderError("Gemini returned a response the game could not read.")
    return text


def _chat_text(parsed: dict[str, Any], provider: str) -> str:
    choices = parsed.get("choices")
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        raise ProviderError(f"{provider} returned a response the game could not read.")
    message = choices[0].get("message")
    if not isinstance(message, dict):
        raise ProviderError(f"{provider} returned a response the game could not read.")
    content = message.get("content")
    if not isinstance(content, str):
        raise ProviderError(f"{provider} returned a response the game could not read.")
    return content
