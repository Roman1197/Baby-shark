"""Calendar tab: the calendar of a baby's days, and the daily care log (feedings, diapers, sleep, play, mood, health)."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.deps import Locale, OwnedBaby, SessionDep
from app.schemas.care import CalendarResponse, CareLogCreate, CareLogOut, CareLogUpdate
from app.services import care_service as svc

router = APIRouter(prefix="/babies/{baby_id}", tags=["calendar"])


@router.get("/calendar", response_model=CalendarResponse)
async def calendar(
    baby: OwnedBaby, session: SessionDep, locale: Locale,
    start: Annotated[date, Query(description="First day, in the parent's time zone (X-Timezone)")],
    end: Annotated[date, Query(description="Last day, inclusive; at most 62 days after start")],
) -> CalendarResponse:
    return await svc.calendar(session, baby, start, end, locale)


@router.post("/care-logs", response_model=CareLogOut, status_code=status.HTTP_201_CREATED)
async def create_care_log(body: CareLogCreate, baby: OwnedBaby, session: SessionDep) -> CareLogOut:
    return await svc.create_log(session, baby, body)


@router.patch("/care-logs/{log_id}", response_model=CareLogOut)
async def update_care_log(log_id: int, body: CareLogUpdate, baby: OwnedBaby, session: SessionDep) -> CareLogOut:
    return await svc.update_log(session, baby, log_id, body)


@router.delete("/care-logs/{log_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_care_log(log_id: int, baby: OwnedBaby, session: SessionDep) -> None:
    await svc.delete_log(session, baby, log_id)
