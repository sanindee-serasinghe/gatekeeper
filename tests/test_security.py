"""Password comparison and the rate-limit window."""

from __future__ import annotations

import hmac

from backend.security import RateLimiter, generate_password, secrets_equal


def test_generate_password_shape() -> None:
    password = generate_password()
    assert len(password.split("-", 1)[1]) == 6


def test_secrets_equal_matches_only_the_same_string() -> None:
    assert secrets_equal("cedar-abc123", "cedar-abc123") is True
    assert secrets_equal("cedar-abc123", "cedar-abc124") is False
    assert secrets_equal("short", "cedar-abc123") is False
    assert secrets_equal("", "cedar-abc123") is False
    assert secrets_equal("ab", "ab\x00") is False
    assert secrets_equal("ab", "ab ") is False


def test_comparison_uses_compare_digest_on_fixed_length_digests(monkeypatch) -> None:
    seen: list[tuple[int, int]] = []
    real = hmac.compare_digest

    def wrapped(left: bytes, right: bytes) -> bool:
        seen.append((len(left), len(right)))
        return real(left, right)

    monkeypatch.setattr("backend.security.hmac.compare_digest", wrapped)
    assert secrets_equal("nope", "cedar-abc123") is False
    assert secrets_equal("cedar-abc123", "cedar-abc123") is True
    assert seen == [(261, 261), (261, 261)]


def test_rate_limiter_slides_the_window() -> None:
    now = [0.0]
    limiter = RateLimiter(2, 60, clock=lambda: now[0])
    assert limiter.allow("session-a") is True
    assert limiter.allow("session-a") is True
    assert limiter.allow("session-a") is False
    assert limiter.allow("session-b") is True
    now[0] = 60.0
    assert limiter.allow("session-a") is True
