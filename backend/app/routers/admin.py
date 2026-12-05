"""Admin portal API. Every route requires the ``admin`` role."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request, status

from app.deps import AdminUser, SessionDep, push_sender, require_admin
from app.schemas.admin import (
    AdminMetrics,
    AdSettings,
    AdminParentDetail,
    AdminParentPage,
    AdminPremiumGrant,
    AdminStepsReplace,
    AdminWeekDetail,
    AdminWeekExercisesReplace,
    AdminWeekListItem,
    AdminWeekUpdate,
    ExerciseCreate,
    ExerciseOut,
    ExerciseUpdate,
    MilestoneCreate,
    MilestoneOut,
    MilestoneUpdate,
    UploadUrlRequest,
    UploadUrlResponse,
    ExerciseTranslation,
    MilestoneTranslation,
    WeekTranslation,
)
from app.schemas.common import Domain, LocaleCode, WeekNumber
from app.schemas.notifications import AdminTestSendOut, AdminTestSendRequest, NotificationDeliveryOut
from app.services import admin_parents_service as parents_svc
from app.services import admin_service as svc
from app.services import content_cache
from app.services import push_service, settings_service
from app.services.notifications import PushSender

async def _refresh_content_after_writes(request: Request, session: SessionDep):
    """Any admin write may change the curriculum: record a new content version afterwards (all processes reload)."""
    yield
    if request.method != "GET":
        await content_cache.changed(session)


router = APIRouter(
    prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin), Depends(_refresh_content_after_writes)]
)
WeekPath = Annotated[WeekNumber, Path()]


# ---------- weeks
@router.get("/weeks", response_model=list[AdminWeekListItem])
async def list_weeks(session: SessionDep) -> list[AdminWeekListItem]:
    return await svc.list_weeks(session)


@router.get("/weeks/{week_number}", response_model=AdminWeekDetail)
async def get_week(week_number: WeekPath, session: SessionDep) -> AdminWeekDetail:
    return await svc.get_week(session, week_number)


@router.put("/weeks/{week_number}", response_model=AdminWeekDetail)
async def update_week(week_number: WeekPath, body: AdminWeekUpdate, session: SessionDep) -> AdminWeekDetail:
    return await svc.update_week(session, week_number, body)


@router.put("/weeks/{week_number}/steps", response_model=AdminWeekDetail)
async def replace_steps(week_number: WeekPath, body: AdminStepsReplace, session: SessionDep) -> AdminWeekDetail:
    return await svc.replace_steps(session, week_number, body)


@router.put("/weeks/{week_number}/exercises", response_model=AdminWeekDetail)
async def replace_week_exercises(
    week_number: WeekPath, body: AdminWeekExercisesReplace, session: SessionDep
) -> AdminWeekDetail:
    return await svc.replace_week_exercises(session, week_number, body)


@router.put("/weeks/{week_number}/translations/{locale}", response_model=AdminWeekDetail)
async def translate_week(
    week_number: WeekPath, locale: LocaleCode, body: WeekTranslation, session: SessionDep
) -> AdminWeekDetail:
    return await svc.translate_week(session, week_number, locale, body)


# ---------- exercises
@router.get("/exercises", response_model=list[ExerciseOut])
async def list_exercises(
    session: SessionDep, domain: Domain | None = None, q: Annotated[str | None, Query(max_length=80)] = None
):
    return await svc.list_exercises(session, domain, q)


@router.post("/exercises", response_model=ExerciseOut, status_code=status.HTTP_201_CREATED)
async def create_exercise(body: ExerciseCreate, session: SessionDep):
    return await svc.create_exercise(session, body)


@router.patch("/exercises/{exercise_id}", response_model=ExerciseOut)
async def update_exercise(exercise_id: int, body: ExerciseUpdate, session: SessionDep):
    return await svc.update_exercise(session, exercise_id, body)


@router.delete("/exercises/{exercise_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_exercise(exercise_id: int, session: SessionDep) -> None:
    await svc.delete_exercise(session, exercise_id)


@router.put("/exercises/{exercise_id}/translations/{locale}", response_model=ExerciseOut)
async def translate_exercise(exercise_id: int, locale: LocaleCode, body: ExerciseTranslation, session: SessionDep):
    return await svc.translate_exercise(session, exercise_id, locale, body)


# ---------- milestones
@router.get("/milestones", response_model=list[MilestoneOut])
async def list_milestones(session: SessionDep):
    return await svc.list_milestones(session)


@router.post("/milestones", response_model=MilestoneOut, status_code=status.HTTP_201_CREATED)
async def create_milestone(body: MilestoneCreate, session: SessionDep):
    return await svc.create_milestone(session, body)


@router.patch("/milestones/{milestone_id}", response_model=MilestoneOut)
async def update_milestone(milestone_id: int, body: MilestoneUpdate, session: SessionDep):
    return await svc.update_milestone(session, milestone_id, body)


@router.put("/milestones/{milestone_id}/translations/{locale}", response_model=MilestoneOut)
async def translate_milestone(milestone_id: int, locale: LocaleCode, body: MilestoneTranslation, session: SessionDep):
    return await svc.translate_milestone(session, milestone_id, locale, body)


# ---------- media & metrics
@router.post("/media/upload-url", response_model=UploadUrlResponse)
async def media_upload_url(body: UploadUrlRequest) -> UploadUrlResponse:
    from app.services.media_service import create_upload_url  # lazy: boto3 only needed here

    return create_upload_url(body)


@router.get("/settings/ads", response_model=AdSettings)
async def get_ad_settings(session: SessionDep) -> AdSettings:
    await settings_service.refresh(session)
    return AdSettings(ad_level=settings_service.ad_level())


@router.put("/settings/ads", response_model=AdSettings)
async def put_ad_settings(body: AdSettings, session: SessionDep) -> AdSettings:
    return AdSettings(ad_level=await settings_service.set_ad_level(session, body.ad_level))


@router.get("/metrics", response_model=AdminMetrics)
async def metrics(session: SessionDep) -> AdminMetrics:
    return await svc.metrics(session)


@router.get("/parents", response_model=AdminParentPage)
async def list_parents(
    session: SessionDep,
    q: Annotated[str, Query(max_length=120, description="Part of the e-mail")] = "",
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> AdminParentPage:
    return await parents_svc.list_parents(session, q, offset, limit)


@router.get("/parents/{user_id}", response_model=AdminParentDetail)
async def parent_detail(user_id: int, session: SessionDep) -> AdminParentDetail:
    return await parents_svc.parent_detail(session, user_id)


@router.post("/parents/{user_id}/premium", response_model=AdminParentDetail)
async def grant_premium(user_id: int, body: AdminPremiumGrant, session: SessionDep) -> AdminParentDetail:
    return await parents_svc.grant_premium(session, user_id, body.days)


@router.delete("/parents/{user_id}/premium", response_model=AdminParentDetail)
async def revoke_premium(user_id: int, session: SessionDep) -> AdminParentDetail:
    return await parents_svc.revoke_premium(session, user_id)


@router.delete("/parents/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_parent(user_id: int, admin: AdminUser, session: SessionDep) -> None:
    await parents_svc.delete_parent(session, user_id, admin.id)


@router.post("/notifications/test-send", response_model=AdminTestSendOut)
async def notifications_test_send(
    body: AdminTestSendRequest, admin: AdminUser, session: SessionDep,
    sender: Annotated[PushSender, Depends(push_sender)],
) -> AdminTestSendOut:
    """Send one push now to a user's active devices (default: yourself), to check FCM and deep links."""
    out = await push_service.admin_test_send(session, sender, admin, body)
    return AdminTestSendOut(
        delivery=NotificationDeliveryOut.model_validate(out.delivery),
        tokens_attempted=out.tokens_attempted, tokens_deactivated=out.tokens_deactivated,
    )
