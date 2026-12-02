"""Daily care log and calendar rules: what a care entry may hold, and how entries fall into the parent's days.

Pure standard library, like the other domain modules. Routers and services call these; nothing else decides
what a valid feeding, diaper, sleep, play, mood or health entry is.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date, datetime, time, timedelta
from typing import Iterable
from zoneinfo import ZoneInfo

CARE_KINDS = ("feeding", "diaper", "sleep", "play", "mood", "health")
FEEDING_METHODS = ("breast", "bottle", "solids")
BREAST_SIDES = ("left", "right", "both")
DIAPER_TYPES = ("wet", "dirty", "both")
MOODS = ("happy", "calm", "fussy", "crying")

MAX_NOTE = 500
MAX_AMOUNT_ML = 1000
# Entries with an end time, and the longest each may last.
MAX_DURATION = {"sleep": timedelta(hours=16), "feeding": timedelta(hours=3), "play": timedelta(hours=3)}
# A phone clock a little ahead of the server's is not an entry "in the future".
FUTURE_SLACK = timedelta(minutes=10)
MAX_RANGE_DAYS = 62  # the longest calendar range one request may ask for (two months)


class CareInputError(ValueError):
    """The entry can't be saved as given; the message says why (shown to API clients as a 422)."""


@dataclass(frozen=True, slots=True)
class CareEntry:
    kind: str
    started_at: datetime
    ended_at: datetime | None = None
    feeding_method: str | None = None
    breast_side: str | None = None
    amount_ml: int | None = None
    diaper: str | None = None
    mood: str | None = None
    note: str = ""

    @property
    def minutes(self) -> int:
        if self.ended_at is None:
            return 0
        return max(0, int((self.ended_at - self.started_at).total_seconds() // 60))


def check_entry(e: CareEntry, *, birth_date: date, now: datetime) -> CareEntry:
    """The entry with the fields its kind doesn't use cleared, or CareInputError."""
    if e.kind not in CARE_KINDS:
        raise CareInputError(f"kind must be one of {', '.join(CARE_KINDS)}")
    for name, ts in (("started_at", e.started_at), ("ended_at", e.ended_at)):
        if ts is not None and ts.tzinfo is None:
            raise CareInputError(f"{name} needs a time zone")
    if e.started_at > now + FUTURE_SLACK:
        raise CareInputError("started_at can't be in the future")
    # A day of slack: the birth date is a local date, the times are absolute.
    if e.started_at.date() < birth_date - timedelta(days=1):
        raise CareInputError("started_at can't be before the baby was born")

    ended_at = e.ended_at if e.kind in MAX_DURATION else None
    if ended_at is not None:
        if ended_at < e.started_at:
            raise CareInputError("ended_at must be after started_at")
        if ended_at > now + FUTURE_SLACK:
            raise CareInputError("ended_at can't be in the future")
        if ended_at - e.started_at > MAX_DURATION[e.kind]:
            hours = int(MAX_DURATION[e.kind].total_seconds() // 3600)
            raise CareInputError(f"a {e.kind} entry can last at most {hours} hours")

    note = (e.note or "").strip()
    if len(note) > MAX_NOTE:
        raise CareInputError(f"note can be at most {MAX_NOTE} characters")

    method = side = amount = diaper = mood = None
    if e.kind == "feeding":
        if e.feeding_method not in FEEDING_METHODS:
            raise CareInputError(f"feeding_method must be one of {', '.join(FEEDING_METHODS)}")
        method = e.feeding_method
        if method == "breast":
            if e.breast_side is not None and e.breast_side not in BREAST_SIDES:
                raise CareInputError(f"breast_side must be one of {', '.join(BREAST_SIDES)}")
            side = e.breast_side
        elif e.amount_ml is not None:
            if not 1 <= e.amount_ml <= MAX_AMOUNT_ML:
                raise CareInputError(f"amount_ml must be between 1 and {MAX_AMOUNT_ML}")
            amount = e.amount_ml
    elif e.kind == "diaper":
        if e.diaper not in DIAPER_TYPES:
            raise CareInputError(f"diaper must be one of {', '.join(DIAPER_TYPES)}")
        diaper = e.diaper
    elif e.kind == "mood":
        if e.mood not in MOODS:
            raise CareInputError(f"mood must be one of {', '.join(MOODS)}")
        mood = e.mood
    elif e.kind == "health" and not note:
        raise CareInputError("a health entry needs a note")

    return replace(e, ended_at=ended_at, feeding_method=method, breast_side=side, amount_ml=amount,
                   diaper=diaper, mood=mood, note=note)


def check_range(start: date, end: date) -> None:
    if end < start:
        raise CareInputError("end must be on or after start")
    if (end - start).days + 1 > MAX_RANGE_DAYS:
        raise CareInputError(f"a calendar range can cover at most {MAX_RANGE_DAYS} days")


def range_bounds(start: date, end: date, tz: ZoneInfo) -> tuple[datetime, datetime]:
    """The absolute times from the parent's local midnight starting ``start`` to the one after ``end``."""
    return (datetime.combine(start, time.min, tz), datetime.combine(end + timedelta(days=1), time.min, tz))


def local_day(ts: datetime, tz: ZoneInfo) -> date:
    """The parent's calendar day an absolute time falls on."""
    return ts.astimezone(tz).date()


@dataclass(frozen=True, slots=True)
class DaySummary:
    feedings: int
    diapers: int
    sleep_minutes: int
    activities: int


def day_summary(entries: Iterable[CareEntry], activities: int) -> DaySummary:
    """Totals for one day. Each entry counts on the day it started, sleep by its whole length."""
    entries = list(entries)
    return DaySummary(
        feedings=sum(e.kind == "feeding" for e in entries),
        diapers=sum(e.kind == "diaper" for e in entries),
        sleep_minutes=sum(e.minutes for e in entries if e.kind == "sleep"),
        activities=activities,
    )
