"""Turn RevenueCat's view of a customer into our subscription state.

Used by POST /me/subscription/sync right after a purchase or restore, so access doesn't wait for the
webhook. The webhook mapping (app/services/subscription_service.apply_revenuecat_event) handles events;
this handles the full customer record from RevenueCat's REST API (GET /v1/subscribers/{app_user_id}).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass(frozen=True)
class StoreState:
    status: str  # trial | active | cancelled | expired
    product_id: str | None
    expires_at: datetime | None  # None = no expiry (lifetime)


def _ts(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def state_from_subscriber(body: dict, entitlement_id: str, now: datetime | None = None) -> StoreState | None:
    """None when the customer never had the entitlement (nothing to record)."""
    now = now or datetime.now(timezone.utc)
    sub = body.get("subscriber") or {}
    ent = (sub.get("entitlements") or {}).get(entitlement_id)
    if not ent:
        return None
    product = ent.get("product_identifier")
    # A billing-retry grace period keeps access until it ends.
    expires = _ts(ent.get("grace_period_expires_date")) or _ts(ent.get("expires_date"))
    if expires is not None and expires <= now:
        return StoreState("expired", product, expires)
    info = (sub.get("subscriptions") or {}).get(product or "", {})
    if info.get("period_type") == "trial":
        status = "trial"
    elif info.get("unsubscribe_detected_at"):
        status = "cancelled"  # keeps access until expires_at
    else:
        status = "active"
    return StoreState(status, product, expires)
