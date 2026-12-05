"""Baby profile service. It turns ORM rows plus the age domain into API shapes."""

from __future__ import annotations

from contextvars import ContextVar
from datetime import date, datetime, timezone

from fastapi import HTTPException, status
from app.fs import FsSession

from app.domain.age import AgeInputError, InfantAge, WeekDay, compute_infant_age
from app.domain.notifications import zone
from app.i18n import DEFAULT
from app.i18n.messages import msg, week_day_label
from app.models import Baby, User
from app.schemas.baby import AgeWeekDay, BabyAge, BabyCreate, BabyOut, BabyUpdate


# The caller's IANA time zone for this request (the app sends it as X-Timezone; see app/main.py).
# Ages, the active week and the daily plan roll over at the parent's local midnight, not at UTC midnight.
request_timezone: ContextVar[str | None] = ContextVar("request_timezone", default=None)


def today_local() -> date:
    """Today's date for the current request's parent (UTC when the app didn't say)."""
    return datetime.now(timezone.utc).astimezone(zone(request_timezone.get())).date()


def today_utc() -> date:
    return datetime.now(timezone.utc).date()


def infant_age(baby: Baby, today: date | None = None) -> InfantAge:
    return compute_infant_age(
        birth_date=baby.birth_date,
        today=today or today_local(),
        is_premature=baby.is_premature,
        expected_due_date=baby.expected_due_date,
        gestational_weeks_at_birth=baby.gestational_weeks_at_birth,
    )


def _wd(wd: WeekDay, locale: str) -> AgeWeekDay:
    return AgeWeekDay(weeks=wd.weeks, days=wd.days, label=week_day_label(locale, wd.weeks, wd.days))


def _adjusted_note(age: InfantAge, locale: str) -> str | None:
    if age.adjusted is None:
        return None
    chrono = week_day_label(locale, age.chronological.weeks, age.chronological.days)
    if age.before_due_date:
        return msg(locale, "adjusted_before", chrono=chrono)
    return msg(locale, "adjusted_after", chrono=chrono,
               adjusted=week_day_label(locale, age.adjusted.weeks, age.adjusted.days))


def to_baby_age(age: InfantAge, locale: str = DEFAULT) -> BabyAge:
    return BabyAge(
        chronological=_wd(age.chronological, locale),
        adjusted=_wd(age.adjusted, locale) if age.adjusted else None,
        active_week=age.active_week,
        day_in_week=age.day_in_week,
        is_adjusted=age.is_adjusted,
        curriculum_complete=age.curriculum_complete,
        adjusted_note=_adjusted_note(age, locale),
    )


def to_baby_out(baby: Baby, locale: str = DEFAULT) -> BabyOut:
    return BabyOut.model_validate(
        {**{c: getattr(baby, c) for c in BabyOut.model_fields if c != "age"}, "age": to_baby_age(infant_age(baby), locale)}
    )


def _validate_age_inputs(baby: Baby) -> None:
    try:
        infant_age(baby)
    except AgeInputError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc))


async def list_babies(session: FsSession, user: User) -> list[Baby]:
    return sorted(await session.find(Baby, user_id=user.id), key=lambda b: b.id)


async def create_baby(session: FsSession, user: User, data: BabyCreate) -> Baby:
    baby = Baby(user_id=user.id, **data.model_dump())
    if not baby.is_premature:
        baby.expected_due_date = None
        baby.gestational_weeks_at_birth = None
    _validate_age_inputs(baby)
    session.add(baby)
    await session.commit()
    await session.refresh(baby)
    return baby


async def update_baby(session: FsSession, baby: Baby, data: BabyUpdate) -> Baby:
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(baby, field, value)
    if not baby.is_premature:
        baby.expected_due_date = None
        baby.gestational_weeks_at_birth = None
    _validate_age_inputs(baby)
    baby.push_due_at = datetime.now(timezone.utc)  # the age may have changed: the worker re-plans its pushes
    await session.commit()
    await session.refresh(baby)
    return baby
