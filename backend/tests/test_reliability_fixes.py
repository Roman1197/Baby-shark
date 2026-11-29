"""Regression tests for the reliability fixes: parent's time zone, RevenueCat webhook ordering/transfers/unknown
users, and the sign-up race. Needs PostgreSQL (BS_TEST_DATABASE_URL), like the other API tests."""

import asyncio
import os
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

TEST_DB = os.environ.get("BS_TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not TEST_DB, reason="BS_TEST_DATABASE_URL not set")


@pytest.fixture(scope="module")
def call():
    os.environ["BS_DATABASE_URL"] = TEST_DB  # type: ignore[assignment]
    httpx = pytest.importorskip("httpx")
    from app.db import Base, engine
    from app.main import app

    async def setup():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
            await conn.run_sync(Base.metadata.create_all)

    loop = asyncio.new_event_loop()
    loop.run_until_complete(setup())
    transport = httpx.ASGITransport(app=app)

    def go(method, url, token=None, headers=None, **kw):
        async def run():
            async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
                h = {"Authorization": f"Bearer {token}"} if token else {}
                h.update(headers or {})
                return await c.request(method, url, headers=h, **kw)
        return loop.run_until_complete(run())

    go.loop = loop
    yield go
    loop.run_until_complete(engine.dispose())
    loop.close()


def _parent(call, email):
    token = call("POST", "/auth/register", json={"email": email, "password": "Sunshine2026"}).json()["access_token"]
    uid = call("GET", "/me/subscription", token).json()["app_user_id"]
    return token, uid


def _hook(call, event):
    from app.config import get_settings

    return call("POST", "/webhooks/revenuecat", headers={"Authorization": get_settings().revenuecat_webhook_secret},
                json={"event": event})


FAR_FUTURE_MS = int(datetime(2099, 1, 1, tzinfo=timezone.utc).timestamp() * 1000)


# ------------------------------------------------------------------ time zone
def test_today_follows_the_parents_time_zone(call):
    token, _ = _parent(call, "tz@example.com")
    zone = "Pacific/Kiritimati"  # UTC+14: its date is ahead of UTC for most of the day
    local_today = datetime.now(timezone.utc).astimezone(ZoneInfo(zone)).date()
    body = {"name": "Kiri", "birth_date": local_today.isoformat()}

    r = call("POST", "/me/babies", token, headers={"X-Timezone": zone}, json=body)
    assert r.status_code == 201, r.text
    assert r.json()["age"]["chronological"]["weeks"] == 0 and r.json()["age"]["chronological"]["days"] == 0

    # Without the header the server falls back to UTC (old app versions): a local "today" ahead of UTC is
    # still in the future there.
    if local_today > datetime.now(timezone.utc).date():
        assert call("POST", "/me/babies", token, json=body).status_code == 422
    # A bad header is ignored, never an error by itself.
    r = call("POST", "/me/babies", token, headers={"X-Timezone": "../../etc/passwd"},
             json={"name": "Old", "birth_date": (local_today - timedelta(days=3)).isoformat()})
    assert r.status_code == 201


# ------------------------------------------------------------------ RevenueCat webhook
def test_webhook_ignores_unknown_users_and_other_entitlements(call):
    assert _hook(call, {"type": "INITIAL_PURCHASE", "app_user_id": "999999", "expiration_at_ms": FAR_FUTURE_MS}).status_code == 204
    assert _hook(call, {"type": "TEST", "app_user_id": "$RCAnonymousID:abc"}).status_code == 204

    token, uid = _parent(call, "other-product@example.com")
    r = _hook(call, {"type": "INITIAL_PURCHASE", "app_user_id": uid, "entitlement_ids": ["something_else"],
                     "expiration_at_ms": FAR_FUTURE_MS})
    assert r.status_code == 204
    assert call("GET", "/me/subscription", token).json()["has_premium"] is False


def test_transfer_without_secret_key_ends_access_on_the_old_account(call):
    token_a, a = _parent(call, "transfer-a@example.com")
    _, b = _parent(call, "transfer-b@example.com")
    assert _hook(call, {"type": "INITIAL_PURCHASE", "app_user_id": a, "entitlement_ids": ["premium"],
                        "expiration_at_ms": FAR_FUTURE_MS}).status_code == 204
    assert call("GET", "/me/subscription", token_a).json()["has_premium"] is True
    assert _hook(call, {"type": "TRANSFER", "transferred_from": [a], "transferred_to": [b]}).status_code == 204
    assert call("GET", "/me/subscription", token_a).json()["has_premium"] is False


def test_with_secret_key_every_event_rereads_the_truth(call, monkeypatch):
    from app.config import get_settings
    from app.services import revenuecat_client

    token_a, a = _parent(call, "truth-a@example.com")
    token_b, b = _parent(call, "truth-b@example.com")
    _hook(call, {"type": "INITIAL_PURCHASE", "app_user_id": a, "expiration_at_ms": FAR_FUTURE_MS})
    assert call("GET", "/me/subscription", token_a).json()["has_premium"] is True

    owner = {"id": b}  # RevenueCat's truth: the entitlement now belongs to b

    async def fake_fetch(uid):
        if uid == owner["id"]:
            return {"subscriber": {
                "entitlements": {"premium": {"expires_date": "2099-01-01T00:00:00Z", "product_identifier": "annual"}},
                "subscriptions": {"annual": {"period_type": "normal"}},
            }}
        return {"subscriber": {"entitlements": {}, "subscriptions": {}}}

    monkeypatch.setattr(get_settings(), "revenuecat_secret_key", "sk_test")
    monkeypatch.setattr(revenuecat_client, "fetch_subscriber", fake_fetch)

    assert _hook(call, {"type": "TRANSFER", "transferred_from": [a], "transferred_to": [b]}).status_code == 204
    assert call("GET", "/me/subscription", token_a).json()["has_premium"] is False
    assert call("GET", "/me/subscription", token_b).json()["has_premium"] is True

    # A late, stale EXPIRATION for b is not believed: the re-read shows b still has access.
    assert _hook(call, {"type": "EXPIRATION", "app_user_id": b, "expiration_at_ms": 1000}).status_code == 204
    assert call("GET", "/me/subscription", token_b).json()["has_premium"] is True


def test_webhook_falls_back_to_the_event_when_revenuecat_is_unreachable(call, monkeypatch):
    from app.config import get_settings
    from app.services import revenuecat_client

    token, uid = _parent(call, "offline-rc@example.com")

    async def unreachable(_uid):
        return None

    monkeypatch.setattr(get_settings(), "revenuecat_secret_key", "sk_test")
    monkeypatch.setattr(revenuecat_client, "fetch_subscriber", unreachable)
    assert _hook(call, {"type": "INITIAL_PURCHASE", "app_user_id": uid, "expiration_at_ms": FAR_FUTURE_MS}).status_code == 204
    assert call("GET", "/me/subscription", token).json()["has_premium"] is True


# ------------------------------------------------------------------ sign-up race
def test_simultaneous_signups_with_one_email_give_201_and_409(call):
    import httpx

    from app.main import app

    async def both():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            body = {"email": "twice@example.com", "password": "Sunshine2026"}
            return await asyncio.gather(c.post("/auth/register", json=body), c.post("/auth/register", json=body))

    codes = sorted(r.status_code for r in call.loop.run_until_complete(both()))
    assert codes == [201, 409]
