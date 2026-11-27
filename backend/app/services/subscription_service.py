"""Subscription state: read for gating, written by the RevenueCat webhook."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.access import has_premium
from app.models import SubscriptionState
from app.schemas.baby import SubscriptionOut

# RevenueCat event type -> our status
_RC_EVENT_STATUS: dict[str, str] = {
    "INITIAL_PURCHASE": "active",
    "RENEWAL": "active",
    "PRODUCT_CHANGE": "active",
    "UNCANCELLATION": "active",
    "NON_RENEWING_PURCHASE": "active",
    "CANCELLATION": "cancelled",  # stays premium until expires_at
    "EXPIRATION": "expired",
    "BILLING_ISSUE": "active",  # grace period; expires_at decides
}


async def get_state(session: AsyncSession, user_id: int) -> SubscriptionState | None:
    return await session.scalar(select(SubscriptionState).where(SubscriptionState.user_id == user_id))


async def user_has_premium(session: AsyncSession, user_id: int) -> bool:
    st = await get_state(session, user_id)
    if st is None:
        return False
    # A cancelled subscription keeps access until it expires.
    status = "active" if st.status == "cancelled" else st.status
    return has_premium(status, st.expires_at)


async def subscription_out(session: AsyncSession, user_id: int) -> SubscriptionOut:
    st = await get_state(session, user_id)
    if st is None:
        return SubscriptionOut(
            status="none", product_id=None, expires_at=None, has_premium=False, app_user_id=str(user_id)
        )
    return SubscriptionOut(
        status=st.status,  # type: ignore[arg-type]
        product_id=st.product_id,
        expires_at=st.expires_at,
        has_premium=await user_has_premium(session, user_id),
        app_user_id=str(user_id),
    )


async def sync_from_store(session: AsyncSession, user_id: int) -> SubscriptionOut:
    """Refresh from RevenueCat right after a purchase or restore. Falls back to the stored state."""
    from app.config import get_settings
    from app.domain.subscription import state_from_subscriber
    from app.services.revenuecat_client import fetch_subscriber

    body = await fetch_subscriber(str(user_id))
    found = state_from_subscriber(body, get_settings().revenuecat_entitlement) if body else None
    if found is not None:
        st = await get_state(session, user_id)
        if st is None:
            st = SubscriptionState(user_id=user_id, provider="revenuecat")
            session.add(st)
        st.status, st.product_id, st.expires_at = found.status, found.product_id, found.expires_at
        await session.commit()
    return await subscription_out(session, user_id)


async def apply_revenuecat_event(session: AsyncSession, event: dict) -> None:
    """Upsert subscription_states from a RevenueCat webhook ``event`` object.

    The mobile app sets RevenueCat ``appUserID`` to our ``users.id``.
    """
    try:
        user_id = int(event["app_user_id"])
    except (KeyError, ValueError):
        return  # anonymous or unknown user, so ignore it
    status = _RC_EVENT_STATUS.get(event.get("type", ""))
    if status is None:
        return
    if event.get("period_type") == "TRIAL" and status == "active":
        status = "trial"
    expires_ms = event.get("expiration_at_ms")
    expires_at = datetime.fromtimestamp(expires_ms / 1000, tz=timezone.utc) if expires_ms else None

    st = await get_state(session, user_id)
    if st is None:
        st = SubscriptionState(user_id=user_id, provider="revenuecat")
        session.add(st)
    st.status = status
    st.product_id = event.get("product_id") or st.product_id
    st.expires_at = expires_at
    await session.commit()
