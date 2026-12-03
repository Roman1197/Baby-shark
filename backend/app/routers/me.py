from fastapi import APIRouter, status
from sqlalchemy import select

from app.deps import CurrentUser, Locale, OwnedBaby, SessionDep
from app.models import DeviceToken
from app.schemas.baby import BabyCreate, BabyOut, BabyUpdate, DeviceRegister, SubscriptionOut
from app.schemas.notifications import PushDeviceRegister
from app.services import account_service, baby_service, push_service, subscription_service

router = APIRouter(prefix="/me", tags=["me"])


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def delete_account(user: CurrentUser, session: SessionDep) -> None:
    """Delete the signed-in account and everything tied to it. A store subscription must be cancelled in the store."""
    await account_service.delete_user(session, user.id)


@router.get("/babies", response_model=list[BabyOut])
async def list_babies(user: CurrentUser, session: SessionDep, locale: Locale) -> list[BabyOut]:
    return [baby_service.to_baby_out(b, locale) for b in await baby_service.list_babies(session, user)]


@router.post("/babies", response_model=BabyOut, status_code=status.HTTP_201_CREATED)
async def create_baby(body: BabyCreate, user: CurrentUser, session: SessionDep, locale: Locale) -> BabyOut:
    return baby_service.to_baby_out(await baby_service.create_baby(session, user, body), locale)


@router.patch("/babies/{baby_id}", response_model=BabyOut)
async def update_baby(body: BabyUpdate, baby: OwnedBaby, session: SessionDep, locale: Locale) -> BabyOut:
    return baby_service.to_baby_out(await baby_service.update_baby(session, baby, body), locale)


@router.get("/subscription", response_model=SubscriptionOut)
async def my_subscription(user: CurrentUser, session: SessionDep) -> SubscriptionOut:
    return await subscription_service.subscription_out(session, user.id)


@router.post("/subscription/sync", response_model=SubscriptionOut)
async def sync_subscription(user: CurrentUser, session: SessionDep) -> SubscriptionOut:
    """Call after a store purchase or restore: asks RevenueCat directly instead of waiting for the webhook."""
    return await subscription_service.sync_from_store(session, user.id)


@router.put("/devices", status_code=status.HTTP_204_NO_CONTENT)
async def register_device(body: DeviceRegister, user: CurrentUser, session: SessionDep) -> None:
    dev = await session.scalar(select(DeviceToken).where(DeviceToken.token == body.token))
    if dev is None:
        dev = DeviceToken(token=body.token)
        session.add(dev)
    dev.user_id = user.id
    dev.platform = body.platform
    dev.weekly_updates = body.weekly_updates
    dev.daily_reminder = body.daily_reminder
    dev.locale = body.locale
    await session.commit()
    # Older app versions only call this endpoint: keep the push engine's token table in step.
    await push_service.register_device(
        session, user, PushDeviceRegister(platform=body.platform, fcm_token=body.token, locale=body.locale)
    )
