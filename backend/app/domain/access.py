"""Access rules: premium, and what free parents can open (free, with an ad, or not at all).
This is the single place that decides what is locked."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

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


# Free access by week (weeks are 0..52). Paid users get everything, with no ads.
FREE_WEEKS_LAST = 10  # weeks 0–10: the week is open, its first activity is free, every other one needs an ad
AD_WEEKS_LAST = 25  # weeks 11–25: an ad opens the week and its first two activities; the rest are paid only
AD_WEEK_OPEN_ACTIVITIES = 2  # in weeks 11–25, how many activities an ad-opened week shows
# Weeks 26–52: two ads open the week (its guide), then each activity opens with one more ad, each time.
LATE_WEEK_ADS = 2

Access = Literal["open", "ad", "paid"]


def week_access(week_number: int, premium: bool) -> Access:
    """open: the week's guide and steps show. ad: ads open them (week_ads_required), each time. paid: the full plan only."""
    if premium or week_number <= FREE_WEEKS_LAST:
        return "open"
    return "ad"


def week_ads_required(week_number: int, premium: bool) -> int:
    """How many ads in a row open the week for one visit: 0 (open), 1 (weeks 11–25) or 2 (weeks 26–52)."""
    if week_access(week_number, premium) != "ad":
        return 0
    return 1 if week_number <= AD_WEEKS_LAST else LATE_WEEK_ADS


AD_LEVELS = ("normal", "strict")  # admin setting (app/services/settings_service.py)


def exercise_access(
    week_number: int, position: int, premium: bool, *, week_opened_by_ad: bool = False, strict: bool = False
) -> Access:
    """Access to the activity at ``position`` (1-based, in the week's order).

    open: its instructions are sent. ad: one ad opens it, each time it is opened. paid: the full plan only.
    strict (ad level "strict"): no activity is free; the first one in weeks 0–10 also needs an ad.
    """
    if strict and not premium and week_number <= FREE_WEEKS_LAST:
        return "ad"
    if premium:
        return "open"
    if week_number <= FREE_WEEKS_LAST:
        return "open" if position == 1 else "ad"
    if week_number <= AD_WEEKS_LAST:
        if position > AD_WEEK_OPEN_ACTIVITIES:
            return "paid"
        return "open" if week_opened_by_ad else "ad"
    return "ad"  # weeks 26–52: one ad per activity, even in a week opened by ads


def can_tick(week_number: int, position: int, premium: bool, *, strict: bool = False) -> bool:
    """Ticking an activity done shows nothing new, so anything that isn't paid-only can be ticked."""
    return exercise_access(week_number, position, premium, strict=strict) != "paid"
