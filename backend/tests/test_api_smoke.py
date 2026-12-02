"""End-to-end smoke test against a real PostgreSQL database.

Runs only when BS_TEST_DATABASE_URL is set, for example in CI:

    BS_TEST_DATABASE_URL=postgresql+asyncpg://babyshark:babyshark@localhost:5432/babyshark_test pytest
"""

import asyncio
import os
from datetime import date, timedelta

import pytest

TEST_DB = os.environ.get("BS_TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not TEST_DB, reason="BS_TEST_DATABASE_URL not set")


@pytest.fixture(scope="module")
def client():
    os.environ["BS_DATABASE_URL"] = TEST_DB  # type: ignore[assignment]
    httpx = pytest.importorskip("httpx")
    from app.db import Base, SessionLocal, engine
    from app.main import app
    from seed import seed_content, seed_users

    async def setup():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
            await conn.run_sync(Base.metadata.create_all)
        async with SessionLocal() as s:
            await seed_content(s)
            await seed_users(s, demo=False)
            await s.commit()

    # One event loop for the whole module: the async engine's pooled connections are bound to it.
    loop = asyncio.new_event_loop()
    loop.run_until_complete(setup())
    transport = httpx.ASGITransport(app=app)

    def call(method, url, token=None, **kw):
        async def go():
            async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
                headers = {"Authorization": f"Bearer {token}"} if token else {}
                headers.update(kw.pop("headers", {}))
                return await c.request(method, url, headers=headers, **kw)
        return loop.run_until_complete(go())

    yield call
    loop.run_until_complete(engine.dispose())
    loop.close()


def test_parent_flow(client):
    r = client("POST", "/auth/register", json={"email": "p@example.com", "password": "Sunshine2026"})
    assert r.status_code == 201
    token = r.json()["access_token"]

    birth = (date.today() - timedelta(days=17)).isoformat()
    r = client("POST", "/me/babies", token, json={"name": "Noa", "birth_date": birth, "preferred_minutes": 10})
    assert r.status_code == 201, r.text
    baby = r.json()
    assert baby["age"]["active_week"] == 2

    # Week 2 has paid activities: a parent without premium sees the week locked, with no activities.
    r = client("GET", f"/babies/{baby['id']}/today", token)
    assert r.status_code == 200
    today = r.json()
    assert today["week_number"] == 2 and today["week_locked"] and today["exercises"] == []

    r = client("GET", f"/babies/{baby['id']}/roadmap", token)
    assert r.status_code == 200 and len(r.json()["weeks"]) == 53
    weeks = r.json()["weeks"]
    assert not weeks[0]["locked"] and weeks[2]["locked"]

    # Localized content and server messages
    r = client("GET", f"/babies/{baby['id']}/today", token, headers={"Accept-Language": "he-IL"})
    he = r.json()
    assert he["week_title"] == "הרמות קטנות, כוח גדול"
    assert "רופא" in he["medical_disclaimer"]
    r = client("GET", f"/babies/{baby['id']}/today?lang=ru", token)
    assert r.json()["age"]["chronological"]["label"] == "2 недели и 3 дня"

    # Week 0 is all free: its plan shows and can be ticked.
    newborn = client("POST", "/me/babies", token, json={
        "name": "Tal", "birth_date": (date.today() - timedelta(days=3)).isoformat()}).json()
    today0 = client("GET", f"/babies/{newborn['id']}/today", token).json()
    assert today0["week_number"] == 0 and not today0["week_locked"] and 2 <= len(today0["exercises"]) <= 3
    free = today0["exercises"][0]
    r = client("POST", f"/babies/{newborn['id']}/exercises/{free['id']}/complete", token)
    assert r.status_code == 200 and r.json()["completed"]


def test_admin_guard_and_steps(client):
    r = client("POST", "/auth/login", json={"email": "admin@example.com", "password": "admin12345"})
    token = r.json()["access_token"]
    assert client("GET", "/admin/weeks").status_code == 401

    r = client("GET", "/admin/weeks/2", token)
    steps = r.json()["steps"]
    reordered = [{**s} for s in reversed(steps)]
    r = client("PUT", "/admin/weeks/2/steps", token, json={"steps": reordered})
    assert r.status_code == 200, r.text
    assert [s["id"] for s in r.json()["steps"]] == [s["id"] for s in reversed(steps)]

    sid = r.json()["steps"][0]["id"]
    r = client("PUT", "/admin/weeks/2/translations/fr", token,
               json={"title": "Titre", "steps": {str(sid): {"title": "Étape"}}})
    assert r.status_code == 200, r.text
    assert r.json()["translations"]["fr"]["title"] == "Titre"
    assert client("PUT", "/admin/weeks/2/translations/en", token, json={"title": "x"}).status_code == 422


def test_unticking_an_exercise_clears_its_step_and_locked_weeks_stay_locked(client):
    r = client("POST", "/auth/register", json={"email": "steps@example.com", "password": "Sunshine2026"})
    token = r.json()["access_token"]
    baby = client("POST", "/me/babies", token, json={
        "name": "Lia", "birth_date": (date.today() - timedelta(days=3)).isoformat()}).json()

    week = client("GET", f"/babies/{baby['id']}/weeks/0", token).json()
    assert not week["locked"]
    cards = {c["id"]: c for c in week["exercises"]}
    free = next(s for s in week["steps"] if s["step_type"] == "activity" and s["exercise_id"] in cards)

    # An older app ticked the step itself; unticking the exercise must clear that tick too.
    assert client("POST", f"/babies/{baby['id']}/steps/{free['id']}/complete", token).status_code == 200
    r = client("DELETE", f"/babies/{baby['id']}/exercises/{free['exercise_id']}/complete?week_number=0", token)
    assert r.status_code == 200 and not r.json()["completed"]
    steps = client("GET", f"/babies/{baby['id']}/weeks/0", token).json()["steps"]
    assert not next(s for s in steps if s["id"] == free["id"])["done"]

    # Week 2 is locked as a whole: no guidance, steps or activities, and no ticks inside it.
    locked = client("GET", f"/babies/{baby['id']}/weeks/2", token).json()
    assert locked["locked"] and locked["steps"] == [] and locked["exercises"] == [] and locked["parent_guidance"] == ""
    assert locked["title"] and locked["steps_total"] > 0
    r = client("POST", f"/babies/{baby['id']}/exercises/{free['exercise_id']}/complete?week_number=2", token)
    assert r.status_code == 402


def test_login_with_unknown_email_is_rejected_like_a_wrong_password(client):
    r = client("POST", "/auth/login", json={"email": "nobody@example.com", "password": "Sunshine2026"})
    assert r.status_code == 401
    assert r.json()["detail"] == "Email or password is incorrect"
