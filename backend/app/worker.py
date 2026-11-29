"""Background worker: push notification events (FCM).

Run it with ``python -m app.worker`` (loops), or ``python -m app.worker --once`` (from cron).
Events:
  baby_week_advanced  a baby enters a new week 0..52 (dedup: baby_week_advanced:{baby}:week_{n})
  daily_plan_ready    today's activities, at or after 09:00 local time (dedup per baby and local date)
  trial_ending_soon   the free trial ends within 48 hours
Every event is delivered at most once (notification_deliveries.dedup_key is unique). Preferences and
quiet hours are applied by app.services.push_service; held-back events go out on a later pass.

Scale (see docs/SCALING.md): babies are streamed in batches of BATCH, so memory stays flat at any user
count. Each batch skips events that are already final with one query, then delivers the rest in parallel
(``worker_concurrency`` at a time, each with its own DB session). Run only one worker container: the
dedup row lock keeps a second one safe, but it would only add load.
"""

from __future__ import annotations

import argparse
import asyncio
import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db import SessionLocal
from app.domain import notifications as rules
from app.domain.age import AgeInputError
from app.i18n import localized
from app.i18n.messages import msg
from app.models import Baby, DevelopmentWeek, NotificationDelivery, NotificationPreference, SubscriptionState
from app.services import push_service
from app.services.baby_service import infant_age
from app.services.notifications import PushSender, get_push_sender

log = logging.getLogger("worker")
TRIAL_REMINDER_WINDOW = timedelta(hours=48)
BATCH = 2000


@dataclass
class Event:
    dedup_key: str
    kwargs: dict[str, Any] = field(default_factory=dict)  # the rest of push_service.deliver's arguments


async def _preferences(session: AsyncSession) -> dict[int, NotificationPreference]:
    return {p.user_id: p for p in await session.scalars(select(NotificationPreference))}


async def _published(session: AsyncSession) -> dict[int, DevelopmentWeek]:
    return {
        w.week_number: w
        for w in await session.scalars(select(DevelopmentWeek).where(DevelopmentWeek.is_published.is_(True)))
    }


async def _babies(session: AsyncSession) -> AsyncIterator[list[Baby]]:
    """All babies, BATCH at a time, in id order (keyset pagination: no long-open cursor)."""
    last_id = 0
    while True:
        rows = list(await session.scalars(select(Baby).where(Baby.id > last_id).order_by(Baby.id).limit(BATCH)))
        if not rows:
            return
        yield rows
        last_id = rows[-1].id


async def _already_final(keys: list[str]) -> set[str]:
    """Dedup keys among `keys` that are sent or skipped_disabled, so they are not even tried again."""
    if not keys:
        return set()
    async with SessionLocal() as s:
        return set(await s.scalars(
            select(NotificationDelivery.dedup_key).where(
                NotificationDelivery.dedup_key.in_(keys), NotificationDelivery.status.in_(rules.FINAL_STATUSES)
            )
        ))


async def deliver_all(sender: PushSender, events: list[Event], concurrency: int | None = None) -> int:
    """Deliver events in parallel, each in its own session. Returns how many were sent to at least one device."""
    final = await _already_final([e.dedup_key for e in events])
    todo = [e for e in events if e.dedup_key not in final]
    if not todo:
        return 0
    gate = asyncio.Semaphore(max(1, concurrency or get_settings().worker_concurrency))

    async def one(e: Event) -> bool:
        async with gate:
            try:
                async with SessionLocal() as s:
                    out = await push_service.deliver(s, sender, dedup_key=e.dedup_key, **e.kwargs)
            except Exception:  # one bad event must not stop the batch
                log.exception("delivery failed for %s", e.dedup_key)
                return False
            return bool(out.delivery and out.delivery.status == rules.SENT and out.tokens_attempted)

    return sum(await asyncio.gather(*(one(e) for e in todo)))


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
    async for babies in _babies(session):
        events: list[Event] = []
        for baby in babies:
            pref = prefs.get(baby.user_id) or push_service.default_preferences(baby.user_id)
            try:
                age = infant_age(baby, today=rules.local_now(now, pref.timezone).date())
            except AgeInputError:
                continue
            week = age.active_week
            if age.curriculum_complete or not rules.valid_week(week) or week not in published:
                continue
            wk = published[week]
            events.append(Event(rules.week_advanced_key(baby.id, week), dict(
                event_type=rules.BABY_WEEK_ADVANCED,
                user_id=baby.user_id, baby_id=baby.id, route=rules.ROUTE_WEEK_DETAIL, week_number=week,
                texts=lambda loc, name=baby.name, w=wk, n=week: (
                    msg(loc, "push_week_title", name=name, n=n),
                    msg(loc, "push_week_body", title=localized(w.translations, loc, "title", w.title)),
                ),
                enabled=pref.weekly_stage_enabled, pref=pref, now=now,
            )))
        sent += await deliver_all(sender, events)
    return sent


async def emit_daily_plan_ready(session: AsyncSession, sender: PushSender, now: datetime | None = None) -> int:
    """Emit daily_plan_ready once per baby per local day, from the baby's slot in 09:00–09:44 local time.

    Skipped on the first day of a week when the weekly notification is on (that one already says it).
    """
    now = now or datetime.now(timezone.utc)
    prefs, published = await _preferences(session), await _published(session)
    sent = 0
    async for babies in _babies(session):
        events: list[Event] = []
        for baby in babies:
            pref = prefs.get(baby.user_id) or push_service.default_preferences(baby.user_id)
            local = rules.local_now(now, pref.timezone)
            if not rules.daily_plan_due(local, baby.id):
                continue
            try:
                age = infant_age(baby, today=local.date())
            except AgeInputError:
                continue
            if age.curriculum_complete or age.active_week not in published:
                continue
            if age.day_in_week == 0 and pref.weekly_stage_enabled:
                continue
            events.append(Event(rules.daily_plan_key(baby.id, local.date().isoformat()), dict(
                event_type=rules.DAILY_PLAN_READY,
                user_id=baby.user_id, baby_id=baby.id, route=rules.ROUTE_TODAY, week_number=age.active_week,
                texts=lambda loc, name=baby.name, minutes=baby.preferred_minutes: (
                    msg(loc, "push_daily_title", name=name),
                    msg(loc, "push_daily_body", n=minutes),
                ),
                enabled=pref.daily_exercises_enabled, pref=pref, now=now,
            )))
        sent += await deliver_all(sender, events)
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
    events = [
        Event(
            rules.trial_ending_key(st.user_id, st.expires_at.date().isoformat()),  # type: ignore[union-attr]
            dict(
                event_type=rules.TRIAL_ENDING_SOON, user_id=st.user_id, baby_id=None,
                route=rules.ROUTE_TODAY, week_number=None,
                texts=lambda loc: (msg(loc, "push_trial_title"), msg(loc, "push_trial_body")),
                enabled=True, pref=prefs.get(st.user_id) or push_service.default_preferences(st.user_id), now=now,
            ),
        )
        for st in rows
    ]
    sent = 0
    for i in range(0, len(events), BATCH):
        sent += await deliver_all(sender, events[i:i + BATCH])
    return sent


async def run_once(sender: PushSender | None = None) -> None:
    sender = sender or get_push_sender()
    started = datetime.now(timezone.utc)
    async with SessionLocal() as session:
        w = await check_and_emit_weekly_advancements(session, sender)
        d = await emit_daily_plan_ready(session, sender)
        t = await trial_reminders(session, sender)
    secs = (datetime.now(timezone.utc) - started).total_seconds()
    log.info("worker pass: %d weekly, %d daily, %d trial notifications sent in %.1fs", w, d, t, secs)


def _report(exc: BaseException) -> None:
    try:
        import sentry_sdk

        sentry_sdk.capture_exception(exc)
    except ImportError:
        pass


async def main(loop_minutes: int, once: bool) -> None:
    while True:
        try:
            await run_once()
        except Exception as exc:  # keep the loop alive, log the failure and report it
            log.exception("worker pass failed")
            _report(exc)
        if once:
            return
        await asyncio.sleep(loop_minutes * 60)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    from app.observability import init_error_reporting

    init_error_reporting("worker")
    p = argparse.ArgumentParser()
    p.add_argument("--once", action="store_true")
    p.add_argument("--every", type=int, default=5, help="minutes between passes")
    a = p.parse_args()
    asyncio.run(main(a.every, a.once))
