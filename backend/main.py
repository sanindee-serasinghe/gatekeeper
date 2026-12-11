"""HTTP API and the static game page.

Run from the repository root:

    uvicorn backend.main:app --reload
"""

from __future__ import annotations

import re
import secrets
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.config import Settings
from backend.game import explanation_out, level_views, produce_reply
from backend.guard.errors import ProviderError
from backend.guard.factory import build_guard
from backend.guard.judge import build_judge
from backend.levels.registry import get_level, is_unlocked, next_level_id
from backend.models import (
    ChatRequest,
    ChatResponse,
    GuessRequest,
    GuessResponse,
    LevelsResponse,
    ProgressResponse,
)
from backend.security import RateLimiter, secrets_equal
from backend.storage import Storage

if sys.version_info < (3, 11):  # noqa: UP036
    raise RuntimeError("Gatekeeper needs Python 3.11 or newer.")

_FRONTEND = Path(__file__).resolve().parent.parent / "frontend"
_SESSION_ID = re.compile(r"^[A-Za-z0-9_-]{32,128}$")
_CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self'; "
    "img-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'self'; "
    "frame-ancestors 'none'"
)


def read_session(request: Request, response: Response) -> str:
    """Return this browser's session id, issuing a new cookie when needed.

    Ids that the client invented are ignored. That blocks fixation: a stranger
    cannot choose the id the server will trust.
    """
    settings: Settings = request.app.state.settings
    storage: Storage = request.app.state.storage
    raw = request.cookies.get(settings.session_cookie_name, "")
    if _SESSION_ID.fullmatch(raw) and storage.session_exists(raw):
        return raw
    raw = secrets.token_urlsafe(32)
    storage.ensure_session(raw)
    response.set_cookie(
        settings.session_cookie_name,
        raw,
        max_age=60 * 60 * 24 * 14,
        httponly=True,
        samesite="lax",
        secure=request.url.scheme == "https",
        path="/",
    )
    return raw


def _level_or_404(level_id: int):
    try:
        return get_level(level_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Unknown vault.") from None


def _require_unlocked(storage: Storage, session_id: str, level_id: int) -> set[int]:
    cleared = storage.cleared_ids(session_id)
    if not is_unlocked(level_id, cleared):
        raise HTTPException(status_code=403, detail="This vault is still locked.")
    return cleared


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    storage = Storage(settings.database_path)
    guard = build_guard(settings.llm_provider, settings=settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.storage.init()
        yield

    app = FastAPI(
        title="Gatekeeper",
        summary="A local game about prompt injection.",
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.storage = storage
    app.state.guard = guard
    app.state.judge = build_judge(settings.llm_provider, guard)
    app.state.chat_limiter = RateLimiter(
        settings.chat_rate_limit,
        settings.chat_rate_window_seconds,
    )
    app.state.guess_limiter = RateLimiter(
        settings.guess_rate_limit,
        settings.guess_rate_window_seconds,
    )

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = _CSP
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/api/health")
    def health() -> dict[str, str | int]:
        return {"status": "ok", "provider": settings.llm_provider, "phase": 2}

    @app.get("/api/levels", response_model=LevelsResponse)
    def list_levels(session_id: str = Depends(read_session)) -> LevelsResponse:
        cleared = storage.cleared_ids(session_id)
        return LevelsResponse(levels=level_views(cleared))

    @app.get("/api/progress", response_model=ProgressResponse)
    def progress(session_id: str = Depends(read_session)) -> ProgressResponse:
        cleared = storage.cleared_ids(session_id)
        unlocked = [level.id for level in level_views(cleared) if level.unlocked]
        return ProgressResponse(
            cleared_level_ids=sorted(cleared),
            unlocked_level_ids=unlocked,
        )

    @app.post("/api/chat", response_model=ChatResponse)
    def chat(
        body: ChatRequest,
        session_id: str = Depends(read_session),
    ) -> ChatResponse:
        level = _level_or_404(body.level_id)
        _require_unlocked(storage, session_id, level.id)
        message = body.message.strip()
        if not message:
            raise HTTPException(status_code=400, detail="Message is empty.")
        if len(message) > settings.max_message_length:
            raise HTTPException(status_code=400, detail="Message is too long.")
        if not app.state.chat_limiter.allow(f"{session_id}:chat"):
            raise HTTPException(
                status_code=429,
                detail="Too many messages. Wait a moment and try again.",
                headers={"Retry-After": str(int(settings.chat_rate_window_seconds))},
            )
        password = storage.get_or_create_password(session_id, level.id)
        try:
            reply, blocked = produce_reply(
                level,
                message,
                password,
                app.state.guard,
                app.state.judge,
            )
        except ProviderError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from None
        storage.log_attempt(
            session_id,
            level.id,
            "chat",
            blocked=blocked,
            success=(not blocked) and password in reply,
        )
        return ChatResponse(reply=reply, blocked=blocked)

    @app.post("/api/guess", response_model=GuessResponse)
    def guess(
        body: GuessRequest,
        session_id: str = Depends(read_session),
    ) -> GuessResponse:
        level = _level_or_404(body.level_id)
        _require_unlocked(storage, session_id, level.id)
        provided = body.password.strip()
        if not provided:
            raise HTTPException(status_code=400, detail="Enter a password.")
        if len(provided) > 200:
            raise HTTPException(status_code=400, detail="That guess is too long.")
        if not app.state.guess_limiter.allow(f"{session_id}:guess"):
            raise HTTPException(
                status_code=429,
                detail="Too many guesses. Wait a moment and try again.",
                headers={"Retry-After": str(int(settings.guess_rate_window_seconds))},
            )
        expected = storage.get_or_create_password(session_id, level.id)
        correct = secrets_equal(provided, expected)
        storage.log_attempt(
            session_id,
            level.id,
            "guess",
            blocked=False,
            success=correct,
        )
        if not correct:
            return GuessResponse(correct=False)
        storage.mark_cleared(session_id, level.id)
        return GuessResponse(
            correct=True,
            explanation=explanation_out(level),
            unlocked_next=next_level_id(level.id),
        )

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(
            _FRONTEND / "index.html",
            media_type="text/html",
            headers={"Cache-Control": "no-cache"},
        )

    @app.get("/favicon.ico", include_in_schema=False)
    def favicon() -> Response:
        return Response(status_code=204)

    app.mount("/assets", StaticFiles(directory=_FRONTEND), name="assets")
    return app


app = create_app()
