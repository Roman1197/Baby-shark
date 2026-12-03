"""Push notifications end to end against Firestore (the emulator): endpoints, delivery engine and worker events.

Runs only when FIRESTORE_EMULATOR_HOST is set (CI). FCM is replaced by RecordingSender.
"""

import asyncio
import os
from datetime import date, datetime, time, timedelta, timezone

import pytest

TEST_DB = os.environ.get("FIRESTORE_EMULATOR_HOST")
pytestmark = pytest.mark.skipif(not TEST_DB, reason="FIRESTORE_EMULATOR_HOST not set")

NOON_UTC = datetime.combine(date.today(), time(12, 0), tzinfo=timezone.utc)


@pytest.fixture(scope="module")
def env():
    os.environ["BS_DATABASE_URL"] = TEST_DB  # type: ignore[assignment]
    httpx = pytest.importorskip("httpx")
    from app.db import SessionLocal
    from tests.fs_testing import reset_firestore
    from app.deps import push_sender
    from app.main import app
    from app.services.notifications import RecordingSender
    from seed import seed_content, seed_users

    sender = RecordingSender()
    app.dependency_overrides[push_sender] = lambda: sender

    async def setup():
        await reset_firestore()
        async with SessionLocal() as s:
            await seed_content(s)
            await seed_users(s, demo=False)
            await s.commit()

    loop = asyncio.new_event_loop()
    loop.run_until_complete(setup())
    transport = httpx.ASGITransport(app=app)

    def call(method, url, token=None, **kw):
        async def go():
            async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
                headers = {"Authorization": f"Bearer {token}"} if token else {}
                return await c.request(method, url, headers=headers, **kw)
        return loop.run_until_complete(go())

    def run(job, now=NOON_UTC):
        async def go():
            async with SessionLocal() as s:
                return await job(s, sender, now)
        return loop.run_until_complete(go())

    def deliveries(**where):
        from app.models import NotificationDelivery

        async def go():
            async with SessionLocal() as s:
                return sorted(await s.find(NotificationDelivery, **where), key=lambda d: d.id)
        return loop.run_until_complete(go())

    def user_id(email):
        from app.models import User

        async def go():
            async with SessionLocal() as s:
                user = await s.first(User, email=email)
                return user.id if user else None
        return loop.run_until_complete(go())

    yield {"call": call, "run": run, "sender": sender, "deliveries": deliveries, "user_id": user_id}
    app.dependency_overrides.clear()
    loop.close()


def _parent(call, email, days_old=17):
    token = call("POST", "/auth/register", json={"email": email, "password": "Sunshine2026"}).json()["access_token"]
    birth = (date.today() - timedelta(days=days_old)).isoformat()
    baby = call("POST", "/me/babies", token, json={"name": "Noa", "birth_date": birth}).json()
    return token, baby


def test_devices_and_preferences(env):
    call = env["call"]
    token, _ = _parent(call, "push1@example.com")

    r = call("GET", "/notifications/preferences", token)
    assert r.status_code == 200
    assert r.json() == {"weekly_stage_enabled": True, "daily_exercises_enabled": True,
                        "quiet_hours_start": "21:30", "quiet_hours_end": "08:30", "timezone": "UTC"}

    r = call("PATCH", "/notifications/preferences", token,
             json={"daily_exercises_enabled": False, "quiet_hours_start": "22:00", "timezone": "Asia/Jerusalem"})
    assert r.status_code == 200, r.text
    assert r.json()["daily_exercises_enabled"] is False and r.json()["quiet_hours_start"] == "22:00"
    assert r.json()["weekly_stage_enabled"] is True  # untouched
    assert call("PATCH", "/notifications/preferences", token, json={"timezone": "Mars/Base"}).status_code == 422

    body = {"platform": "android", "fcm_token": "tok-push1-aaaaaaaa", "device_id": "pixel-1", "locale": "he"}
    r = call("POST", "/notifications/devices/register", token, json=body)
    assert r.status_code == 200 and r.json()["is_active"] is True
    # Same install, new token: the old one is retired.
    r = call("POST", "/notifications/devices/register", token, json={**body, "fcm_token": "tok-push1-bbbbbbbb"})
    assert r.status_code == 200
    assert call("POST", "/notifications/devices/register", token,
                json={**body, "platform": "web"}).status_code == 422
    assert call("POST", "/notifications/devices/unregister", token,
                json={"fcm_token": "tok-push1-bbbbbbbb"}).status_code == 204
    assert call("GET", "/notifications/preferences").status_code == 401


def test_week_advanced_once_with_quiet_hours_and_bad_tokens(env):
    from app.worker import check_and_emit_weekly_advancements as weekly

    call, sender = env["call"], env["sender"]
    token, baby = _parent(call, "push2@example.com")
    for t in ("tok-push2-good-1111", "tok-push2-dead-2222"):
        call("POST", "/notifications/devices/register", token, json={"platform": "ios", "fcm_token": t, "locale": "ru"})
    sender.fail["tok-push2-dead-2222"] = "UNREGISTERED"
    key = f"baby_week_advanced:{baby['id']}:week_2"

    # 23:00 UTC is inside the default quiet hours: held back, not dropped.
    env["run"](weekly, NOON_UTC.replace(hour=23))
    (d,) = env["deliveries"](dedup_key=key)
    assert d.status == "skipped_quiet_hours"

    before = len(sender.sent)
    env["run"](weekly)  # noon: goes out
    (d,) = env["deliveries"](dedup_key=key)
    assert d.status == "sent" and d.fcm_message_id and d.sent_at
    mine = [m for m in sender.sent[before:] if m.token == "tok-push2-good-1111"]
    assert len(mine) == 1
    m = mine[0]
    assert m.data["route"] == "week_detail" and m.data["week_number"] == "2"
    assert m.data["baby_id"] == str(baby["id"]) and m.data["event_type"] == "baby_week_advanced"
    assert m.data["event_id"].startswith("evt_") and m.channel_id == "weekly_stage"
    assert "неделя 2" in m.title  # device locale

    # The dead token was deactivated; a second pass sends nothing new (dedup).
    env["run"](weekly)
    assert [x for x in sender.sent[before:] if x.token == "tok-push2-good-1111"] == mine
    r = call("POST", "/notifications/devices/register", token,
             json={"platform": "ios", "fcm_token": "tok-push2-dead-2222"})
    assert r.json()["is_active"] is True  # re-registering revives it


def test_disabled_preferences_and_daily_plan(env):
    from app.worker import check_and_emit_weekly_advancements as weekly
    from app.worker import emit_daily_plan_ready as daily

    call, sender = env["call"], env["sender"]
    token, baby = _parent(call, "push3@example.com")
    call("POST", "/notifications/devices/register", token, json={"platform": "android", "fcm_token": "tok-push3-cccc"})
    call("PATCH", "/notifications/preferences", token, json={"weekly_stage_enabled": False})

    env["run"](weekly)
    (d,) = env["deliveries"](dedup_key=f"baby_week_advanced:{baby['id']}:week_2")
    assert d.status == "skipped_disabled"

    env["run"](daily, NOON_UTC.replace(hour=7))  # before 09:00 local: nothing yet
    assert env["deliveries"](event_type="daily_plan_ready", baby_id=baby["id"]) == []
    env["run"](daily)
    env["run"](daily)
    (d,) = env["deliveries"](event_type="daily_plan_ready", baby_id=baby["id"])
    assert d.status == "sent" and d.dedup_key == f"daily_plan_ready:{baby['id']}:{date.today().isoformat()}"
    (m,) = [x for x in sender.sent if x.token == "tok-push3-cccc"]
    assert m.data["route"] == "today" and m.channel_id == "daily_plan"


def test_admin_test_send(env):
    call, sender = env["call"], env["sender"]
    parent_token, baby = _parent(call, "push4@example.com")
    call("POST", "/notifications/devices/register", parent_token,
         json={"platform": "android", "fcm_token": "tok-push4-dddd"})
    req = {"route": "week_detail", "baby_id": baby["id"], "week_number": 2}

    assert call("POST", "/admin/notifications/test-send", parent_token, json=req).status_code == 403
    admin = call("POST", "/auth/login", json={"email": "admin@example.com", "password": "admin12345"}).json()["access_token"]
    assert call("POST", "/admin/notifications/test-send", admin, json={**req, "week_number": 53}).status_code == 422
    assert call("POST", "/admin/notifications/test-send", admin, json={"route": "week_detail"}).status_code == 422
    user_id = env["user_id"]("push4@example.com")

    r = call("POST", "/admin/notifications/test-send", admin, json={**req, "user_id": user_id})
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["delivery"]["status"] == "sent" and out["tokens_attempted"] == 1
    assert out["delivery"]["payload_json"]["data"]["route"] == "week_detail"
    assert sender.sent[-1].token == "tok-push4-dddd"

    r = call("POST", "/admin/notifications/test-send", admin, json={"user_id": user_id, "baby_id": 999999})
    assert r.status_code == 404


def test_worker_pass_reads_only_due_babies_and_plans_the_next_push(env):
    from app.models import Baby
    from app.worker import run_once

    call, sender = env["call"], env["sender"]
    token, baby = _parent(call, "push9@example.com")
    call("POST", "/notifications/devices/register", token, json={"platform": "android", "fcm_token": "tok-push9-aaaa"})

    async def one_pass(s, sender_, now):
        await run_once(sender_)
        return (await s.get(Baby, baby["id"])).push_due_at

    due = env["run"](one_pass)
    assert due > datetime.now(timezone.utc)  # planned for later, so the next passes skip this baby
    (_,) = env["deliveries"](dedup_key=f"baby_week_advanced:{baby['id']}:week_2")  # its week was announced once
    before = len(sender.sent)
    env["run"](one_pass)
    assert len(sender.sent) == before  # nothing due: nothing read, nothing sent


def test_next_due_is_the_daily_minute_or_the_next_week_morning():
    from app.models import Baby
    from app.services.push_service import default_preferences
    from app.worker import next_due

    baby = Baby(id=10, user_id=1, name="Noa", birth_date=date(2026, 1, 1))  # slot 09:10 (10 % 45)
    pref = default_preferences(1)
    at_8 = datetime(2026, 1, 20, 8, 0, tzinfo=timezone.utc)  # day 19: week 2, day 5
    assert next_due(baby, pref, at_8) == datetime(2026, 1, 20, 9, 10, tzinfo=timezone.utc)
    at_10 = datetime(2026, 1, 20, 10, 0, tzinfo=timezone.utc)
    assert next_due(baby, pref, at_10) == datetime(2026, 1, 21, 9, 10, tzinfo=timezone.utc)
    sat = datetime(2026, 1, 21, 22, 0, tzinfo=timezone.utc)  # day 20 (week 2, day 6): week 3 starts tomorrow
    assert next_due(baby, pref, sat) == datetime(2026, 1, 22, 8, 30, tzinfo=timezone.utc)  # end of quiet hours
    done = Baby(id=11, user_id=1, name="Ari", birth_date=date(2024, 1, 1))
    assert next_due(done, pref, at_8) is None
