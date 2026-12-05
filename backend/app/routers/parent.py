"""Parent 0–12 month flow (mobile app)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query

from app.deps import Locale, OwnedBaby, SessionDep
from app.schemas.common import WeekNumber
from app.schemas.parent import (
    CompletionOut,
    ExerciseCard,
    MilestoneStatusOut,
    MilestoneStatusUpdate,
    RoadmapResponse,
    StepCompletionOut,
    TodayResponse,
    WeekDetailResponse,
)
from app.services import parent_flow_service as svc
from app.services import settings_service

async def _runtime_settings(session: SessionDep) -> None:
    """The admin's ad level, at most one small query per process per minute."""
    await settings_service.refresh(session)


router = APIRouter(prefix="/babies/{baby_id}", tags=["parent"], dependencies=[Depends(_runtime_settings)])

WeekQuery = Annotated[int | None, Query(ge=0, le=52, description="Defaults to the baby's active week")]


@router.get("/today", response_model=TodayResponse)
async def today(baby: OwnedBaby, session: SessionDep, locale: Locale) -> TodayResponse:
    return await svc.today(session, baby, locale)


@router.get("/roadmap", response_model=RoadmapResponse)
async def roadmap(baby: OwnedBaby, session: SessionDep, locale: Locale) -> RoadmapResponse:
    return await svc.roadmap(session, baby, locale)


@router.get("/weeks/{week_number}", response_model=WeekDetailResponse)
async def week_detail(
    baby: OwnedBaby, session: SessionDep, locale: Locale, week_number: Annotated[WeekNumber, Path()]
) -> WeekDetailResponse:
    return await svc.week_detail(session, baby, week_number, locale)


@router.post("/weeks/{week_number}/ad-unlock", response_model=WeekDetailResponse)
async def open_week_with_ad(
    baby: OwnedBaby, session: SessionDep, locale: Locale, week_number: Annotated[WeekNumber, Path()]
) -> WeekDetailResponse:
    """Call right after the parent watched a rewarded ad. Sends the week once; it isn't remembered."""
    return await svc.week_opened_by_ad(session, baby, week_number, locale)


@router.post("/exercises/{exercise_id}/ad-unlock", response_model=ExerciseCard)
async def open_exercise_with_ad(
    exercise_id: int, baby: OwnedBaby, session: SessionDep, locale: Locale,
    week_number: Annotated[int, Query(ge=0, le=52, description="The week the activity was opened from")],
) -> ExerciseCard:
    """Call right after the parent watched a rewarded ad. Sends the full activity once; it isn't remembered."""
    return await svc.exercise_opened_by_ad(session, baby, exercise_id, week_number, locale)


@router.post("/exercises/{exercise_id}/complete", response_model=CompletionOut)
async def complete_exercise(
    exercise_id: int, baby: OwnedBaby, session: SessionDep, locale: Locale, week_number: WeekQuery = None
) -> CompletionOut:
    return await svc.set_exercise_completion(session, baby, exercise_id, week_number, done=True, locale=locale)


@router.delete("/exercises/{exercise_id}/complete", response_model=CompletionOut)
async def uncomplete_exercise(
    exercise_id: int, baby: OwnedBaby, session: SessionDep, week_number: WeekQuery = None
) -> CompletionOut:
    return await svc.set_exercise_completion(session, baby, exercise_id, week_number, done=False)


@router.post("/steps/{step_id}/complete", response_model=StepCompletionOut)
async def complete_step(step_id: int, baby: OwnedBaby, session: SessionDep, locale: Locale) -> StepCompletionOut:
    return await svc.set_step_completion(session, baby, step_id, done=True, locale=locale)


@router.delete("/steps/{step_id}/complete", response_model=StepCompletionOut)
async def uncomplete_step(step_id: int, baby: OwnedBaby, session: SessionDep) -> StepCompletionOut:
    return await svc.set_step_completion(session, baby, step_id, done=False)


@router.put("/milestones/{milestone_id}", response_model=MilestoneStatusOut)
async def set_milestone(
    milestone_id: int, body: MilestoneStatusUpdate, baby: OwnedBaby, session: SessionDep
) -> MilestoneStatusOut:
    return await svc.set_milestone_status(session, baby, milestone_id, body.status)
