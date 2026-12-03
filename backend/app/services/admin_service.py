"""Admin path builder: weeks 0–52, ordered steps, exercise and milestone libraries, metrics."""

from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.domain.age import MAX_WEEK, compute_infant_age
from app.models import (
    Baby,
    BabyExerciseCompletion,
    DevelopmentWeek,
    Exercise,
    Milestone,
    User,
    WeekExercise,
    WeekStep,
)
from app.schemas.admin import (
    AdminMetrics,
    AdminStepOut,
    AdminStepsReplace,
    AdminWeekDetail,
    AdminWeekExerciseOut,
    AdminWeekExercisesReplace,
    AdminWeekListItem,
    AdminWeekUpdate,
    ExerciseCreate,
    ExerciseUpdate,
    MilestoneCreate,
    MilestoneUpdate,
    WeekBucket,
    ExerciseTranslation,
    MilestoneTranslation,
    WeekTranslation,
)
from app.i18n import DEFAULT, SUPPORTED
from app.services.baby_service import today_utc

WEEK_BUCKETS = [(0, 4), (5, 8), (9, 13), (14, 26), (27, 39), (40, 52)]


def _check_week(week_number: int) -> None:
    if not 0 <= week_number <= MAX_WEEK:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Week must be between 0 and 52")


async def _load_week(session: AsyncSession, week_number: int, create: bool = False) -> DevelopmentWeek:
    _check_week(week_number)
    q = (
        select(DevelopmentWeek)
        .where(DevelopmentWeek.week_number == week_number)
        .options(
            selectinload(DevelopmentWeek.steps),
            selectinload(DevelopmentWeek.week_exercises).selectinload(WeekExercise.exercise),
        )
        .execution_options(populate_existing=True)
    )
    week = await session.scalar(q)
    if week is None:
        if not create:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Week not found")
        session.add(DevelopmentWeek(week_number=week_number, title=f"Week {week_number}"))
        await session.flush()
        week = await session.scalar(q)
    assert week is not None
    return week


async def _detail(session: AsyncSession, week: DevelopmentWeek) -> AdminWeekDetail:
    milestone_ids = list(
        await session.scalars(
            select(Milestone.id).where(
                Milestone.typical_week_start <= week.week_number, Milestone.typical_week_end >= week.week_number
            )
        )
    )
    return AdminWeekDetail(
        week_number=week.week_number,
        title=week.title,
        summary=week.summary,
        parent_guidance=week.parent_guidance,
        leap_or_stage_note=week.leap_or_stage_note,
        status="published" if week.is_published else "draft",
        updated_at=week.updated_at,
        steps=[AdminStepOut.model_validate(s) for s in week.steps],
        exercises=[
            AdminWeekExerciseOut(
                exercise_id=we.exercise_id,
                sort_order=we.sort_order,
                title=we.exercise.title,
                domain=we.exercise.domain,  # type: ignore[arg-type]
                duration_minutes=we.exercise.duration_minutes,
                is_free_preview=we.exercise.is_free_preview,
            )
            for we in week.week_exercises
        ],
        milestone_ids_in_range=milestone_ids,
        translations=week.translations or {},
    )


# ---------------------------------------------------------------- weeks
async def list_weeks(session: AsyncSession) -> list[AdminWeekListItem]:
    weeks = {
        w.week_number: w
        for w in await session.scalars(
            select(DevelopmentWeek).options(
                selectinload(DevelopmentWeek.steps), selectinload(DevelopmentWeek.week_exercises)
            )
        )
    }
    out = []
    for n in range(0, MAX_WEEK + 1):  # always 53 rows, so admins can navigate every week
        w = weeks.get(n)
        out.append(
            AdminWeekListItem(
                week_number=n,
                title=w.title if w else f"Week {n}",
                is_published=bool(w and w.is_published),
                steps_count=len(w.steps) if w else 0,
                exercises_count=len(w.week_exercises) if w else 0,
                updated_at=w.updated_at if w else None,
            )
        )
    return out


async def get_week(session: AsyncSession, week_number: int) -> AdminWeekDetail:
    week = await _load_week(session, week_number, create=True)
    await session.commit()
    return await _detail(session, week)


async def update_week(session: AsyncSession, week_number: int, data: AdminWeekUpdate) -> AdminWeekDetail:
    week = await _load_week(session, week_number, create=True)
    week.title = data.title
    week.summary = data.summary
    week.parent_guidance = data.parent_guidance
    week.leap_or_stage_note = data.leap_or_stage_note
    week.is_published = data.status == "published"
    await session.commit()
    return await _detail(session, await _load_week(session, week_number))


async def replace_steps(session: AsyncSession, week_number: int, data: AdminStepsReplace) -> AdminWeekDetail:
    """Replace the ordered step list. Steps that come back with their id are updated
    in place, so parents' step completions survive a reorder or edit."""
    week = await _load_week(session, week_number, create=True)

    ex_ids = {s.exercise_id for s in data.steps if s.exercise_id is not None}
    if ex_ids:
        found = set(await session.scalars(select(Exercise.id).where(Exercise.id.in_(ex_ids))))
        if missing := ex_ids - found:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"Unknown exercise ids: {sorted(missing)}")

    existing = {s.id: s for s in week.steps}
    keep_ids = {s.id for s in data.steps if s.id is not None}
    if unknown := keep_ids - existing.keys():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"Steps {sorted(unknown)} don't belong to week {week_number}")

    # 1) Remove dropped steps and move kept ones to temporary negative orders, so
    #    the (week_id, step_order) unique constraint can't clash during the reorder.
    for sid, step in existing.items():
        if sid not in keep_ids:
            await session.delete(step)
        else:
            step.step_order = -sid
    await session.flush()

    # 2) Apply final 1-based ordering.
    for idx, s in enumerate(data.steps, start=1):
        if s.id is not None:
            step = existing[s.id]
        else:
            step = WeekStep(week_id=week.id)
            session.add(step)
        step.step_order = idx
        step.title = s.title
        step.description = s.description
        step.step_type = s.step_type
        step.exercise_id = s.exercise_id
    await session.commit()
    return await _detail(session, await _load_week(session, week_number))


async def replace_week_exercises(
    session: AsyncSession, week_number: int, data: AdminWeekExercisesReplace
) -> AdminWeekDetail:
    week = await _load_week(session, week_number, create=True)
    ids = list(dict.fromkeys(data.exercise_ids))  # de-dupe and keep order
    if ids:
        found = set(await session.scalars(select(Exercise.id).where(Exercise.id.in_(ids))))
        if missing := set(ids) - found:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"Unknown exercise ids: {sorted(missing)}")
    await session.execute(delete(WeekExercise).where(WeekExercise.week_id == week.id))
    for order, ex_id in enumerate(ids):
        session.add(WeekExercise(week_id=week.id, exercise_id=ex_id, sort_order=order))
    await session.commit()
    return await _detail(session, await _load_week(session, week_number))


# ---------------------------------------------------------------- exercises
async def list_exercises(session: AsyncSession, domain: str | None = None, q: str | None = None) -> list[Exercise]:
    stmt = select(Exercise).order_by(Exercise.id)
    if domain:
        stmt = stmt.where(Exercise.domain == domain)
    if q:
        stmt = stmt.where(Exercise.title.ilike(f"%{q}%"))
    return list(await session.scalars(stmt))


async def create_exercise(session: AsyncSession, data: ExerciseCreate) -> Exercise:
    ex = Exercise(**data.model_dump())
    session.add(ex)
    await session.commit()
    await session.refresh(ex)
    return ex


async def update_exercise(session: AsyncSession, exercise_id: int, data: ExerciseUpdate) -> Exercise:
    ex = await session.get(Exercise, exercise_id)
    if ex is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Exercise not found")
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(ex, k, v)
    await session.commit()
    await session.refresh(ex)
    return ex


async def delete_exercise(session: AsyncSession, exercise_id: int) -> None:
    ex = await session.get(Exercise, exercise_id)
    if ex is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Exercise not found")
    await session.delete(ex)  # week_exercises cascade; week_steps.exercise_id is set to NULL
    await session.commit()


# ---------------------------------------------------------------- milestones
async def list_milestones(session: AsyncSession) -> list[Milestone]:
    return list(await session.scalars(select(Milestone).order_by(Milestone.typical_week_start, Milestone.id)))


async def create_milestone(session: AsyncSession, data: MilestoneCreate) -> Milestone:
    m = Milestone(**data.model_dump())
    session.add(m)
    await session.commit()
    await session.refresh(m)
    return m


async def update_milestone(session: AsyncSession, milestone_id: int, data: MilestoneUpdate) -> Milestone:
    m = await session.get(Milestone, milestone_id)
    if m is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Milestone not found")
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(m, k, v)
    if m.typical_week_start > m.typical_week_end:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "typical_week_start must be <= typical_week_end")
    await session.commit()
    await session.refresh(m)
    return m


# ---------------------------------------------------------------- metrics
async def metrics(session: AsyncSession) -> AdminMetrics:
    parents = await session.scalar(select(func.count()).select_from(User).where(User.role == "parent")) or 0
    published = await session.scalar(
        select(func.count()).select_from(DevelopmentWeek).where(DevelopmentWeek.is_published.is_(True))
    ) or 0
    completions = await session.scalar(select(func.count()).select_from(BabyExerciseCompletion)) or 0

    today = today_utc()
    counts = [0] * len(WEEK_BUCKETS)
    graduated = 0
    # Only the four columns the age rules need (plain rows, not ORM objects): fast with 100k+ babies.
    rows = await session.execute(
        select(Baby.birth_date, Baby.is_premature, Baby.expected_due_date, Baby.gestational_weeks_at_birth)
    )
    babies = 0
    for b in rows:
        babies += 1
        try:
            age = compute_infant_age(
                birth_date=b.birth_date, today=today, is_premature=b.is_premature,
                expected_due_date=b.expected_due_date, gestational_weeks_at_birth=b.gestational_weeks_at_birth,
            )
        except ValueError:
            continue
        if age.curriculum_complete:
            graduated += 1
            continue
        for i, (lo, hi) in enumerate(WEEK_BUCKETS):
            if lo <= age.active_week <= hi:
                counts[i] += 1
                break

    buckets = [WeekBucket(label=f"Weeks {lo}–{hi}", count=c) for (lo, hi), c in zip(WEEK_BUCKETS, counts)]
    buckets.append(WeekBucket(label="Past Week 52", count=graduated))
    from app.services.admin_parents_service import extra_metrics

    return AdminMetrics(
        **await extra_metrics(session),
        registered_parents=parents,
        babies_total=babies,
        infants_by_week_bucket=buckets,
        published_weeks=published,
        total_weeks=MAX_WEEK + 1,
        completed_exercises=completions,
    )


# ---------------------------------------------------------------- translations
def _check_locale(locale: str) -> None:
    if locale == DEFAULT or locale not in SUPPORTED:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            f"Locale must be one of {[c for c in SUPPORTED if c != DEFAULT]} (English lives in the main fields)",
        )


def _merge(existing: dict | None, locale: str, values: dict) -> dict:
    """Return a NEW dict (so SQLAlchemy sees the JSON change). Empty strings and lists remove a field."""
    out = {k: dict(v) for k, v in (existing or {}).items()}
    cur = out.get(locale, {})
    for k, v in values.items():
        if v is None:
            continue
        if v in ("", []):
            cur.pop(k, None)
        else:
            cur[k] = v
    if cur:
        out[locale] = cur
    else:
        out.pop(locale, None)
    return out


async def translate_exercise(session: AsyncSession, exercise_id: int, locale: str, data: ExerciseTranslation) -> Exercise:
    _check_locale(locale)
    ex = await session.get(Exercise, exercise_id)
    if ex is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Exercise not found")
    ex.translations = _merge(ex.translations, locale, data.model_dump())
    await session.commit()
    await session.refresh(ex)
    return ex


async def translate_milestone(session: AsyncSession, milestone_id: int, locale: str, data: MilestoneTranslation) -> Milestone:
    _check_locale(locale)
    m = await session.get(Milestone, milestone_id)
    if m is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Milestone not found")
    m.translations = _merge(m.translations, locale, data.model_dump())
    await session.commit()
    await session.refresh(m)
    return m


async def translate_week(session: AsyncSession, week_number: int, locale: str, data: WeekTranslation) -> AdminWeekDetail:
    _check_locale(locale)
    week = await _load_week(session, week_number, create=True)
    week.translations = _merge(week.translations, locale, data.model_dump(exclude={"steps"}))
    steps = {s.id: s for s in week.steps}
    if unknown := set(data.steps) - steps.keys():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"Steps {sorted(unknown)} don't belong to week {week_number}")
    for step_id, st in data.steps.items():
        steps[step_id].translations = _merge(steps[step_id].translations, locale, st.model_dump())
    await session.commit()
    return await _detail(session, await _load_week(session, week_number))
