"""Parent 0–12 month flow: Today, Roadmap, Week detail, completions and milestones.

The business rules live in app.domain.*. This module only loads data and maps
it to the response schemas.
"""

from __future__ import annotations

from fastapi import HTTPException, status
from dataclasses import dataclass

from sqlalchemy import delete, func, literal_column, null, select, union_all
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.access import Access, can_tick, exercise_access, week_access, week_ads_required
from app.domain.age import MAX_WEEK, MIN_WEEK
from app.domain.plan import Candidate, normalize_budget, select_daily_exercises
from app.i18n import DEFAULT, localized as L
from app.i18n.messages import budget_label, msg
from app.domain.progress import StepInfo, domain_breakdown, is_step_done, week_status
from app.models import (
    Baby,
    BabyExerciseCompletion,
    BabyMilestoneStatus,
    BabyStepCompletion,
    DevelopmentWeek,
    Exercise,
    Milestone,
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
from app.services import content_cache, settings_service
from app.services.baby_service import infant_age, to_baby_age
from app.services.content_cache import ExerciseSnap, WeekSnap
from app.services.subscription_service import user_has_premium


# ---------------------------------------------------------------- loaders
# Shared curriculum content comes from the in-memory snapshot (app/services/content_cache.py).
# Per-baby state (completions, milestone statuses, subscription) is always read from Postgres.
async def _week(session: AsyncSession, week_number: int) -> WeekSnap | None:
    return (await content_cache.get(session)).weeks.get(week_number)


@dataclass(frozen=True)
class _Progress:
    completed: set[tuple[int, int]]  # (week_number, exercise_id)
    step_ids: set[int]
    milestone_status: dict[int, str]


async def _progress(session: AsyncSession, baby_id: int) -> _Progress:
    """All of one baby's progress in a single round trip (exercise ticks, step ticks, milestone statuses)."""
    ex = select(
        literal_column("'e'").label("kind"), BabyExerciseCompletion.week_number.label("week"),
        BabyExerciseCompletion.exercise_id.label("target"), null().label("status"),
    ).where(BabyExerciseCompletion.baby_id == baby_id)
    st = select(
        literal_column("'s'").label("kind"), null().label("week"), BabyStepCompletion.step_id.label("target"),
        null().label("status"),
    ).where(BabyStepCompletion.baby_id == baby_id)
    ms = select(
        literal_column("'m'").label("kind"), null().label("week"), BabyMilestoneStatus.milestone_id.label("target"),
        BabyMilestoneStatus.status.label("status"),
    ).where(BabyMilestoneStatus.baby_id == baby_id)
    completed: set[tuple[int, int]] = set()
    step_ids: set[int] = set()
    statuses: dict[int, str] = {}
    for kind, week, target, status_ in (await session.execute(union_all(ex, st, ms))).all():
        if kind == "e":
            completed.add((week, target))
        elif kind == "s":
            step_ids.add(target)
        else:
            statuses[target] = status_
    return _Progress(completed, step_ids, statuses)


async def _completed_pairs(session: AsyncSession, baby_id: int) -> set[tuple[int, int]]:
    rows = await session.execute(
        select(BabyExerciseCompletion.week_number, BabyExerciseCompletion.exercise_id).where(
            BabyExerciseCompletion.baby_id == baby_id
        )
    )
    return {(w, e) for w, e in rows.all()}


async def _milestone_items(
    session: AsyncSession, statuses: dict[int, str], week_number: int | None = None, locale: str = DEFAULT
) -> list[MilestoneItem]:
    content = await content_cache.get(session)
    milestones = list(content.milestones) if week_number is None else content.milestones_for_week(week_number)
    return [
        MilestoneItem(
            id=m.id,
            title=L(m.translations, locale, "title", m.title),
            description=L(m.translations, locale, "description", m.description),
            domain=m.domain,  # type: ignore[arg-type]
            typical_week_start=m.typical_week_start,
            typical_week_end=m.typical_week_end,
            supportive_note=L(m.translations, locale, "supportive_note", m.supportive_note),
            status=statuses.get(m.id, "not_yet"),  # type: ignore[arg-type]
            related_weeks=list(range(m.typical_week_start, m.typical_week_end + 1)),
        )
        for m in milestones
    ]


def _card(ex: ExerciseSnap, *, access: Access, completed: bool, locale: str = DEFAULT) -> ExerciseCard:
    """A card for the parent. A locked card carries only its title, length and domain: no summary or steps."""
    visible = access == "open"
    t = ex.translations
    return ExerciseCard(
        id=ex.id,
        title=L(t, locale, "title", ex.title),
        short_summary=L(t, locale, "short_summary", ex.short_summary) if visible else "",
        duration_minutes=ex.duration_minutes,
        domain=ex.domain,  # type: ignore[arg-type]
        is_free_preview=ex.is_free_preview,
        locked=not visible,
        completed=completed,
        instructions=list(L(t, locale, "instructions_json", ex.instructions_json)) if visible else None,
        what_to_watch_for=L(t, locale, "what_to_watch_for", ex.what_to_watch_for) if visible else None,
        materials=list(L(t, locale, "materials", ex.materials)) if visible else None,
        media_url=ex.media_url if visible else None,
        animation_key=ex.animation_key,  # type: ignore[arg-type]
        unlock=access,
    )


def _week_exercises(week: WeekSnap) -> list[ExerciseSnap]:
    """Assigned exercises plus any exercise linked from a step, de-duplicated and in order."""
    seen: dict[int, ExerciseSnap] = {}
    for we in week.week_exercises:
        seen.setdefault(we.exercise_id, we.exercise)
    for step in week.steps:
        if step.exercise is not None:
            seen.setdefault(step.exercise.id, step.exercise)
    return list(seen.values())


def _positions(week: WeekSnap) -> dict[int, int]:
    """Each activity's 1-based place in the week, which decides its access (app.domain.access)."""
    return {e.id: i for i, e in enumerate(_week_exercises(week), start=1)}


def _access(week: WeekSnap, premium: bool, *, opened_by_ad: bool = False) -> dict[int, Access]:
    strict = settings_service.strict_ads()
    return {ex_id: exercise_access(week.week_number, pos, premium, week_opened_by_ad=opened_by_ad, strict=strict)
            for ex_id, pos in _positions(week).items()}


def _paid_only(locale: str) -> HTTPException:
    return HTTPException(status.HTTP_402_PAYMENT_REQUIRED, msg(locale, "premium_required"))


async def _require_tick_allowed(
    session: AsyncSession, week_number: int, exercise_id: int | None, premium: bool, locale: str
) -> None:
    """Ticks show nothing new, so they are allowed except on paid-only activities and in paid-only weeks."""
    if premium:
        return
    week = await _week(session, week_number)
    if week is None or not week.is_published:
        return
    if week_access(week_number, premium) == "paid":
        raise _paid_only(locale)
    if exercise_id is not None:
        pos = _positions(week).get(exercise_id)
        if pos is None or not can_tick(week_number, pos, premium, strict=settings_service.strict_ads()):
            raise _paid_only(locale)


def _step_infos(week: WeekSnap) -> list[StepInfo]:
    return [StepInfo(s.id, s.step_type, s.exercise_id) for s in week.steps]


# ---------------------------------------------------------------- Today
async def today(session: AsyncSession, baby: Baby, locale: str = DEFAULT) -> TodayResponse:
    age = infant_age(baby)
    premium = await user_has_premium(session, baby.user_id)
    week = await _week(session, age.active_week)
    completed = await _completed_pairs(session, baby.id)
    budget = normalize_budget(baby.preferred_minutes)

    cards: list[ExerciseCard] = []
    w_access = week_access(age.active_week, premium)
    locked = bool(week and week.is_published and w_access != "open")
    if week is not None and week.is_published and not locked:
        access = _access(week, premium)
        exercises = {e.id: e for e in _week_exercises(week)}
        order = {we.exercise_id: we.sort_order for we in week.week_exercises}
        picks = select_daily_exercises(
            [Candidate(e.id, e.duration_minutes, e.domain, order.get(e.id, 1000)) for e in exercises.values()],
            budget_minutes=budget,
            day_in_week=age.day_in_week,
        )
        cards = [
            _card(exercises[p.exercise_id], access=access[p.exercise_id],
                  completed=(age.active_week, p.exercise_id) in completed, locale=locale)
            for p in picks
        ]

    published = bool(week and week.is_published)
    return TodayResponse(
        baby_id=baby.id,
        baby_name=baby.name,
        age=to_baby_age(age, locale),
        week_number=age.active_week,
        week_title=L(week.translations, locale, "title", week.title) if week and published else None,
        leap_or_stage_note=(L(week.translations, locale, "leap_or_stage_note", week.leap_or_stage_note) or None)
        if week and published and not locked else None,
        week_published=published,
        budget_label=budget_label(locale, budget),
        exercises=cards,
        has_premium=premium,
        medical_disclaimer=msg(locale, "disclaimer"),
        week_locked=locked,
        week_unlock=w_access if locked else "open",
        week_unlock_ads=week_ads_required(age.active_week, premium) if locked else 0,
    )


# ---------------------------------------------------------------- Roadmap
async def roadmap(session: AsyncSession, baby: Baby, locale: str = DEFAULT) -> RoadmapResponse:
    age = infant_age(baby)
    content = await content_cache.get(session)
    weeks = content.weeks
    premium = await user_has_premium(session, baby.user_id)
    progress = await _progress(session, baby.id)
    completed, step_done_ids = progress.completed, progress.step_ids

    summaries: list[WeekSummary] = []
    for n in range(MIN_WEEK, MAX_WEEK + 1):
        w = weeks.get(n)
        published = bool(w and w.is_published)
        if not published:
            # Unpublished weeks are shown as "coming soon" placeholders, with no content leak.
            summaries.append(WeekSummary(
                week_number=n, title=msg(locale, "week_title", n=n), status=week_status(n, age.active_week), is_published=False,
                steps_done=0, steps_total=0, exercises_done=0, exercises_total=0,
            ))
            continue
        assert w is not None
        steps = _step_infos(w)
        ex_ids = [e.id for e in _week_exercises(w)]
        summaries.append(WeekSummary(
            week_number=n,
            title=L(w.translations, locale, "title", w.title),
            status=week_status(n, age.active_week),
            is_published=True,
            steps_done=sum(
                is_step_done(s, week_number=n, completed_step_ids=step_done_ids, completed_exercises_by_week=completed)
                for s in steps
            ),
            steps_total=len(steps),
            exercises_done=sum((n, e) in completed for e in ex_ids),
            exercises_total=len(ex_ids),
            locked=week_access(n, premium) != "open",
            unlock=week_access(n, premium),
            unlock_ads=week_ads_required(n, premium),
        ))

    completed_ex_ids = [e for _, e in completed]
    domains_by_id = {e.id: e.domain for e in content.exercises.values()}

    return RoadmapResponse(
        baby_id=baby.id,
        active_week=age.active_week,
        weeks=summaries,
        weeks_with_activity=len({w for w, _ in completed}),
        total_exercises_completed=len(completed),
        domain_breakdown=domain_breakdown(domains_by_id[e] for e in completed_ex_ids if e in domains_by_id),
        milestones=await _milestone_items(session, progress.milestone_status, locale=locale),
    )


# ---------------------------------------------------------------- Week detail
async def week_detail(
    session: AsyncSession, baby: Baby, week_number: int, locale: str = DEFAULT, *, opened_by_ad: bool = False
) -> WeekDetailResponse:
    """The week for this parent. ``opened_by_ad``: the parent just watched an ad for a week that opens that way."""
    age = infant_age(baby)
    week = await _week(session, week_number)
    if week is None or not week.is_published:
        raise HTTPException(status.HTTP_404_NOT_FOUND, msg(locale, "week_unavailable"))
    premium = await user_has_premium(session, baby.user_id)
    progress = await _progress(session, baby.id)
    completed, step_done_ids = progress.completed, progress.step_ids
    w_access = week_access(week_number, premium)
    access = _access(week, premium, opened_by_ad=opened_by_ad and w_access == "ad")

    steps = [
        StepProgress(
            id=s.id, step_order=s.step_order,
            title=L(s.translations, locale, "title", s.title),
            # A step for a locked activity names it but doesn't describe it.
            description=L(s.translations, locale, "description", s.description)
            if s.exercise_id is None or access.get(s.exercise_id, "open") == "open" else "",
            step_type=s.step_type,  # type: ignore[arg-type]
            exercise_id=s.exercise_id,
            done=is_step_done(
                StepInfo(s.id, s.step_type, s.exercise_id), week_number=week_number,
                completed_step_ids=step_done_ids, completed_exercises_by_week=completed,
            ),
        )
        for s in week.steps
    ]
    exercises = [
        _card(e, access=access[e.id], completed=(week_number, e.id) in completed, locale=locale)
        for e in _week_exercises(week)
    ]
    t = week.translations
    if w_access == "paid" or (w_access == "ad" and not opened_by_ad):
        # The week isn't open to this parent: title and summary only, so the plan can't be read here.
        return WeekDetailResponse(
            week_number=week_number,
            title=L(t, locale, "title", week.title),
            summary=L(t, locale, "summary", week.summary),
            parent_guidance="",
            leap_or_stage_note="",
            is_published=True,
            status=week_status(week_number, age.active_week),
            steps=[],
            exercises=[],
            milestones=await _milestone_items(session, progress.milestone_status, week_number, locale),
            steps_done=sum(s.done for s in steps),
            steps_total=len(steps),
            exercises_done=sum(c.completed for c in exercises),
            exercises_total=len(exercises),
            medical_disclaimer=msg(locale, "disclaimer"),
            locked=True,
            unlock=w_access,
            unlock_ads=week_ads_required(week_number, premium),
        )
    return WeekDetailResponse(
        week_number=week_number,
        title=L(t, locale, "title", week.title),
        summary=L(t, locale, "summary", week.summary),
        parent_guidance=L(t, locale, "parent_guidance", week.parent_guidance),
        leap_or_stage_note=L(t, locale, "leap_or_stage_note", week.leap_or_stage_note),
        is_published=True,
        status=week_status(week_number, age.active_week),
        steps=steps,
        exercises=exercises,
        milestones=await _milestone_items(session, progress.milestone_status, week_number, locale),
        steps_done=sum(s.done for s in steps),
        steps_total=len(steps),
        exercises_done=sum(c.completed for c in exercises),
        exercises_total=len(exercises),
        medical_disclaimer=msg(locale, "disclaimer"),
    )


# ---------------------------------------------------------------- mutations
async def set_exercise_completion(
    session: AsyncSession, baby: Baby, exercise_id: int, week_number: int | None, done: bool, locale: str = DEFAULT
) -> CompletionOut:
    wk = week_number if week_number is not None else infant_age(baby).active_week
    exercise = await session.get(Exercise, exercise_id)
    if exercise is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Exercise not found")

    if done:
        premium = await user_has_premium(session, baby.user_id)
        await _require_tick_allowed(session, wk, exercise_id, premium, locale)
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
        # A step linked to this exercise may also have been ticked on its own (older app versions did that).
        # Clear those ticks too, or the week would still show the step as done after the parent unticked it.
        linked_steps = (
            select(WeekStep.id)
            .join(DevelopmentWeek, DevelopmentWeek.id == WeekStep.week_id)
            .where(WeekStep.exercise_id == exercise_id, WeekStep.step_type == "activity",
                   DevelopmentWeek.week_number == wk)
        )
        await session.execute(
            delete(BabyStepCompletion).where(
                BabyStepCompletion.baby_id == baby.id, BabyStepCompletion.step_id.in_(linked_steps)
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


async def set_step_completion(
    session: AsyncSession, baby: Baby, step_id: int, done: bool, locale: str = DEFAULT
) -> StepCompletionOut:
    step = await session.get(WeekStep, step_id)
    if step is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Step not found")
    if done:
        # Ticking a step must not get around a paid-only activity or week.
        premium = await user_has_premium(session, baby.user_id)
        week_row = await session.get(DevelopmentWeek, step.week_id)
        if week_row is not None:
            linked = step.exercise_id if step.step_type == "activity" else None
            await _require_tick_allowed(session, week_row.week_number, linked, premium, locale)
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


# ---------------------------------------------------------------- opened by a rewarded ad
# The app calls these right after the parent watched an ad. Nothing is stored: the content is sent once,
# and opening it again needs another ad. Without ad verification (AdMob server-side verification) the server
# trusts the app here; the rules still keep paid-only content out.
async def week_opened_by_ad(session: AsyncSession, baby: Baby, week_number: int, locale: str = DEFAULT) -> WeekDetailResponse:
    premium = await user_has_premium(session, baby.user_id)
    if week_access(week_number, premium) == "paid":
        raise _paid_only(locale)
    return await week_detail(session, baby, week_number, locale, opened_by_ad=True)


async def exercise_opened_by_ad(
    session: AsyncSession, baby: Baby, exercise_id: int, week_number: int, locale: str = DEFAULT
) -> ExerciseCard:
    week = await _week(session, week_number)
    if week is None or not week.is_published:
        raise HTTPException(status.HTTP_404_NOT_FOUND, msg(locale, "week_unavailable"))
    ex = next((e for e in _week_exercises(week) if e.id == exercise_id), None)
    if ex is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Exercise not found")
    premium = await user_has_premium(session, baby.user_id)
    if _access(week, premium)[exercise_id] == "paid":
        raise _paid_only(locale)
    completed = await _completed_pairs(session, baby.id)
    return _card(ex, access="open", completed=(week_number, exercise_id) in completed, locale=locale)
