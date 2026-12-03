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

from app.fs import FsSession

from app.config import get_settings
from app.db import SessionLocal
from app.domain import notifications as rules
from app.domain.age import AgeInputError
from app.i18n import localized
from app.i18n.messages import msg
from app.models import Baby, DevelopmentWeek, NotificationDelivery, NotificationPreference, SubscriptionState
from app.services import content_cache, push_service
from app.services.baby_service import infant_age
from app.services.notifications import PushSender, get_push_sender

log = logging.getLogger("worker")
TRIAL_REMINDER_WINDOW = timedelta(hours=48)
BATCH = 2000


@dataclass
class Event:
    dedup_key: str
    kwargs: dict[str, Any] = field(default_factory=dict)  # the rest of push_service.deliver's arguments


async def _preferences(session: FsSession, babies: list[Baby] | None = None) -> dict[int, NotificationPreference]:
    """Push settings by user: of the given babies' parents only, or of everyone."""
    if babies is None:
        return {p.user_id: p for p in await session.find(NotificationPreference)}
    ids = sorted({b.user_id for b in babies})
    out: dict[int, NotificationPreference] = {}
    for i in range(0, len(ids), 30):  # Firestore 'in' takes at most 30 values
        out |= {p.user_id: p for p in await session.find(NotificationPreference, ("user_id", "in", ids[i:i + 30]))}
    return out


async def _published(session: FsSession, weeks: set[int] | None = None) -> dict[int, DevelopmentWeek]:
    """Published weeks: only the given week numbers (one read for the list, then those weeks), or all of them."""
    if weeks is None:
        return {w.week_number: w for w in await session.find(DevelopmentWeek, is_published=True)}
    wanted = sorted(weeks & await content_cache.published_weeks(session))
    out: dict[int, DevelopmentWeek] = {}
    for i in range(0, len(wanted), 30):
        out |= {w.week_number: w for w in await session.find(DevelopmentWeek, ("week_number", "in", wanted[i:i + 30]))}
    return out


async def _due(session: FsSession, now: datetime) -> list[Baby]:
    """Babies whose push_due_at has come: the only ones a pass reads (not every baby every 15 minutes)."""
    return await session.find(Baby, ("push_due_at", "<=", now), order_by="push_due_at", limit=BATCH)


def next_due(baby: Baby, pref: NotificationPreference, now: datetime) -> datetime | None:
    """The next moment this baby may need a push: its daily-plan minute, or the morning its next week starts
    (at the end of quiet hours, so the weekly message isn't held back). None once the curriculum is done."""
    local = rules.local_now(now, pref.timezone)
    try:
        age = infant_age(baby, today=local.date())
    except AgeInputError:
        return now + timedelta(days=1)
    if age.curriculum_complete:
        return None
    slot = rules.DAILY_PLAN_LOCAL_HOUR * 60 + baby.id % rules.DAILY_PLAN_SPREAD_MINUTES
    daily = local.replace(hour=slot // 60, minute=slot % 60, second=0, microsecond=0)
    if daily <= local:
        daily += timedelta(days=1)
    start = datetime.combine(local.date() + timedelta(days=7 - age.day_in_week), pref.quiet_hours_end, local.tzinfo)
    return min(daily, start).astimezone(timezone.utc)


async def _babies(session: FsSession) -> AsyncIterator[list[Baby]]:
    """All babies, BATCH at a time, in id order (keyset pagination: no long-open cursor)."""
    last_id = 0
    while True:
        rows = await session.find(Baby, ("id", ">", last_id), order_by="id", limit=BATCH)
        if not rows:
            return
        yield rows
        last_id = rows[-1].id


async def _batches(session: FsSession, babies: list[Baby] | None) -> AsyncIterator[list[Baby]]:
    if babies is not None:
        yield babies
        return
    async for batch in _babies(session):
        yield batch


async def _already_final(keys: list[str]) -> set[str]:
    """Dedup keys among `keys` that are sent or skipped_disabled, so they are not even tried again."""
    if not keys:
        return set()
    s = SessionLocal()
    final: set[str] = set()
    for i in range(0, len(keys), 30):  # Firestore 'in' takes at most 30 values
        rows = await s.find(NotificationDelivery, ("dedup_key", "in", keys[i:i + 30]))
        final |= {r.dedup_key for r in rows if r.status in rules.FINAL_STATUSES}
    return final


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
    session: FsSession, sender: PushSender, now: datetime | None = None, babies: list[Baby] | None = None
) -> int:
    """Emit baby_week_advanced for each baby whose current week (0..52) hasn't been notified yet.

    The week comes from the central age rules (adjusted age for premature babies), on the parent's
    local date. Only published weeks are announced, so the deep link never lands on "coming soon".
    """
    now = now or datetime.now(timezone.utc)
    prefs = await _preferences(session, babies)
    published = await _published(session) if babies is None else None
    sent = 0
    async for batch in _batches(session, babies):
        ages = []
        for baby in batch:
            pref = prefs.get(baby.user_id) or push_service.default_preferences(baby.user_id)
            try:
                ages.append((baby, pref, infant_age(baby, today=rules.local_now(now, pref.timezone).date())))
            except AgeInputError:
                continue
        if babies is not None:
            published = await _published(session, {a.active_week for _, _, a in ages})
        assert published is not None
        events: list[Event] = []
        for baby, pref, age in ages:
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


async def emit_daily_plan_ready(
    session: FsSession, sender: PushSender, now: datetime | None = None, babies: list[Baby] | None = None
) -> int:
    """Emit daily_plan_ready once per baby per local day, from the baby's slot in 09:00–09:44 local time.

    Skipped on the first day of a week when the weekly notification is on (that one already says it).
    """
    now = now or datetime.now(timezone.utc)
    prefs = await _preferences(session, babies)
    published = set(await _published(session)) if babies is None else await content_cache.published_weeks(session)
    sent = 0
    async for batch in _batches(session, babies):
        events: list[Event] = []
        for baby in batch:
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


async def trial_reminders(session: FsSession, sender: PushSender, now: datetime | None = None) -> int:
    now = now or datetime.now(timezone.utc)
    prefs = await _preferences(session)
    # Composite index (status, expires_at): firestore.indexes.json. Reads only the trials ending soon.
    rows = await session.find(SubscriptionState, ("expires_at", ">", now),
                              ("expires_at", "<=", now + TRIAL_REMINDER_WINDOW), status="trial")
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
    w = d = 0
    async with SessionLocal() as session:
        # Only babies whose push_due_at has come, then each gets its next due time: a pass with nothing due
        # costs two reads, whatever the number of parents.
        while due := await _due(session, started):
            w += await check_and_emit_weekly_advancements(session, sender, started, babies=due)
            d += await emit_daily_plan_ready(session, sender, started, babies=due)
            prefs = await _preferences(session, due)
            for baby in due:
                pref = prefs.get(baby.user_id) or push_service.default_preferences(baby.user_id)
                baby.push_due_at = next_due(baby, pref, started)
            await session.commit()
            if len(due) < BATCH:
                break
        t = await trial_reminders(session, sender, started)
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
