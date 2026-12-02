"""Which refresh tokens a password reset ends (pure, no database)."""

from datetime import datetime, timezone

from app.security import session_still_valid

RESET = datetime(2026, 12, 2, 12, 0, 0, 500_000, tzinfo=timezone.utc)
RESET_MS = int(RESET.timestamp() * 1000)


def test_no_reset_keeps_every_token():
    assert session_still_valid({"iat": 1}, None)


def test_tokens_from_before_the_reset_are_refused_and_later_ones_kept():
    assert not session_still_valid({"iat": RESET_MS // 1000, "iat_ms": RESET_MS - 1}, RESET)
    assert session_still_valid({"iat": RESET_MS // 1000, "iat_ms": RESET_MS}, RESET)


def test_older_tokens_without_milliseconds_use_whole_seconds():
    assert not session_still_valid({"iat": RESET_MS // 1000}, RESET)  # same second, before the reset's half second
    assert session_still_valid({"iat": RESET_MS // 1000 + 1}, RESET)
    assert not session_still_valid({}, RESET)
