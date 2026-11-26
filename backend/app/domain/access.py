"""Premium-access rules. This is the single place that decides what is locked."""

from __future__ import annotations

from datetime import datetime, timezone

PREMIUM_STATUSES = frozenset({"trial", "active"})


def has_premium(status: str | None, expires_at: datetime | None, now: datetime | None = None) -> bool:
    if status not in PREMIUM_STATUSES:
        return False
    if expires_at is None:
        return True
    now = now or datetime.now(timezone.utc)
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    return expires_at > now


def can_view_exercise(*, is_free_preview: bool, premium: bool) -> bool:
    return premium or is_free_preview
