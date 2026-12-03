"""POST /me/subscription/sync against Firestore (the emulator), with RevenueCat's API replaced by a stub."""

import asyncio
import os

import pytest

TEST_DB = os.environ.get("FIRESTORE_EMULATOR_HOST")
pytestmark = pytest.mark.skipif(not TEST_DB, reason="FIRESTORE_EMULATOR_HOST not set")


@pytest.fixture(scope="module")
def call():
    os.environ["BS_DATABASE_URL"] = TEST_DB  # type: ignore[assignment]
    httpx = pytest.importorskip("httpx")
    from tests.fs_testing import reset_firestore
    from app.main import app

    async def setup():
        await reset_firestore()

    loop = asyncio.new_event_loop()
    loop.run_until_complete(setup())
    transport = httpx.ASGITransport(app=app)

    def go(method, url, token=None, **kw):
        async def run():
            async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
                headers = {"Authorization": f"Bearer {token}"} if token else {}
                return await c.request(method, url, headers=headers, **kw)
        return loop.run_until_complete(run())

    yield go
    loop.close()


def test_sync(call, monkeypatch):
    from app.services import revenuecat_client

    token = call("POST", "/auth/register", json={"email": "buyer@example.com", "password": "Sunshine2026"}).json()["access_token"]
    sub = call("GET", "/me/subscription", token).json()
    assert sub["has_premium"] is False and sub["app_user_id"].isdigit()
    app_user_id = sub["app_user_id"]

    # Not configured: returns the stored state unchanged.
    r = call("POST", "/me/subscription/sync", token)
    assert r.status_code == 200 and r.json()["status"] == "none"

    seen = []

    async def fake_fetch(uid):
        seen.append(uid)
        return {"subscriber": {
            "entitlements": {"premium": {"expires_date": "2099-01-01T00:00:00Z", "product_identifier": "annual"}},
            "subscriptions": {"annual": {"period_type": "trial"}},
        }}

    monkeypatch.setattr(revenuecat_client, "fetch_subscriber", fake_fetch)
    r = call("POST", "/me/subscription/sync", token)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "trial" and body["has_premium"] is True and body["product_id"] == "annual"
    assert seen == [app_user_id]  # only the caller's own record
    assert call("GET", "/me/subscription", token).json()["has_premium"] is True
    assert call("POST", "/me/subscription/sync").status_code == 401
