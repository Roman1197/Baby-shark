"""Push notification delivery engine: devices, preferences and exactly-once event delivery.

Rules (quiet hours, dedup keys, deep-link data) live in app/domain/notifications.py. This module only
stores state and talks to the PushSender.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain import notifications as rules
from app.models import DevicePushToken, NotificationDelivery, NotificationPreference, User
from app.schemas.notifications import NotificationPreferencesUpdate, PushDeviceRegister
from app.services.notifications import PushMessage, PushSender

log = logging.getLogger("push")

# (locale) -> (title, body), so each device gets the text in its own language.
TextBuilder = Callable[[str], tuple[str, str]]


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ------------------------------------------------------------------ devices
async def register_device(session: AsyncSession, user: User, body: PushDeviceRegister) -> DevicePushToken:
    """Upsert by token. A token moves to the signed-in user; the same install's older tokens are retired."""
    dev = await session.scalar(select(DevicePushToken).where(DevicePushToken.fcm_token == body.fcm_token))
    if dev is None:
        dev = DevicePushToken(fcm_token=body.fcm_token)
        session.add(dev)
    dev.user_id = user.id
    dev.platform = body.platform
    dev.device_id = body.device_id
    dev.locale = body.locale
    dev.is_active = True
    dev.last_seen_at = _now()
    if body.device_id:
        await session.execute(
            update(DevicePushToken)
            .where(
                DevicePushToken.device_id == body.device_id,
                DevicePushToken.fcm_token != body.fcm_token,
                DevicePushToken.is_active.is_(True),
            )
            .values(is_active=False)
        )
    await session.commit()
    await session.refresh(dev)
    return dev


async def unregister_device(session: AsyncSession, user: User, fcm_token: str) -> None:
    """Sign-out or notifications turned off on the device. Idempotent; other users' tokens are untouched."""
    await session.execute(
        update(DevicePushToken)
        .where(DevicePushToken.fcm_token == fcm_token, DevicePushToken.user_id == user.id)
        .values(is_active=False)
    )
    await session.commit()


async def active_tokens(session: AsyncSession, user_id: int) -> list[DevicePushToken]:
    return list(await session.scalars(
        select(DevicePushToken).where(DevicePushToken.user_id == user_id, DevicePushToken.is_active.is_(True))
    ))


# ------------------------------------------------------------------ preferences
def default_preferences(user_id: int) -> NotificationPreference:
    return NotificationPreference(
        user_id=user_id, weekly_stage_enabled=True, daily_exercises_enabled=True,
        quiet_hours_start=rules.DEFAULT_QUIET_START, quiet_hours_end=rules.DEFAULT_QUIET_END,
        timezone=rules.DEFAULT_TIMEZONE,
    )


async def get_preferences(session: AsyncSession, user_id: int) -> NotificationPreference:
    """The stored row, or unsaved defaults when the parent never changed anything."""
    pref = await session.scalar(select(NotificationPreference).where(NotificationPreference.user_id == user_id))
    return pref or default_preferences(user_id)


async def update_preferences(
    session: AsyncSession, user: User, body: NotificationPreferencesUpdate
) -> NotificationPreference:
    pref = await session.scalar(select(NotificationPreference).where(NotificationPreference.user_id == user.id))
    if pref is None:
        pref = default_preferences(user.id)
        session.add(pref)
    for field, value in body.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(pref, field, value)
    await session.commit()
    await session.refresh(pref)
    return pref


# ------------------------------------------------------------------ delivery
@dataclass(frozen=True)
class DeliveryOutcome:
    delivery: NotificationDelivery | None  # None: another worker holds this event right now
    tokens_attempted: int = 0
    tokens_deactivated: int = 0


async def deliver(
    session: AsyncSession,
    sender: PushSender,
    *,
    dedup_key: str,
    event_type: str,
    user_id: int,
    baby_id: int | None,
    route: str,
    week_number: int | None,
    texts: TextBuilder,
    enabled: bool,
    pref: NotificationPreference,
    now: datetime | None = None,
    respect_quiet_hours: bool = True,
) -> DeliveryOutcome:
    """Deliver one event at most once.

    The unique dedup_key row is claimed first (insert or skip), then locked, so parallel workers can't
    send the same event twice. Final statuses (sent, skipped_disabled) are never retried; pending,
    failed and skipped_quiet_hours rows are retried on the next call.
    """
    now = now or _now()
    await session.execute(
        pg_insert(NotificationDelivery)
        .values(
            dedup_key=dedup_key, event_type=event_type, user_id=user_id, baby_id=baby_id,
            payload_json={"event_id": f"evt_{uuid4().hex}"}, status=rules.PENDING,
        )
        .on_conflict_do_nothing(constraint="uq_notification_delivery_dedup")
    )
    row = await session.scalar(
        select(NotificationDelivery)
        .where(NotificationDelivery.dedup_key == dedup_key)
        .with_for_update(skip_locked=True)
    )
    if row is None:
        await session.commit()
        return DeliveryOutcome(None)
    if row.status in rules.FINAL_STATUSES:
        await session.commit()
        return DeliveryOutcome(row)

    event_id = (row.payload_json or {}).get("event_id") or f"evt_{uuid4().hex}"
    data = rules.deep_link_data(
        route=route, event_type=event_type, event_id=event_id, baby_id=baby_id, week_number=week_number
    )
    local = rules.local_now(now, pref.timezone)
    decision = rules.gate(
        enabled=enabled, local=local.time(), quiet_start=pref.quiet_hours_start, quiet_end=pref.quiet_hours_end,
        respect_quiet_hours=respect_quiet_hours,
    )
    payload: dict = {"event_id": event_id, "data": data}
    if not decision.send:
        row.status, row.error_code, row.payload_json = decision.status, None, payload
        await session.commit()
        return DeliveryOutcome(row)

    tokens = await active_tokens(session, user_id)
    if not tokens:
        row.status, row.error_code, row.payload_json = rules.PENDING, "NO_ACTIVE_TOKENS", payload
        await session.commit()
        return DeliveryOutcome(row)

    channel = rules.EVENT_CHANNEL.get(event_type, rules.CHANNEL_GENERAL)
    first_id: str | None = None
    last_error: str | None = None
    deactivated = 0
    for tok in tokens:
        title, body = texts(tok.locale or "en")
        payload.setdefault("notification", {"title": title, "body": body, "locale": tok.locale})
        res = await sender.send(PushMessage(token=tok.fcm_token, title=title, body=body, data=data, channel_id=channel))
        if res.ok:
            first_id = first_id or res.message_id
            tok.last_seen_at = now
        else:
            last_error = res.error_code or "UNKNOWN"
            if last_error in rules.INVALID_TOKEN_CODES:
                tok.is_active = False
                deactivated += 1
    if first_id:
        row.status, row.fcm_message_id, row.error_code, row.sent_at = rules.SENT, first_id, None, now
    else:
        row.status, row.error_code = rules.FAILED, last_error
    row.payload_json = payload
    await session.commit()
    if deactivated:
        log.info("deactivated %d invalid FCM token(s) for user %d", deactivated, user_id)
    return DeliveryOutcome(row, tokens_attempted=len(tokens), tokens_deactivated=deactivated)


async def admin_test_send(session: AsyncSession, sender: PushSender, admin: User, req) -> DeliveryOutcome:
    """Manual send from the admin portal or curl (POST /admin/notifications/test-send)."""
    from fastapi import HTTPException, status

    from app.models import Baby

    user_id = req.user_id or admin.id
    if await session.get(User, user_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    if req.baby_id is not None:
        baby = await session.get(Baby, req.baby_id)
        if baby is None or baby.user_id != user_id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Baby not found for this user")
    pref = await get_preferences(session, user_id)
    return await deliver(
        session, sender,
        dedup_key=f"{rules.ADMIN_TEST}:{uuid4().hex}", event_type=rules.ADMIN_TEST, user_id=user_id,
        baby_id=req.baby_id, route=req.route, week_number=req.week_number,
        texts=lambda _loc: (req.title, req.body),
        enabled=True, pref=pref, respect_quiet_hours=req.respect_preferences,
    )
