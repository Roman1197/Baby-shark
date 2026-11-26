"""Parent 0–12 month flow: Today, Roadmap, Week detail, completions and milestones.

The business rules live in app.domain.*. This module only loads data and maps
it to the response schemas.
"""

from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.domain.access import can_view_exercise
from app.domain.age import MAX_WEEK, MIN_WEEK
from app.domain.plan import TIME_BUDGETS, Candidate, normalize_budget, select_daily_exercises
from app.domain.progress import StepInfo, domain_breakdown, is_step_done, week_status
from app.models import (
    Baby,
    BabyExerciseCompletion,
    BabyMilestoneStatus,
    BabyStepCompletion,
    DevelopmentWeek,
    Exercise,
    Milestone,
    WeekExercise,
    WeekStep,
)
from app.schemas.parent import (
    CompletionOut,
    ExerciseCard,
    MilestoneItem,
    MilestoneStatusOut,
    RoadmapResponse,
    StepCompletionOut,
    StepProgress,
    TodayResponse,
    WeekDetailResponse,
    WeekSummary,
)
from app.services.baby_service import infant_age, to_baby_age
from app.services.subscription_service import user_has_premium


# ---------------------------------------------------------------- loaders
async def _week(session: AsyncSession, week_number: int) -> DevelopmentWeek | None:
    return await session.scalar(
        select(DevelopmentWeek)
        .where(DevelopmentWeek.week_number == week_number)
        .options(
            selectinload(DevelopmentWeek.steps).selectinload(WeekStep.exercise),
            selectinload(DevelopmentWeek.week_exercises).selectinload(WeekExercise.exercise),
        )
    )


async def _completed_pairs(session: AsyncSession, baby_id: int) -> set[tuple[int, int]]:
    rows = await session.execute(
        select(BabyExerciseCompletion.week_number, BabyExerciseCompletion.exercise_id).where(
            BabyExerciseCompletion.baby_id == baby_id
        )
    )
    return {(w, e) for w, e in rows.all()}


async def _completed_step_ids(session: AsyncSession, baby_id: int) -> set[int]:
    return set(await session.scalars(select(BabyStepCompletion.step_id).where(BabyStepCompletion.baby_id == baby_id)))


async def _milestone_items(session: AsyncSession, baby_id: int, week_number: int | None = None) -> list[MilestoneItem]:
    q = select(Milestone).order_by(Milestone.typical_week_start, Milestone.id)
    if week_number is not None:
        q = q.where(Milestone.typical_week_start <= week_number, Milestone.typical_week_end >= week_number)
    milestones = list(await session.scalars(q))
    statuses = dict(
        (await session.execute(
            select(BabyMilestoneStatus.milestone_id, BabyMilestoneStatus.status).where(
                BabyMilestoneStatus.baby_id == baby_id
            )
        )).all()
    )
    return [
        MilestoneItem(
            id=m.id,
            title=m.title,
            description=m.description,
            domain=m.domain,  # type: ignore[arg-type]
            typical_week_start=m.typical_week_start,
            typical_week_end=m.typical_week_end,
            supportive_note=m.supportive_note,
            status=statuses.get(m.id, "not_yet"),
            related_weeks=list(range(m.typical_week_start, m.typical_week_end + 1)),
        )
        for m in milestones
    ]


def _card(ex: Exercise, *, premium: bool, completed: bool) -> ExerciseCard:
    visible = can_view_exercise(is_free_preview=ex.is_free_preview, premium=premium)
    return ExerciseCard(
        id=ex.id,
        title=ex.title,
        short_summary=ex.short_summary,
        duration_minutes=ex.duration_minutes,
        domain=ex.domain,  # type: ignore[arg-type]
        is_free_preview=ex.is_free_preview,
        locked=not visible,
        completed=completed,
        instructions=list(ex.instructions_json) if visible else None,
        what_to_watch_for=ex.what_to_watch_for if visible else None,
        materials=list(ex.materials) if visible else None,
        media_url=ex.media_url if visible else None,
        animation_key=ex.animation_key,  # type: ignore[arg-type]
    )


def _week_exercises(week: DevelopmentWeek) -> list[Exercise]:
    """Assigned exercises plus any exercise linked from a step, de-duplicated and in order."""
    seen: dict[int, Exercise] = {}
    for we in week.week_exercises:
        seen.setdefault(we.exercise_id, we.exercise)
    for step in week.steps:
        if step.exercise is not None:
            seen.setdefault(step.exercise.id, step.exercise)
    return list(seen.values())


def _step_infos(week: DevelopmentWeek) -> list[StepInfo]:
    return [StepInfo(s.id, s.step_type, s.exercise_id) for s in week.steps]


# ---------------------------------------------------------------- Today
async def today(session: AsyncSession, baby: Baby) -> TodayResponse:
    age = infant_age(baby)
    premium = await user_has_premium(session, baby.user_id)
    week = await _week(session, age.active_week)
    completed = await _completed_pairs(session, baby.id)
    budget = normalize_budget(baby.preferred_minutes)

    cards: list[ExerciseCard] = []
    if week is not None and week.is_published:
        exercises = {e.id: e for e in _week_exercises(week)}
        order = {we.exercise_id: we.sort_order for we in week.week_exercises}
        picks = select_daily_exercises(
            [Candidate(e.id, e.duration_minutes, e.domain, order.get(e.id, 1000)) for e in exercises.values()],
            budget_minutes=budget,
            day_in_week=age.day_in_week,
        )
        cards = [
            _card(exercises[p.exercise_id], premium=premium, completed=(age.active_week, p.exercise_id) in completed)
            for p in picks
        ]

    published = bool(week and week.is_published)
    return TodayResponse(
        baby_id=baby.id,
        baby_name=baby.name,
        age=to_baby_age(age),
        week_number=age.active_week,
        week_title=week.title if published else None,
        leap_or_stage_note=(week.leap_or_stage_note or None) if published else None,
        week_published=published,
        budget_label=TIME_BUDGETS[budget],
        exercises=cards,
        has_premium=premium,
    )


# ---------------------------------------------------------------- Roadmap
async def roadmap(session: AsyncSession, baby: Baby) -> RoadmapResponse:
    age = infant_age(baby)
    weeks = {
        w.week_number: w
        for w in await session.scalars(
            select(DevelopmentWeek).options(
                selectinload(DevelopmentWeek.steps).selectinload(WeekStep.exercise),
                selectinload(DevelopmentWeek.week_exercises).selectinload(WeekExercise.exercise),
            )
        )
    }
    completed = await _completed_pairs(session, baby.id)
    step_done_ids = await _completed_step_ids(session, baby.id)

    summaries: list[WeekSummary] = []
    for n in range(MIN_WEEK, MAX_WEEK + 1):
        w = weeks.get(n)
        published = bool(w and w.is_published)
        if not published:
            # Unpublished weeks are shown as "coming soon" placeholders, with no content leak.
            summaries.append(WeekSummary(
                week_number=n, title=f"Week {n}", status=week_status(n, age.active_week), is_published=False,
                steps_done=0, steps_total=0, exercises_done=0, exercises_total=0,
            ))
            continue
        assert w is not None
        steps = _step_infos(w)
        ex_ids = [e.id for e in _week_exercises(w)]
        summaries.append(WeekSummary(
            week_number=n,
            title=w.title,
            status=week_status(n, age.active_week),
            is_published=True,
            steps_done=sum(
                is_step_done(s, week_number=n, completed_step_ids=step_done_ids, completed_exercises_by_week=completed)
                for s in steps
            ),
            steps_total=len(steps),
            exercises_done=sum((n, e) in completed for e in ex_ids),
            exercises_total=len(ex_ids),
        ))

    completed_ex_ids = [e for _, e in completed]
    domains_by_id = dict(
        (await session.execute(select(Exercise.id, Exercise.domain).where(Exercise.id.in_(completed_ex_ids)))).all()
    ) if completed_ex_ids else {}

    return RoadmapResponse(
        baby_id=baby.id,
        active_week=age.active_week,
        weeks=summaries,
        weeks_with_activity=len({w for w, _ in completed}),
        total_exercises_completed=len(completed),
        domain_breakdown=domain_breakdown(domains_by_id[e] for e in completed_ex_ids if e in domains_by_id),
        milestones=await _milestone_items(session, baby.id),
    )


# ---------------------------------------------------------------- Week detail
async def week_detail(session: AsyncSession, baby: Baby, week_number: int) -> WeekDetailResponse:
    age = infant_age(baby)
    week = await _week(session, week_number)
    if week is None or not week.is_published:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This week isn't available yet")
    premium = await user_has_premium(session, baby.user_id)
    completed = await _completed_pairs(session, baby.id)
    step_done_ids = await _completed_step_ids(session, baby.id)

    steps = [
        StepProgress(
            id=s.id, step_order=s.step_order, title=s.title, description=s.description,
            step_type=s.step_type,  # type: ignore[arg-type]
            exercise_id=s.exercise_id,
            done=is_step_done(
                StepInfo(s.id, s.step_type, s.exercise_id), week_number=week_number,
                completed_step_ids=step_done_ids, completed_exercises_by_week=completed,
            ),
        )
        for s in week.steps
    ]
    exercises = [_card(e, premium=premium, completed=(week_number, e.id) in completed) for e in _week_exercises(week)]
    return WeekDetailResponse(
        week_number=week_number,
        title=week.title,
        summary=week.summary,
        parent_guidance=week.parent_guidance,
        leap_or_stage_note=week.leap_or_stage_note,
        is_published=True,
        status=week_status(week_number, age.active_week),
        steps=steps,
        exercises=exercises,
        milestones=await _milestone_items(session, baby.id, week_number),
        steps_done=sum(s.done for s in steps),
        steps_total=len(steps),
        exercises_done=sum(c.completed for c in exercises),
        exercises_total=len(exercises),
    )


# ---------------------------------------------------------------- mutations
async def set_exercise_completion(
    session: AsyncSession, baby: Baby, exercise_id: int, week_number: int | None, done: bool
) -> CompletionOut:
    wk = week_number if week_number is not None else infant_age(baby).active_week
    exercise = await session.get(Exercise, exercise_id)
    if exercise is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Exercise not found")

    if done:
        premium = await user_has_premium(session, baby.user_id)
        if not can_view_exercise(is_free_preview=exercise.is_free_preview, premium=premium):
            raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED, "This activity is part of the full plan")
        # Idempotent: completing twice is a no-op.
        await session.execute(
            pg_insert(BabyExerciseCompletion)
            .values(baby_id=baby.id, exercise_id=exercise_id, week_number=wk)
            .on_conflict_do_nothing(constraint="uq_baby_ex_week")
        )
    else:
        await session.execute(
            delete(BabyExerciseCompletion).where(
                BabyExerciseCompletion.baby_id == baby.id,
                BabyExerciseCompletion.exercise_id == exercise_id,
                BabyExerciseCompletion.week_number == wk,
            )
        )
    await session.commit()
    row = await session.scalar(
        select(BabyExerciseCompletion).where(
            BabyExerciseCompletion.baby_id == baby.id,
            BabyExerciseCompletion.exercise_id == exercise_id,
            BabyExerciseCompletion.week_number == wk,
        )
    )
    return CompletionOut(exercise_id=exercise_id, week_number=wk, completed=row is not None,
                         completed_at=row.completed_at if row else None)


async def set_step_completion(session: AsyncSession, baby: Baby, step_id: int, done: bool) -> StepCompletionOut:
    step = await session.get(WeekStep, step_id)
    if step is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Step not found")
    if done:
        await session.execute(
            pg_insert(BabyStepCompletion)
            .values(baby_id=baby.id, step_id=step_id)
            .on_conflict_do_nothing(constraint="uq_baby_step")
        )
    else:
        await session.execute(
            delete(BabyStepCompletion).where(BabyStepCompletion.baby_id == baby.id, BabyStepCompletion.step_id == step_id)
        )
    await session.commit()
    return StepCompletionOut(step_id=step_id, done=done)


async def set_milestone_status(session: AsyncSession, baby: Baby, milestone_id: int, value: str) -> MilestoneStatusOut:
    if await session.get(Milestone, milestone_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Milestone not found")
    stmt = pg_insert(BabyMilestoneStatus).values(baby_id=baby.id, milestone_id=milestone_id, status=value)
    await session.execute(
        stmt.on_conflict_do_update(constraint="uq_baby_milestone", set_={"status": value, "updated_at": func.now()})
    )
    await session.commit()
    row = await session.scalar(
        select(BabyMilestoneStatus).where(
            BabyMilestoneStatus.baby_id == baby.id, BabyMilestoneStatus.milestone_id == milestone_id
        )
    )
    return MilestoneStatusOut(milestone_id=milestone_id, status=value, updated_at=row.updated_at if row else None)  # type: ignore[arg-type]
