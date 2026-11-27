"""Background worker: push notification events (FCM).

Run it with ``python -m app.worker`` (loops), or ``python -m app.worker --once`` (from cron).
Events:
  baby_week_advanced  a baby enters a new week 0..52 (dedup: baby_week_advanced:{baby}:week_{n})
  daily_plan_ready    today's activities, at or after 09:00 local time (dedup per baby and local date)
  trial_ending_soon   the free trial ends within 48 hours
Every event is delivered at most once (notification_deliveries.dedup_key is unique). Preferences and
quiet hours are applied by app.services.push_service; held-back events go out on a later pass.
"""

from __future__ import annotations

import argparse
import asyncio
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import SessionLocal
from app.domain import notifications as rules
from app.domain.age import AgeInputError
from app.i18n import localized
from app.i18n.messages import msg
from app.models import Baby, DevelopmentWeek, NotificationPreference, SubscriptionState
from app.services import push_service
from app.services.baby_service import infant_age
from app.services.notifications import PushSender, get_push_sender

log = logging.getLogger("worker")
TRIAL_REMINDER_WINDOW = timedelta(hours=48)


async def _preferences(session: AsyncSession) -> dict[int, NotificationPreference]:
    return {p.user_id: p for p in await session.scalars(select(NotificationPreference))}


async def _published(session: AsyncSession) -> dict[int, DevelopmentWeek]:
    return {
        w.week_number: w
        for w in await session.scalars(select(DevelopmentWeek).where(DevelopmentWeek.is_published.is_(True)))
    }


async def check_and_emit_weekly_advancements(
    session: AsyncSession, sender: PushSender, now: datetime | None = None
) -> int:
    """Emit baby_week_advanced for each baby whose current week (0..52) hasn't been notified yet.

    The week comes from the central age rules (adjusted age for premature babies), on the parent's
    local date. Only published weeks are announced, so the deep link never lands on "coming soon".
    """
    now = now or datetime.now(timezone.utc)
    prefs, published = await _preferences(session), await _published(session)
    sent = 0
    for baby in list(await session.scalars(select(Baby))):
        pref = prefs.get(baby.user_id) or push_service.default_preferences(baby.user_id)
        try:
            age = infant_age(baby, today=rules.local_now(now, pref.timezone).date())
        except AgeInputError:
            continue
        week = age.active_week
        if age.curriculum_complete or not rules.valid_week(week) or week not in published:
            continue
        wk = published[week]
        out = await push_service.deliver(
            session, sender,
            dedup_key=rules.week_advanced_key(baby.id, week), event_type=rules.BABY_WEEK_ADVANCED,
            user_id=baby.user_id, baby_id=baby.id, route=rules.ROUTE_WEEK_DETAIL, week_number=week,
            texts=lambda loc, b=baby, w=wk, n=week: (
                msg(loc, "push_week_title", name=b.name, n=n),
                msg(loc, "push_week_body", title=localized(w.translations, loc, "title", w.title)),
            ),
            enabled=pref.weekly_stage_enabled, pref=pref, now=now,
        )
        sent += bool(out.delivery and out.delivery.status == rules.SENT and out.tokens_attempted)
    return sent


async def emit_daily_plan_ready(session: AsyncSession, sender: PushSender, now: datetime | None = None) -> int:
    """Emit daily_plan_ready once per baby per local day, from 09:00 local time.

    Skipped on the first day of a week when the weekly notification is on (that one already says it).
    """
    now = now or datetime.now(timezone.utc)
    prefs, published = await _preferences(session), await _published(session)
    sent = 0
    for baby in list(await session.scalars(select(Baby))):
        pref = prefs.get(baby.user_id) or push_service.default_preferences(baby.user_id)
        local = rules.local_now(now, pref.timezone)
        if local.hour < rules.DAILY_PLAN_LOCAL_HOUR:
            continue
        try:
            age = infant_age(baby, today=local.date())
        except AgeInputError:
            continue
        if age.curriculum_complete or age.active_week not in published:
            continue
        if age.day_in_week == 0 and pref.weekly_stage_enabled:
            continue
        out = await push_service.deliver(
            session, sender,
            dedup_key=rules.daily_plan_key(baby.id, local.date().isoformat()), event_type=rules.DAILY_PLAN_READY,
            user_id=baby.user_id, baby_id=baby.id, route=rules.ROUTE_TODAY, week_number=age.active_week,
            texts=lambda loc, b=baby: (
                msg(loc, "push_daily_title", name=b.name),
                msg(loc, "push_daily_body", n=b.preferred_minutes),
            ),
            enabled=pref.daily_exercises_enabled, pref=pref, now=now,
        )
        sent += bool(out.delivery and out.delivery.status == rules.SENT and out.tokens_attempted)
    return sent


async def trial_reminders(session: AsyncSession, sender: PushSender, now: datetime | None = None) -> int:
    now = now or datetime.now(timezone.utc)
    prefs = await _preferences(session)
    rows = list(await session.scalars(
        select(SubscriptionState).where(
            SubscriptionState.status == "trial",
            SubscriptionState.expires_at.is_not(None),
            SubscriptionState.expires_at > now,
            SubscriptionState.expires_at <= now + TRIAL_REMINDER_WINDOW,
        )
    ))
    sent = 0
    for st in rows:
        pref = prefs.get(st.user_id) or push_service.default_preferences(st.user_id)
        out = await push_service.deliver(
            session, sender,
            dedup_key=rules.trial_ending_key(st.user_id, st.expires_at.date().isoformat()),  # type: ignore[union-attr]
            event_type=rules.TRIAL_ENDING_SOON, user_id=st.user_id, baby_id=None,
            route=rules.ROUTE_TODAY, week_number=None,
            texts=lambda loc: (msg(loc, "push_trial_title"), msg(loc, "push_trial_body")),
            enabled=True, pref=pref, now=now,
        )
        sent += bool(out.delivery and out.delivery.status == rules.SENT and out.tokens_attempted)
    return sent


async def run_once(sender: PushSender | None = None) -> None:
    sender = sender or get_push_sender()
    async with SessionLocal() as session:
        w = await check_and_emit_weekly_advancements(session, sender)
        d = await emit_daily_plan_ready(session, sender)
        t = await trial_reminders(session, sender)
    log.info("worker pass: %d weekly, %d daily, %d trial notifications sent", w, d, t)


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
