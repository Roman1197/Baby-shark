"""Calendar and daily care log: loads and saves rows; the rules are app.domain.care."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.care import CareEntry, CareInputError, check_entry, check_range, day_summary, local_day, range_bounds
from app.domain.notifications import zone
from app.i18n import DEFAULT, localized as L
from app.models import Baby, BabyExerciseCompletion, CareLog
from app.schemas.care import CalendarDay, CalendarExercise, CalendarResponse, CareLogCreate, CareLogOut, CareLogUpdate
from app.services import content_cache
from app.services.baby_service import request_timezone

_ENTRY_FIELDS = ("kind", "started_at", "ended_at", "feeding_method", "breast_side", "amount_ml", "diaper", "mood", "note")


def _unprocessable(exc: CareInputError) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc))


def _checked(baby: Baby, values: dict) -> CareEntry:
    try:
        return check_entry(CareEntry(**values), birth_date=baby.birth_date, now=datetime.now(timezone.utc))
    except (CareInputError, TypeError) as exc:
        raise _unprocessable(exc if isinstance(exc, CareInputError) else CareInputError(str(exc)))


def _entry(log: CareLog) -> CareEntry:
    return CareEntry(**{f: getattr(log, f) for f in _ENTRY_FIELDS})


async def _owned_log(session: AsyncSession, baby: Baby, log_id: int) -> CareLog:
    log = await session.get(CareLog, log_id)
    if log is None or log.baby_id != baby.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Care entry not found")
    return log


async def create_log(session: AsyncSession, baby: Baby, body: CareLogCreate) -> CareLogOut:
    if body.client_id:
        existing = await session.scalar(
            select(CareLog).where(CareLog.baby_id == baby.id, CareLog.client_id == body.client_id))
        if existing is not None:  # the same offline save sent again
            return CareLogOut.model_validate(existing)
    entry = _checked(baby, body.model_dump(include=set(_ENTRY_FIELDS)))
    log = CareLog(baby_id=baby.id, client_id=body.client_id, **{f: getattr(entry, f) for f in _ENTRY_FIELDS})
    session.add(log)
    await session.commit()
    await session.refresh(log)
    return CareLogOut.model_validate(log)


async def update_log(session: AsyncSession, baby: Baby, log_id: int, body: CareLogUpdate) -> CareLogOut:
    log = await _owned_log(session, baby, log_id)
    values = {f: getattr(log, f) for f in _ENTRY_FIELDS}
    changes = body.model_dump(exclude_unset=True)
    if "note" in changes and changes["note"] is None:
        changes["note"] = ""
    for required in ("kind", "started_at"):
        if required in changes and changes[required] is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"{required} can't be empty")
    entry = _checked(baby, {**values, **changes})
    for f in _ENTRY_FIELDS:
        setattr(log, f, getattr(entry, f))
    await session.commit()
    await session.refresh(log)
    return CareLogOut.model_validate(log)


async def delete_log(session: AsyncSession, baby: Baby, log_id: int) -> None:
    await session.delete(await _owned_log(session, baby, log_id))
    await session.commit()


async def calendar(session: AsyncSession, baby: Baby, start: date, end: date, locale: str = DEFAULT) -> CalendarResponse:
    """Every day from start to end in the parent's time zone: care entries and the activities marked done."""
    try:
        check_range(start, end)
    except CareInputError as exc:
        raise _unprocessable(exc)
    tz = zone(request_timezone.get())
    lo, hi = range_bounds(start, end, tz)

    logs = (await session.scalars(
        select(CareLog).where(CareLog.baby_id == baby.id, CareLog.started_at >= lo, CareLog.started_at < hi)
        .order_by(CareLog.started_at, CareLog.id)
    )).all()
    done = (await session.scalars(
        select(BabyExerciseCompletion).where(
            BabyExerciseCompletion.baby_id == baby.id,
            BabyExerciseCompletion.completed_at >= lo, BabyExerciseCompletion.completed_at < hi,
        ).order_by(BabyExerciseCompletion.completed_at)
    )).all()

    exercises = (await content_cache.get(session)).exercises
    care_by_day: dict[date, list[CareLog]] = defaultdict(list)
    for log in logs:
        care_by_day[local_day(log.started_at, tz)].append(log)
    done_by_day: dict[date, list[CalendarExercise]] = defaultdict(list)
    for c in done:
        ex = exercises.get(c.exercise_id)
        if ex is None:  # an exercise removed since: nothing to show for it
            continue
        done_by_day[local_day(c.completed_at, tz)].append(CalendarExercise(
            exercise_id=ex.id, week_number=c.week_number, title=L(ex.translations, locale, "title", ex.title),
            domain=ex.domain, duration_minutes=ex.duration_minutes, completed_at=c.completed_at,  # type: ignore[arg-type]
        ))

    days = []
    for i in range((end - start).days + 1):
        d = start + timedelta(days=i)
        day_logs = care_by_day.get(d, [])
        day_done = done_by_day.get(d, [])
        totals = day_summary((_entry(log) for log in day_logs), activities=len(day_done))
        days.append(CalendarDay(
            date=d, exercises=day_done, care=[CareLogOut.model_validate(log) for log in day_logs],
            feedings=totals.feedings, diapers=totals.diapers, sleep_minutes=totals.sleep_minutes,
            activities=totals.activities,
        ))
    return CalendarResponse(baby_id=baby.id, start=start, end=end, timezone=tz.key, days=days)
