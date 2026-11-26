"""Background worker: weekly stage notifications and trial-ending reminders.

Run it with ``python -m app.worker`` (loops), or ``python -m app.worker --once`` (from cron).
Every notification is idempotent thanks to ``notification_log`` (user_id, dedupe_key).
"""

from __future__ import annotations

import argparse
import asyncio
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import SessionLocal
from app.domain.age import AgeInputError
from app.models import Baby, DevelopmentWeek, DeviceToken, NotificationLog, SubscriptionState
from app.services.baby_service import infant_age
from app.services.notifications import LoggingSender, PushMessage, PushSender

log = logging.getLogger("worker")
TRIAL_REMINDER_WINDOW = timedelta(hours=48)


async def _claim(session: AsyncSession, user_id: int, key: str, payload: dict) -> bool:
    """Insert a dedupe row. Return True only the first time the key is seen."""
    res = await session.execute(
        pg_insert(NotificationLog)
        .values(user_id=user_id, dedupe_key=key, payload=payload)
        .on_conflict_do_nothing(constraint="uq_notification_dedupe")
        .returning(NotificationLog.id)
    )
    return res.scalar() is not None


async def _tokens(session: AsyncSession, user_id: int, *, weekly: bool) -> list[str]:
    q = select(DeviceToken.token).where(DeviceToken.user_id == user_id)
    if weekly:
        q = q.where(DeviceToken.weekly_updates.is_(True))
    return list(await session.scalars(q))


async def weekly_stage_notifications(session: AsyncSession, sender: PushSender) -> int:
    published = {
        w.week_number: w.title
        for w in await session.scalars(select(DevelopmentWeek).where(DevelopmentWeek.is_published.is_(True)))
    }
    sent = 0
    for baby in await session.scalars(select(Baby)):
        try:
            age = infant_age(baby)
        except AgeInputError:
            continue
        if age.curriculum_complete or age.active_week not in published:
            continue
        key = f"week:{baby.id}:{age.active_week}"
        if not await _claim(session, baby.user_id, key, {"week": age.active_week}):
            continue
        for token in await _tokens(session, baby.user_id, weekly=True):
            await sender.send(PushMessage(
                token=token,
                title=f"{baby.name} is starting Week {age.active_week}",
                body=f"{published[age.active_week]}: a few gentle new activities are ready.",
                data={"type": "week_start", "baby_id": str(baby.id), "week": str(age.active_week)},
            ))
            sent += 1
    await session.commit()
    return sent


async def trial_reminders(session: AsyncSession, sender: PushSender) -> int:
    now = datetime.now(timezone.utc)
    rows = await session.scalars(
        select(SubscriptionState).where(
            SubscriptionState.status == "trial",
            SubscriptionState.expires_at.is_not(None),
            SubscriptionState.expires_at > now,
            SubscriptionState.expires_at <= now + TRIAL_REMINDER_WINDOW,
        )
    )
    sent = 0
    for st in rows:
        key = f"trial-ending:{st.expires_at.date().isoformat()}"  # type: ignore[union-attr]
        if not await _claim(session, st.user_id, key, {"expires_at": st.expires_at.isoformat()}):  # type: ignore[union-attr]
            continue
        for token in await _tokens(session, st.user_id, weekly=False):
            await sender.send(PushMessage(
                token=token,
                title="Your free trial ends soon",
                body="No pressure. You can keep the full plan or continue with the free activities.",
                data={"type": "trial_ending"},
            ))
            sent += 1
    await session.commit()
    return sent


async def run_once(sender: PushSender | None = None) -> None:
    sender = sender or LoggingSender()
    async with SessionLocal() as session:
        w = await weekly_stage_notifications(session, sender)
        t = await trial_reminders(session, sender)
    log.info("worker pass: %d weekly, %d trial reminders", w, t)


async def main(loop_minutes: int, once: bool) -> None:
    while True:
        try:
            await run_once()
        except Exception:  # keep the loop alive and log the failure
            log.exception("worker pass failed")
        if once:
            return
        await asyncio.sleep(loop_minutes * 60)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    p = argparse.ArgumentParser()
    p.add_argument("--once", action="store_true")
    p.add_argument("--every", type=int, default=60, help="minutes between passes")
    a = p.parse_args()
    asyncio.run(main(a.every, a.once))
