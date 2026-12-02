"""Premium-access rules. This is the single place that decides what is locked."""

from __future__ import annotations

from collections.abc import Iterable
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


def is_week_locked(*, exercise_free_flags: Iterable[bool], premium: bool) -> bool:
    """A week with any paid activity is locked as a whole for parents without premium: they see its title and
    summary, not its steps or activities, so the plan can't be read without opening the activities."""
    return not premium and any(not free for free in exercise_free_flags)
