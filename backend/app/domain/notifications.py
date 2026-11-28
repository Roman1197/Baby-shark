"""Push notification rules: events, dedup keys, quiet hours and the deep-link data contract.

Pure functions (no database, no FCM). The delivery engine (app/services/push_service.py) and the worker
use these. The app parses the same data keys in kmp-app/.../push/PushDeepLinkParser.kt.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.domain.age import MAX_WEEK

MIN_WEEK = 0

# Events
BABY_WEEK_ADVANCED = "baby_week_advanced"
DAILY_PLAN_READY = "daily_plan_ready"
TRIAL_ENDING_SOON = "trial_ending_soon"
ADMIN_TEST = "admin_test"

# Deep-link routes (the "route" data key)
ROUTE_TODAY = "today"
ROUTE_ROADMAP = "roadmap"
ROUTE_WEEK_DETAIL = "week_detail"
ROUTES = (ROUTE_TODAY, ROUTE_ROADMAP, ROUTE_WEEK_DETAIL)

# Android notification channels (created by the app; see MainActivity / BabySharkMessagingService)
CHANNEL_WEEKLY = "weekly_stage"
CHANNEL_DAILY = "daily_plan"
CHANNEL_GENERAL = "general"
EVENT_CHANNEL = {BABY_WEEK_ADVANCED: CHANNEL_WEEKLY, DAILY_PLAN_READY: CHANNEL_DAILY}

# The daily plan notification goes out at or after this local hour (and outside quiet hours).
DAILY_PLAN_LOCAL_HOUR = 9
# The daily push is spread over 09:00–09:44 local time: each baby gets a fixed minute in that window, so
# 100k parents don't all open the app in the same minute.
DAILY_PLAN_SPREAD_MINUTES = 45

DEFAULT_QUIET_START = time(21, 30)
DEFAULT_QUIET_END = time(8, 30)
DEFAULT_TIMEZONE = "UTC"

# Delivery statuses. FINAL ones are never retried; the others are retried on the next worker pass
# (for example a notification held back by quiet hours goes out once they end).
SENT = "sent"
FAILED = "failed"
PENDING = "pending"
SKIPPED_QUIET_HOURS = "skipped_quiet_hours"
SKIPPED_DISABLED = "skipped_disabled"
FINAL_STATUSES = frozenset({SENT, SKIPPED_DISABLED})

# FCM error codes that mean the token will never work again.
INVALID_TOKEN_CODES = frozenset({"UNREGISTERED", "NOT_FOUND"})


def valid_week(week: int) -> bool:
    return MIN_WEEK <= week <= MAX_WEEK


def week_advanced_key(baby_id: int, week: int) -> str:
    if not valid_week(week):
        raise ValueError(f"week {week} is outside 0..{MAX_WEEK}")
    return f"{BABY_WEEK_ADVANCED}:{baby_id}:week_{week}"


def daily_plan_key(baby_id: int, local_date: str) -> str:
    return f"{DAILY_PLAN_READY}:{baby_id}:{local_date}"


def daily_plan_due(local: datetime | time, baby_id: int) -> bool:
    """True once the baby's daily-plan minute (09:00 + baby_id mod 45) has passed, in local time."""
    t = local.time() if isinstance(local, datetime) else local
    slot = DAILY_PLAN_LOCAL_HOUR * 60 + baby_id % DAILY_PLAN_SPREAD_MINUTES
    return t.hour * 60 + t.minute >= slot


def trial_ending_key(user_id: int, expires_on: str) -> str:
    return f"{TRIAL_ENDING_SOON}:user_{user_id}:{expires_on}"


def zone(name: str | None) -> ZoneInfo:
    """The parent's time zone; unknown names fall back to UTC instead of failing the worker."""
    try:
        return ZoneInfo(name or DEFAULT_TIMEZONE)
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo(DEFAULT_TIMEZONE)


def is_valid_timezone(name: str) -> bool:
    try:
        ZoneInfo(name)
        return True
    except (ZoneInfoNotFoundError, ValueError):
        return False


def local_now(now_utc: datetime, tz_name: str | None) -> datetime:
    if now_utc.tzinfo is None:
        now_utc = now_utc.replace(tzinfo=timezone.utc)
    return now_utc.astimezone(zone(tz_name))


def in_quiet_hours(local: time, start: time, end: time) -> bool:
    """True inside [start, end). The window may wrap midnight (21:30–08:30). start == end means no quiet hours."""
    local = local.replace(second=0, microsecond=0, tzinfo=None)
    if start == end:
        return False
    if start < end:
        return start <= local < end
    return local >= start or local < end


@dataclass(frozen=True)
class Gate:
    status: str | None  # None = send now; otherwise the skip status to record

    @property
    def send(self) -> bool:
        return self.status is None


def gate(*, enabled: bool, local: time, quiet_start: time, quiet_end: time, respect_quiet_hours: bool = True) -> Gate:
    """Decide whether a notification may go out now: preferences first, then quiet hours."""
    if not enabled:
        return Gate(SKIPPED_DISABLED)
    if respect_quiet_hours and in_quiet_hours(local, quiet_start, quiet_end):
        return Gate(SKIPPED_QUIET_HOURS)
    return Gate(None)


def deep_link_data(
    *, route: str, event_type: str, event_id: str, baby_id: int | None = None, week_number: int | None = None
) -> dict[str, str]:
    """FCM `data` payload. Every value is a string (FCM requires it). week_number is always 0..52."""
    if route not in ROUTES:
        raise ValueError(f"unknown route {route!r}")
    if route == ROUTE_WEEK_DETAIL and (baby_id is None or week_number is None):
        raise ValueError("week_detail needs baby_id and week_number")
    if week_number is not None and not valid_week(week_number):
        raise ValueError(f"week_number {week_number} is outside 0..{MAX_WEEK}")
    data = {"route": route, "event_type": event_type, "event_id": event_id}
    if baby_id is not None:
        data["baby_id"] = str(baby_id)
    if week_number is not None:
        data["week_number"] = str(week_number)
    return data
