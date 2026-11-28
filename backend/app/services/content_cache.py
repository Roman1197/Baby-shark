"""In-memory snapshot of the shared curriculum: weeks 0–52, their steps and exercises, and milestones.

This content is the same for every parent and changes only when an admin edits it, so each API process
loads it once and serves it from memory. Per-baby data (completions, milestone statuses, subscription)
is never cached here. It is always read from Postgres.

Freshness: the snapshot is reloaded after ``content_cache_seconds``. Admin writes clear it immediately
in the process that handled them (app/routers/admin.py); other processes see the change within the TTL.
The objects are frozen copies with the same attribute names as the ORM models, so code that reads a
week, step or exercise works on either.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import get_settings
from app.models import DevelopmentWeek, Exercise, Milestone, WeekExercise, WeekStep


@dataclass(frozen=True)
class ExerciseSnap:
    id: int
    title: str
    short_summary: str
    instructions_json: list[str]
    what_to_watch_for: str
    duration_minutes: int
    domain: str
    materials: list[str]
    media_url: str | None
    is_free_preview: bool
    animation_key: str | None
    translations: dict[str, Any]


@dataclass(frozen=True)
class StepSnap:
    id: int
    step_order: int
    title: str
    description: str
    step_type: str
    exercise_id: int | None
    exercise: ExerciseSnap | None
    translations: dict[str, Any]


@dataclass(frozen=True)
class WeekExerciseSnap:
    exercise_id: int
    exercise: ExerciseSnap
    sort_order: int


@dataclass(frozen=True)
class WeekSnap:
    id: int
    week_number: int
    title: str
    summary: str
    parent_guidance: str
    leap_or_stage_note: str
    is_published: bool
    translations: dict[str, Any]
    steps: tuple[StepSnap, ...]
    week_exercises: tuple[WeekExerciseSnap, ...]


@dataclass(frozen=True)
class MilestoneSnap:
    id: int
    title: str
    description: str
    domain: str
    typical_week_start: int
    typical_week_end: int
    supportive_note: str
    translations: dict[str, Any]


@dataclass(frozen=True)
class Content:
    weeks: dict[int, WeekSnap] = field(default_factory=dict)  # by week_number
    exercises: dict[int, ExerciseSnap] = field(default_factory=dict)  # by id
    milestones: tuple[MilestoneSnap, ...] = ()  # ordered by typical_week_start, id

    def milestones_for_week(self, week_number: int) -> list[MilestoneSnap]:
        return [m for m in self.milestones if m.typical_week_start <= week_number <= m.typical_week_end]


def _ex(e: Exercise) -> ExerciseSnap:
    return ExerciseSnap(
        id=e.id, title=e.title, short_summary=e.short_summary, instructions_json=list(e.instructions_json or []),
        what_to_watch_for=e.what_to_watch_for, duration_minutes=e.duration_minutes, domain=e.domain,
        materials=list(e.materials or []), media_url=e.media_url, is_free_preview=e.is_free_preview,
        animation_key=e.animation_key, translations=dict(e.translations or {}),
    )


async def load(session: AsyncSession) -> Content:
    """Three queries for the whole curriculum (plus the selectin loads), whatever the traffic."""
    exercises = {e.id: _ex(e) for e in await session.scalars(select(Exercise))}
    weeks: dict[int, WeekSnap] = {}
    for w in await session.scalars(
        select(DevelopmentWeek).options(
            selectinload(DevelopmentWeek.steps).selectinload(WeekStep.exercise),
            selectinload(DevelopmentWeek.week_exercises).selectinload(WeekExercise.exercise),
        )
    ):
        weeks[w.week_number] = WeekSnap(
            id=w.id, week_number=w.week_number, title=w.title, summary=w.summary,
            parent_guidance=w.parent_guidance, leap_or_stage_note=w.leap_or_stage_note,
            is_published=w.is_published, translations=dict(w.translations or {}),
            steps=tuple(
                StepSnap(
                    id=s.id, step_order=s.step_order, title=s.title, description=s.description,
                    step_type=s.step_type, exercise_id=s.exercise_id,
                    exercise=exercises.get(s.exercise_id) if s.exercise_id else None,
                    translations=dict(s.translations or {}),
                )
                for s in w.steps
            ),
            week_exercises=tuple(
                WeekExerciseSnap(exercise_id=we.exercise_id, exercise=exercises[we.exercise_id], sort_order=we.sort_order)
                for we in w.week_exercises
                if we.exercise_id in exercises
            ),
        )
    milestones = tuple(
        MilestoneSnap(
            id=m.id, title=m.title, description=m.description, domain=m.domain,
            typical_week_start=m.typical_week_start, typical_week_end=m.typical_week_end,
            supportive_note=m.supportive_note, translations=dict(m.translations or {}),
        )
        for m in await session.scalars(select(Milestone).order_by(Milestone.typical_week_start, Milestone.id))
    )
    return Content(weeks=weeks, exercises=exercises, milestones=milestones)


_content: Content | None = None
_loaded_at = 0.0
_generation = 0
_lock: asyncio.Lock | None = None
_lock_loop: asyncio.AbstractEventLoop | None = None


def _reload_lock() -> asyncio.Lock:
    # One lock per event loop (tests run several loops in one process).
    global _lock, _lock_loop
    loop = asyncio.get_running_loop()
    if _lock is None or _lock_loop is not loop:
        _lock, _lock_loop = asyncio.Lock(), loop
    return _lock


def invalidate() -> None:
    """Drop the snapshot. The next request reloads it."""
    global _content, _generation
    _content = None
    _generation += 1


async def get(session: AsyncSession) -> Content:
    """The current snapshot, reloading it when it is older than the TTL. One reload at a time per process."""
    global _content, _loaded_at
    ttl = get_settings().content_cache_seconds
    if _content is not None and ttl > 0 and time.monotonic() - _loaded_at < ttl:
        return _content
    async with _reload_lock():
        if _content is not None and ttl > 0 and time.monotonic() - _loaded_at < ttl:
            return _content  # another request reloaded it while we waited
        generation = _generation
        fresh = await load(session)
        if generation == _generation:  # not invalidated while loading
            _content, _loaded_at = fresh, time.monotonic()
        return fresh
