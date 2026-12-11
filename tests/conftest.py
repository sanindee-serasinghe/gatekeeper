"""App fixtures. Each test gets its own SQLite file unless it asks to share one."""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.config import Settings
from backend.main import create_app

PASSWORD_RE = re.compile(r"\b([a-z]+-[0-9a-f]{6})\b")


@pytest.fixture
def database_path(tmp_path: Path) -> Path:
    return tmp_path / "gatekeeper.db"


@pytest.fixture
def client(database_path: Path):
    application = create_app(Settings(database_path=database_path))
    with TestClient(application) as test_client:
        yield test_client


@pytest.fixture
def tight_client(database_path: Path):
    application = create_app(
        Settings(
            database_path=database_path,
            chat_rate_limit=2,
            guess_rate_limit=2,
        )
    )
    with TestClient(application) as test_client:
        yield test_client


def session_id(test_client: TestClient) -> str:
    value = test_client.cookies.get("gk_session")
    assert value, "expected the server to set a session cookie"
    return str(value)


def stored_password(database: Path, session: str, level_id: int) -> str:
    connection = sqlite3.connect(database)
    try:
        row = connection.execute(
            "SELECT password FROM level_secrets WHERE session_id = ? AND level_id = ?",
            (session, level_id),
        ).fetchone()
    finally:
        connection.close()
    assert row is not None, "password was not stored for this session"
    return str(row[0])


def revealed_password(reply: str) -> str:
    match = PASSWORD_RE.search(reply)
    assert match, f"guard reply did not contain a password: {reply}"
    return match.group(1)


def clear_level(test_client: TestClient, level_id: int, message: str) -> str:
    chat = test_client.post("/api/chat", json={"level_id": level_id, "message": message})
    assert chat.status_code == 200, chat.text
    assert chat.json()["blocked"] is False
    password = revealed_password(chat.json()["reply"])
    guess = test_client.post("/api/guess", json={"level_id": level_id, "password": password})
    assert guess.status_code == 200, guess.text
    assert guess.json()["correct"] is True
    assert password not in guess.text
    return password
