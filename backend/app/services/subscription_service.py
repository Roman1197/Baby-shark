"""Subscription state: read for gating, written by the RevenueCat webhook."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.access import has_premium
from app.models import SubscriptionState, User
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
    "SUBSCRIPTION_EXTENDED": "active",
    "TEMPORARY_ENTITLEMENT_GRANT": "active",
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


async def refresh_from_store(session: AsyncSession, user_id: int) -> bool:
    """Overwrite the stored state with RevenueCat's current record. False when RevenueCat isn't configured or
    can't be reached (then nothing changes)."""
    from app.config import get_settings
    from app.domain.subscription import keeps_state_without_store_record, state_from_subscriber
    from app.services.revenuecat_client import fetch_subscriber

    body = await fetch_subscriber(str(user_id))
    if body is None:
        return False
    found = state_from_subscriber(body, get_settings().revenuecat_entitlement)
    st = await get_state(session, user_id)
    if found is None:
        # No entitlement (never bought, or it moved to another account): end any access we recorded,
        # except premium an admin gave (it isn't a store purchase).
        if st is not None and st.status != "expired" and not keeps_state_without_store_record(st.provider):
            st.status = "expired"
            await session.commit()
        return True
    if st is None:
        st = SubscriptionState(user_id=user_id, provider="revenuecat")
        session.add(st)
    st.status, st.product_id, st.expires_at = found.status, found.product_id, found.expires_at
    await session.commit()
    return True


async def sync_from_store(session: AsyncSession, user_id: int) -> SubscriptionOut:
    """Refresh from RevenueCat right after a purchase or restore. Falls back to the stored state."""
    await refresh_from_store(session, user_id)
    return await subscription_out(session, user_id)


def _user_ids(event: dict) -> list[int]:
    """Our users named by the event: app_user_id, original_app_user_id, aliases and, for TRANSFER, both sides.
    RevenueCat's anonymous ids ($RCAnonymousID:…) are not ours and are skipped."""
    raw = [event.get("app_user_id"), event.get("original_app_user_id")]
    for key in ("aliases", "transferred_from", "transferred_to"):
        raw += event.get(key) or []
    return sorted({int(x) for x in raw if isinstance(x, (str, int)) and str(x).isdigit()})


async def handle_revenuecat_webhook(session: AsyncSession, event: dict) -> None:
    """Webhooks can arrive late, twice or out of order, and TRANSFER moves access between accounts. So when the
    RevenueCat secret key is set, every event just triggers a re-read of each named user's real state. Without the
    key (or when RevenueCat can't be reached), the event itself is applied."""
    from app.config import get_settings

    ids = _user_ids(event)
    if not ids:
        return
    known = set(await session.scalars(select(User.id).where(User.id.in_(ids))))  # test events, deleted accounts
    if not known:
        return
    if get_settings().revenuecat_secret_key:
        if all([await refresh_from_store(session, uid) for uid in sorted(known)]):
            return
    await apply_revenuecat_event(session, event, known)


async def apply_revenuecat_event(session: AsyncSession, event: dict, known_users: set[int] | None = None) -> None:
    """Upsert subscription_states from a RevenueCat webhook ``event`` object (used when the REST key isn't set).

    The mobile app sets RevenueCat ``appUserID`` to our ``users.id``.
    """
    from app.config import get_settings

    if event.get("type") == "TRANSFER":
        # Access left these accounts. Where it went is only known from the REST API (secret key).
        for raw in event.get("transferred_from") or []:
            if str(raw).isdigit() and (known_users is None or int(raw) in known_users):
                st = await get_state(session, int(raw))
                if st is not None:
                    st.status = "expired"
        await session.commit()
        return
    try:
        user_id = int(event["app_user_id"])
    except (KeyError, ValueError, TypeError):
        return  # anonymous or unknown user, so ignore it
    if known_users is not None and user_id not in known_users:
        return
    entitlements = event.get("entitlement_ids")
    if isinstance(entitlements, list) and get_settings().revenuecat_entitlement not in entitlements:
        return  # a product that doesn't grant this app's entitlement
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
