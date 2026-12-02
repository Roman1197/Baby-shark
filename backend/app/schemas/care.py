"""Contracts for the Calendar tab: daily care entries and the calendar of care entries plus completed activities.

Field rules (which fields each kind uses, limits) live in app/domain/care.py; these shapes only carry them.
"""

from datetime import date, datetime
from typing import Literal

from pydantic import AwareDatetime, BaseModel, Field

from app.schemas.common import ApiModel, Domain

CareKind = Literal["feeding", "diaper", "sleep", "play", "mood", "health"]
FeedingMethod = Literal["breast", "bottle", "solids"]
BreastSide = Literal["left", "right", "both"]
DiaperType = Literal["wet", "dirty", "both"]
Mood = Literal["happy", "calm", "fussy", "crying"]


class CareLogCreate(BaseModel):
    kind: CareKind
    started_at: AwareDatetime
    ended_at: AwareDatetime | None = None  # sleep, feeding and play only
    feeding_method: FeedingMethod | None = None  # feeding: required
    breast_side: BreastSide | None = None  # breast feeding only
    amount_ml: int | None = Field(default=None, ge=1, le=1000)  # bottle or solids only
    diaper: DiaperType | None = None  # diaper: required
    mood: Mood | None = None  # mood: required
    note: str = Field(default="", max_length=500)  # health: required
    # Set by the app for entries saved offline: sending the same entry twice keeps one.
    client_id: str | None = Field(default=None, min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")


class CareLogUpdate(BaseModel):
    """PATCH: only the fields that are sent change; send null to clear an optional field."""

    kind: CareKind | None = None
    started_at: AwareDatetime | None = None
    ended_at: AwareDatetime | None = None
    feeding_method: FeedingMethod | None = None
    breast_side: BreastSide | None = None
    amount_ml: int | None = Field(default=None, ge=1, le=1000)
    diaper: DiaperType | None = None
    mood: Mood | None = None
    note: str | None = Field(default=None, max_length=500)


class CareLogOut(ApiModel):
    id: int
    kind: CareKind
    started_at: datetime
    ended_at: datetime | None
    feeding_method: FeedingMethod | None
    breast_side: BreastSide | None
    amount_ml: int | None
    diaper: DiaperType | None
    mood: Mood | None
    note: str
    updated_at: datetime


class CalendarExercise(BaseModel):
    """An activity the parent marked done, on the day they marked it."""

    exercise_id: int
    week_number: int
    title: str
    domain: Domain
    duration_minutes: int
    completed_at: datetime


class CalendarDay(BaseModel):
    date: date
    exercises: list[CalendarExercise]
    care: list[CareLogOut]  # in time order
    feedings: int
    diapers: int
    sleep_minutes: int
    activities: int


class CalendarResponse(BaseModel):
    baby_id: int
    start: date
    end: date
    timezone: str  # the zone the days were cut in (the app's X-Timezone)
    days: list[CalendarDay]  # every day from start to end, empty ones included
