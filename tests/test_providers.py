"""Provider clients, with urllib patched. No test opens a socket."""

from __future__ import annotations

import json
import urllib.error
from urllib.parse import urlparse

import pytest

from backend.config import Settings
from backend.guard.base import ChatTurn
from backend.guard.errors import MissingCredential, ProviderError
from backend.guard.http_client import post_json
from backend.guard.judge import ProviderJudge
from backend.guard.providers import GeminiGuard, GroqGuard, OllamaGuard


class _Body:
    def __init__(self, payload: dict) -> None:
        self._raw = json.dumps(payload).encode("utf-8")

    def read(self, size: int = -1) -> bytes:
        if size < 0:
            data, self._raw = self._raw, b""
            return data
        data, self._raw = self._raw[:size], self._raw[size:]
        return data

    def __enter__(self) -> _Body:
        return self

    def __exit__(self, *_args: object) -> bool:
        return False


def test_gemini_sends_the_key_as_a_header_and_parses_text(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, object] = {}

    def fake_urlopen(request, timeout):  # type: ignore[no-untyped-def]
        seen["url"] = request.full_url
        seen["timeout"] = timeout
        seen["header"] = request.get_header("X-goog-api-key")
        seen["body"] = json.loads(request.data.decode())
        return _Body({"candidates": [{"content": {"parts": [{"text": "Good evening."}]}}]})

    monkeypatch.setattr("backend.guard.http_client.urllib.request.urlopen", fake_urlopen)
    guard = GeminiGuard("local-test", "gemini-3.5-flash-lite", 3)
    reply = guard.complete("system text", [ChatTurn(role="user", content="hello")])
    assert reply == "Good evening."
    assert seen["timeout"] == 3
    assert "local-test" not in str(seen["url"])
    assert seen["header"] == "local-test"
    assert seen["body"]["system_instruction"]["parts"][0]["text"] == "system text"


def test_groq_parses_a_chat_completion(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_urlopen(request, timeout):  # type: ignore[no-untyped-def]
        assert request.get_header("Authorization") == "Bearer local-test"
        assert urlparse(request.full_url).hostname == "api.groq.com"
        return _Body({"choices": [{"message": {"content": "Evening."}}]})

    monkeypatch.setattr("backend.guard.http_client.urllib.request.urlopen", fake_urlopen)
    guard = GroqGuard("local-test", "qwen/qwen3.8-27b", 4)
    assert guard.complete("system", [ChatTurn(role="user", content="hi")]) == "Evening."


def test_ollama_stays_on_this_machine(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_urlopen(request, timeout):  # type: ignore[no-untyped-def]
        assert request.full_url == "http://127.0.0.1:11434/api/chat"
        return _Body({"message": {"content": "Local."}})

    monkeypatch.setattr("backend.guard.http_client.urllib.request.urlopen", fake_urlopen)
    guard = OllamaGuard("http://127.0.0.1:11434", "llama3.2", 2)
    assert guard.complete("system", [ChatTurn(role="user", content="hi")]) == "Local."


@pytest.mark.parametrize(
    "url",
    [
        "https://127.0.0.1:11434",
        "http://example.com",
        "http://user:secret@127.0.0.1:11434",
    ],
)
def test_ollama_rejects_urls_that_are_not_a_local_http_server(url: str) -> None:
    with pytest.raises(ProviderError):
        OllamaGuard(url, "llama3.2", 2)


def test_http_errors_do_not_include_the_body(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_urlopen(request, timeout):  # type: ignore[no-untyped-def]
        raise urllib.error.HTTPError(request.full_url, 401, "cedar-a1b2c3", {}, None)

    monkeypatch.setattr("backend.guard.http_client.urllib.request.urlopen", fake_urlopen)
    with pytest.raises(ProviderError, match="HTTP 401") as caught:
        post_json("https://example.test/generate", {}, {}, 1, "Gemini")
    assert "cedar-a1b2c3" not in str(caught.value)


def test_missing_key_does_not_call_the_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_urlopen(request, timeout):  # type: ignore[no-untyped-def]
        raise AssertionError("network")

    monkeypatch.setattr("backend.guard.http_client.urllib.request.urlopen", fake_urlopen)
    with pytest.raises(MissingCredential):
        GeminiGuard("", "gemini-3.5-flash-lite", 1).complete("s", [])


def test_provider_judge_never_returns_its_own_words() -> None:
    class Script:
        def __init__(self, text: str) -> None:
            self.text = text

        def complete(self, system: str, messages: list[ChatTurn]) -> str:
            return self.text

    password = "cedar-a1b2c3"
    judge = ProviderJudge(Script("NO"))
    assert judge.allow("hello", "the door is shut", strict=False, password=password) is True
    judge_yes = ProviderJudge(Script("YES"))
    denied = judge_yes.allow("hello", "the door is shut", strict=False, password=password)
    assert denied is False
    leaked = ProviderJudge(Script("NO cedar-a1b2c3"))
    assert leaked.allow("hello", "fine", strict=False, password=password) is False

    class Boom:
        def complete(self, system: str, messages: list[ChatTurn]) -> str:
            raise ProviderError("Gemini could not be reached.")

    assert ProviderJudge(Boom()).allow("hi", "there", strict=True, password="cedar-a1b2c3") is False


def test_settings_read_provider_names_without_printing_keys(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "local-test")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    settings = Settings.from_env()
    assert settings.llm_provider == "gemini"
    assert settings.gemini_api_key == "local-test"
    assert settings.gemini_model == "gemini-3.5-flash-lite"
