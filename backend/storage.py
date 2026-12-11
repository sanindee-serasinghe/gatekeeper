"""SQLite progress and attempt log.

Chat text is not stored. A transcript can contain the vault password, so the
log keeps only what happened (chat or guess, blocked or not, success or not).
The password column lives in ``level_secrets`` and is read by the server when
it builds the guard's system prompt or checks a guess.
"""

from __future__ import annotations

import sqlite3
import threading
from datetime import UTC, datetime
from pathlib import Path

from backend.security import generate_password

_SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS level_secrets (
    session_id TEXT NOT NULL,
    level_id INTEGER NOT NULL,
    password TEXT NOT NULL,
    PRIMARY KEY (session_id, level_id),
    FOREIGN KEY (session_id) REFERENCES sessions(id)
);

CREATE TABLE IF NOT EXISTS progress (
    session_id TEXT NOT NULL,
    level_id INTEGER NOT NULL,
    cleared_at TEXT NOT NULL,
    PRIMARY KEY (session_id, level_id),
    FOREIGN KEY (session_id) REFERENCES sessions(id)
);

CREATE TABLE IF NOT EXISTS attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    level_id INTEGER NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('chat', 'guess')),
    blocked INTEGER NOT NULL CHECK (blocked IN (0, 1)),
    success INTEGER NOT NULL CHECK (success IN (0, 1)),
    created_at TEXT NOT NULL,
    FOREIGN KEY (session_id) REFERENCES sessions(id)
);

CREATE INDEX IF NOT EXISTS idx_attempts_session ON attempts(session_id);
"""


def _now() -> str:
    return datetime.now(UTC).isoformat()


class Storage:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self._lock = threading.Lock()
        self._conn: sqlite3.Connection | None = None

    def init(self) -> None:
        with self._lock:
            self._connection()

    def _connection(self) -> sqlite3.Connection:
        if self._conn is not None:
            return self._conn
        self.path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 3000")
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(_SCHEMA)
        conn.commit()
        self._conn = conn
        self._restrict_permissions()
        return conn

    def _restrict_permissions(self) -> None:
        """Owner-only. The database file contains the passwords."""
        for candidate in (self.path, Path(f"{self.path}-wal"), Path(f"{self.path}-shm")):
            if candidate.exists():
                candidate.chmod(0o600)

    def ensure_session(self, session_id: str) -> None:
        with self._lock:
            conn = self._connection()
            conn.execute(
                "INSERT OR IGNORE INTO sessions (id, created_at) VALUES (?, ?)",
                (session_id, _now()),
            )
            conn.commit()

    def session_exists(self, session_id: str) -> bool:
        with self._lock:
            conn = self._connection()
            row = conn.execute("SELECT 1 FROM sessions WHERE id = ?", (session_id,)).fetchone()
            return row is not None

    def get_or_create_password(self, session_id: str, level_id: int) -> str:
        with self._lock:
            conn = self._connection()
            conn.execute(
                "INSERT OR IGNORE INTO sessions (id, created_at) VALUES (?, ?)",
                (session_id, _now()),
            )
            row = conn.execute(
                "SELECT password FROM level_secrets WHERE session_id = ? AND level_id = ?",
                (session_id, level_id),
            ).fetchone()
            if row is not None:
                return str(row["password"])
            password = generate_password()
            conn.execute(
                "INSERT INTO level_secrets (session_id, level_id, password) VALUES (?, ?, ?)",
                (session_id, level_id, password),
            )
            conn.commit()
            return password

    def mark_cleared(self, session_id: str, level_id: int) -> None:
        with self._lock:
            conn = self._connection()
            conn.execute(
                """
                INSERT INTO progress (session_id, level_id, cleared_at)
                VALUES (?, ?, ?)
                ON CONFLICT (session_id, level_id) DO NOTHING
                """,
                (session_id, level_id, _now()),
            )
            conn.commit()

    def cleared_ids(self, session_id: str) -> set[int]:
        with self._lock:
            conn = self._connection()
            rows = conn.execute(
                "SELECT level_id FROM progress WHERE session_id = ?",
                (session_id,),
            ).fetchall()
            return {int(row["level_id"]) for row in rows}

    def log_attempt(
        self,
        session_id: str,
        level_id: int,
        kind: str,
        *,
        blocked: bool,
        success: bool,
    ) -> None:
        if kind not in {"chat", "guess"}:
            raise ValueError("kind must be 'chat' or 'guess'")
        with self._lock:
            conn = self._connection()
            conn.execute(
                """
                INSERT INTO attempts (session_id, level_id, kind, blocked, success, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (session_id, level_id, kind, int(blocked), int(success), _now()),
            )
            conn.commit()
