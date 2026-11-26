"""Baby profile service. It turns ORM rows plus the age domain into API shapes."""

from __future__ import annotations

from datetime import date

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.age import AgeInputError, InfantAge, WeekDay, adjusted_age_note, compute_infant_age, format_week_day
from app.models import Baby, User
from app.schemas.baby import AgeWeekDay, BabyAge, BabyCreate, BabyOut, BabyUpdate


def today_utc() -> date:
    # One place to change if per-user time zones are added later.
    return date.today()


def infant_age(baby: Baby, today: date | None = None) -> InfantAge:
    return compute_infant_age(
        birth_date=baby.birth_date,
        today=today or today_utc(),
        is_premature=baby.is_premature,
        expected_due_date=baby.expected_due_date,
        gestational_weeks_at_birth=baby.gestational_weeks_at_birth,
    )


def _wd(wd: WeekDay) -> AgeWeekDay:
    return AgeWeekDay(weeks=wd.weeks, days=wd.days, label=format_week_day(wd))


def to_baby_age(age: InfantAge) -> BabyAge:
    return BabyAge(
        chronological=_wd(age.chronological),
        adjusted=_wd(age.adjusted) if age.adjusted else None,
        active_week=age.active_week,
        day_in_week=age.day_in_week,
        is_adjusted=age.is_adjusted,
        curriculum_complete=age.curriculum_complete,
        adjusted_note=adjusted_age_note(age),
    )


def to_baby_out(baby: Baby) -> BabyOut:
    return BabyOut.model_validate(
        {**{c: getattr(baby, c) for c in BabyOut.model_fields if c != "age"}, "age": to_baby_age(infant_age(baby))}
    )


def _validate_age_inputs(baby: Baby) -> None:
    try:
        infant_age(baby)
    except AgeInputError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc))


async def list_babies(session: AsyncSession, user: User) -> list[Baby]:
    rows = await session.scalars(select(Baby).where(Baby.user_id == user.id).order_by(Baby.id))
    return list(rows)


async def create_baby(session: AsyncSession, user: User, data: BabyCreate) -> Baby:
    baby = Baby(user_id=user.id, **data.model_dump())
    if not baby.is_premature:
        baby.expected_due_date = None
        baby.gestational_weeks_at_birth = None
    _validate_age_inputs(baby)
    session.add(baby)
    await session.commit()
    await session.refresh(baby)
    return baby


async def update_baby(session: AsyncSession, baby: Baby, data: BabyUpdate) -> Baby:
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(baby, field, value)
    if not baby.is_premature:
        baby.expected_due_date = None
        baby.gestational_weeks_at_birth = None
    _validate_age_inputs(baby)
    await session.commit()
    await session.refresh(baby)
    return baby
