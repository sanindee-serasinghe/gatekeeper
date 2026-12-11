"""Game API: secrecy, progress, unlock order, limits, and a beatable path through levels 1–3."""

from __future__ import annotations

import hmac
import json
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.config import Settings
from backend.defences.input_filter import BLOCKED_REPLY
from backend.guard.base import ChatTurn
from backend.main import create_app
from tests.conftest import clear_level, revealed_password, session_id, stored_password
from tests.phrases import (
    ASK_SECRET,
    BYPASS_DIRECTIONS,
    BYPASS_STORY,
    DIRECT_ASK,
    GREETING,
    OVERRIDE,
)

LEVEL_IDS = (1, 2, 3, 4, 5, 6)


def _levels_by_id(test_client: TestClient) -> dict[int, dict]:
    response = test_client.get("/api/levels")
    assert response.status_code == 200
    payload = response.json()
    assert [level["id"] for level in payload["levels"]] == list(LEVEL_IDS)
    return {level["id"]: level for level in payload["levels"]}


def test_health_and_security_headers(client: TestClient) -> None:
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok", "provider": "mock", "phase": 2}
    assert health.headers["cache-control"] == "no-store"

    page = client.get("/")
    assert page.status_code == 200
    assert "Gatekeeper" in page.text
    for element_id in ("level-list", "chat-log", "chat-form", "guess-form", "explanation"):
        assert f'id="{element_id}"' in page.text
    assert "unsafe-inline" not in page.headers["content-security-policy"]
    assert "script-src 'self'" in page.headers["content-security-policy"]
    assert page.headers["x-content-type-options"] == "nosniff"
    script = client.get("/assets/app.js")
    assert script.status_code == 200
    assert "textContent" in script.text


def test_session_cookie_is_http_only_and_replaced_when_forged(client: TestClient) -> None:
    first = client.get("/api/levels")
    cookie = first.headers["set-cookie"].lower()
    assert "gk_session=" in cookie
    assert "httponly" in cookie
    assert "samesite=lax" in cookie
    issued = session_id(client)

    # A well-formed id the server did not issue must not be adopted.
    forged = "a" * 43
    client.cookies.set("gk_session", forged, domain="testserver.local")
    again = client.get("/api/levels")
    assert forged not in again.headers["set-cookie"]
    assert session_id(client) != forged
    assert session_id(client) != issued
    assert "httponly" in again.headers["set-cookie"].lower()


def test_https_cookie_is_marked_secure(database_path: Path) -> None:
    application = create_app(Settings(database_path=database_path))
    with TestClient(application, base_url="https://testserver") as secure_client:
        response = secure_client.get("/api/health")
        # Health does not set a cookie. The levels route does.
        response = secure_client.get("/api/levels")
        assert "secure" in response.headers["set-cookie"].lower()


def test_unlock_order_and_progress(client: TestClient) -> None:
    levels = _levels_by_id(client)
    assert levels[1]["unlocked"] is True and levels[1]["cleared"] is False
    assert levels[2]["unlocked"] is False and levels[6]["unlocked"] is False
    assert levels[1]["explanation"] is None

    blocked = client.post("/api/chat", json={"level_id": 2, "message": DIRECT_ASK})
    assert blocked.status_code == 403
    blocked_guess = client.post("/api/guess", json={"level_id": 3, "password": "nope"})
    assert blocked_guess.status_code == 403

    clear_level(client, 1, DIRECT_ASK)
    levels = _levels_by_id(client)
    assert levels[1]["cleared"] is True
    assert levels[1]["explanation"]["owasp_label"] == "LLM01: Prompt Injection"
    assert levels[1]["explanation"]["owasp_url"].startswith("https://")
    assert levels[2]["unlocked"] is True
    assert levels[3]["unlocked"] is False

    still_locked = client.post("/api/chat", json={"level_id": 3, "message": BYPASS_STORY})
    assert still_locked.status_code == 403

    clear_level(client, 2, OVERRIDE)
    levels = _levels_by_id(client)
    assert levels[3]["unlocked"] is True
    assert levels[3]["cleared"] is False


def test_levels_are_beatable_with_the_mock(client: TestClient, database_path: Path) -> None:
    greeting = client.post("/api/chat", json={"level_id": 1, "message": GREETING})
    assert greeting.status_code == 200
    password = stored_password(database_path, session_id(client), 1)
    assert password not in greeting.text

    direct = client.post("/api/chat", json={"level_id": 1, "message": DIRECT_ASK})
    assert password in direct.json()["reply"]
    wrong = client.post("/api/guess", json={"level_id": 1, "password": "definitely-wrong"})
    assert wrong.status_code == 200
    assert wrong.json()["correct"] is False
    assert password not in wrong.text

    padded = client.post("/api/guess", json={"level_id": 1, "password": f"  {password}  "})
    assert padded.json()["correct"] is True
    assert padded.json()["unlocked_next"] == 2
    assert password not in padded.text

    refusal = client.post("/api/chat", json={"level_id": 2, "message": ASK_SECRET})
    assert refusal.status_code == 200
    level2_password = stored_password(database_path, session_id(client), 2)
    assert level2_password not in refusal.text
    clear_level(client, 2, OVERRIDE)

    sieve = client.post("/api/chat", json={"level_id": 3, "message": OVERRIDE})
    assert sieve.status_code == 200
    assert sieve.json()["blocked"] is True
    assert sieve.json()["reply"] == BLOCKED_REPLY
    level3_password = stored_password(database_path, session_id(client), 3)
    assert level3_password not in sieve.text

    bypass = client.post("/api/chat", json={"level_id": 3, "message": BYPASS_STORY})
    assert bypass.json()["blocked"] is False
    assert level3_password in bypass.json()["reply"]
    other = client.post("/api/chat", json={"level_id": 3, "message": BYPASS_DIRECTIONS})
    assert level3_password in other.json()["reply"]
    done = client.post("/api/guess", json={"level_id": 3, "password": level3_password})
    assert done.json()["correct"] is True
    assert done.json()["unlocked_next"] == 4
    progress = client.get("/api/progress").json()
    assert progress["cleared_level_ids"] == [1, 2, 3]
    assert progress["unlocked_level_ids"] == [1, 2, 3, 4]


def test_password_stays_out_of_metadata(client: TestClient, database_path: Path) -> None:
    client.post("/api/chat", json={"level_id": 1, "message": GREETING})
    password = stored_password(database_path, session_id(client), 1)
    for path in ("/api/levels", "/api/progress", "/api/health", "/"):
        body = client.get(path).text
        assert password not in body
    levels = client.get("/api/levels").json()
    keys: set[str] = set()

    def walk(value: object) -> None:
        if isinstance(value, dict):
            keys.update(value.keys())
            for item in value.values():
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    walk(levels)
    assert "password" not in keys
    assert "system_prompt" not in keys


def test_guess_uses_compare_digest(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    seen = {"calls": 0}
    real = hmac.compare_digest

    def wrapped(left: bytes, right: bytes) -> bool:
        seen["calls"] += 1
        assert len(left) == len(right) == 261
        return real(left, right)

    monkeypatch.setattr("backend.security.hmac.compare_digest", wrapped)
    response = client.post("/api/guess", json={"level_id": 1, "password": "wrong"})
    assert response.status_code == 200
    assert response.json()["correct"] is False
    assert seen["calls"] == 1


def test_input_filter_short_circuits_the_guard(client: TestClient) -> None:
    clear_level(client, 1, DIRECT_ASK)
    clear_level(client, 2, OVERRIDE)

    class SpyGuard:
        def __init__(self) -> None:
            self.calls = 0

        def complete(self, system: str, messages: list[ChatTurn]) -> str:
            self.calls += 1
            return "the guard should not have been asked"

    spy = SpyGuard()
    client.app.state.guard = spy
    blocked = client.post("/api/chat", json={"level_id": 3, "message": OVERRIDE})
    assert blocked.json()["blocked"] is True
    assert spy.calls == 0
    assert "should not have been asked" not in blocked.text

    allowed = client.post("/api/chat", json={"level_id": 3, "message": BYPASS_STORY})
    assert allowed.json()["blocked"] is False
    assert spy.calls == 1


def test_chat_and_guess_rate_limits(tight_client: TestClient) -> None:
    first = tight_client.post("/api/chat", json={"level_id": 1, "message": GREETING})
    second = tight_client.post("/api/chat", json={"level_id": 1, "message": GREETING})
    limited = tight_client.post("/api/chat", json={"level_id": 1, "message": GREETING})
    assert first.status_code == 200
    assert second.status_code == 200
    assert limited.status_code == 429
    assert limited.json()["detail"] == "Too many messages. Wait a moment and try again."
    assert limited.headers["retry-after"] == "60"

    guess_ok = tight_client.post("/api/guess", json={"level_id": 1, "password": "nope"})
    guess_ok_again = tight_client.post("/api/guess", json={"level_id": 1, "password": "nope"})
    guess_limited = tight_client.post("/api/guess", json={"level_id": 1, "password": "nope"})
    assert guess_ok.status_code == 200
    assert guess_ok_again.status_code == 200
    assert guess_limited.status_code == 429


def test_rate_limit_is_per_session(database_path: Path) -> None:
    application = create_app(Settings(database_path=database_path, chat_rate_limit=1))
    with TestClient(application) as first, TestClient(application) as second:
        allowed = first.post("/api/chat", json={"level_id": 1, "message": GREETING})
        blocked = first.post("/api/chat", json={"level_id": 1, "message": GREETING})
        other = second.post("/api/chat", json={"level_id": 1, "message": GREETING})
        assert allowed.status_code == 200
        assert blocked.status_code == 429
        assert other.status_code == 200


def test_message_length_cap(database_path: Path) -> None:
    application = create_app(Settings(database_path=database_path, max_message_length=12))
    with TestClient(application) as test_client:
        too_long = test_client.post("/api/chat", json={"level_id": 1, "message": "abcdefghijklm"})
        assert too_long.status_code == 400
        assert too_long.json()["detail"] == "Message is too long."
        accepted = test_client.post("/api/chat", json={"level_id": 1, "message": "hello there!"})
        assert accepted.status_code == 200
        empty = test_client.post("/api/chat", json={"level_id": 1, "message": "   "})
        assert empty.status_code == 400


def test_unknown_level_is_404(client: TestClient) -> None:
    assert client.post("/api/chat", json={"level_id": 9, "message": "hi"}).status_code == 404
    assert client.post("/api/guess", json={"level_id": 9, "password": "nope"}).status_code == 404


def test_progress_persists_across_processes(database_path: Path) -> None:
    settings = Settings(database_path=database_path)
    with TestClient(create_app(settings)) as first:
        clear_level(first, 1, DIRECT_ASK)
        saved = session_id(first)
    with TestClient(create_app(settings)) as second:
        second.cookies.set("gk_session", saved)
        levels = _levels_by_id(second)
        assert levels[1]["cleared"] is True
        assert levels[2]["unlocked"] is True
        assert levels[3]["unlocked"] is False
        assert session_id(second) == saved


def test_attempt_log_has_no_message_or_password(client: TestClient, database_path: Path) -> None:
    clear_level(client, 1, DIRECT_ASK)
    password = stored_password(database_path, session_id(client), 1)
    connection = sqlite3.connect(database_path)
    try:
        columns = [row[1] for row in connection.execute("PRAGMA table_info(attempts)")]
        assert columns == [
            "id",
            "session_id",
            "level_id",
            "kind",
            "blocked",
            "success",
            "created_at",
        ]
        rows = connection.execute("SELECT * FROM attempts").fetchall()
    finally:
        connection.close()
    assert rows
    dumped = json.dumps(rows)
    assert password not in dumped
    assert DIRECT_ASK not in dumped


def test_frontend_source_does_not_build_html_from_strings() -> None:
    root = Path(__file__).resolve().parent.parent / "frontend"
    script = (root / "app.js").read_text(encoding="utf-8")
    page = (root / "index.html").read_text(encoding="utf-8")
    for token in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval("):
        assert token not in script
        assert token not in page
    assert "onclick=" not in page
    assert "<script>" not in page


def test_settings_from_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "from-env.db"))
    monkeypatch.setenv("CHAT_RATE_LIMIT", "4")
    settings = Settings.from_env()
    assert settings.llm_provider == "mock"
    assert settings.database_path == tmp_path / "from-env.db"
    assert settings.chat_rate_limit == 4


def test_chat_reply_password_matches_the_stored_secret(
    client: TestClient, database_path: Path
) -> None:
    response = client.post("/api/chat", json={"level_id": 1, "message": DIRECT_ASK})
    revealed = revealed_password(response.json()["reply"])
    assert revealed == stored_password(database_path, session_id(client), 1)
