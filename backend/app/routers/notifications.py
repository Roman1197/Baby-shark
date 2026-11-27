from fastapi import APIRouter, status

from app.deps import CurrentUser, SessionDep
from app.schemas.notifications import (
    NotificationPreferencesOut,
    NotificationPreferencesUpdate,
    PushDeviceOut,
    PushDeviceRegister,
    PushDeviceUnregister,
)
from app.services import push_service

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.post("/devices/register", response_model=PushDeviceOut)
async def register_device(body: PushDeviceRegister, user: CurrentUser, session: SessionDep) -> PushDeviceOut:
    """Call on every app start and whenever FCM issues a new token. Idempotent."""
    return PushDeviceOut.model_validate(await push_service.register_device(session, user, body))


@router.post("/devices/unregister", status_code=status.HTTP_204_NO_CONTENT)
async def unregister_device(body: PushDeviceUnregister, user: CurrentUser, session: SessionDep) -> None:
    """Call before sign-out, so the next person on this phone doesn't get this parent's notifications."""
    await push_service.unregister_device(session, user, body.fcm_token)


@router.get("/preferences", response_model=NotificationPreferencesOut)
async def get_preferences(user: CurrentUser, session: SessionDep) -> NotificationPreferencesOut:
    return NotificationPreferencesOut.model_validate(await push_service.get_preferences(session, user.id))


@router.patch("/preferences", response_model=NotificationPreferencesOut)
async def update_preferences(
    body: NotificationPreferencesUpdate, user: CurrentUser, session: SessionDep
) -> NotificationPreferencesOut:
    return NotificationPreferencesOut.model_validate(await push_service.update_preferences(session, user, body))
