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
    from app.services.curriculum_import import import_curriculum
    from seed import seed_content, seed_users

    async def setup():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
            await conn.run_sync(Base.metadata.create_all)
        async with SessionLocal() as s:
            await seed_content(s)
            await import_curriculum(s, publish=True)  # weeks 5–52, so every access tier has content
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

    call.run = loop.run_until_complete  # type: ignore[attr-defined]  # database steps on the same event loop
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

    # Weeks 0–10 are open: the plan shows, the first activity is free and the others open with an ad.
    r = client("GET", f"/babies/{baby['id']}/today", token)
    assert r.status_code == 200
    today = r.json()
    assert today["week_number"] == 2 and not today["week_locked"] and 2 <= len(today["exercises"]) <= 3
    for card in today["exercises"]:
        assert card["unlock"] in ("open", "ad")
        if card["locked"]:
            assert card["short_summary"] == "" and card["instructions"] is None  # nothing to read without the ad

    r = client("GET", f"/babies/{baby['id']}/roadmap", token)
    assert r.status_code == 200 and len(r.json()["weeks"]) == 53
    weeks = r.json()["weeks"]
    assert [weeks[n]["unlock"] for n in (0, 10, 11, 25, 26, 52)] == ["open", "open", "ad", "ad", "ad", "ad"]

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
    free = today0["exercises"][0]  # free or opened by an ad, either can be ticked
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


def test_unticking_an_exercise_clears_its_step(client):
    r = client("POST", "/auth/register", json={"email": "steps@example.com", "password": "Sunshine2026"})
    token = r.json()["access_token"]
    baby = client("POST", "/me/babies", token, json={
        "name": "Lia", "birth_date": (date.today() - timedelta(days=3)).isoformat()}).json()

    week = client("GET", f"/babies/{baby['id']}/weeks/0", token).json()
    cards = {c["id"]: c for c in week["exercises"]}
    free = next(s for s in week["steps"] if s["step_type"] == "activity" and s["exercise_id"] in cards)

    # An older app ticked the step itself; unticking the exercise must clear that tick too.
    assert client("POST", f"/babies/{baby['id']}/steps/{free['id']}/complete", token).status_code == 200
    r = client("DELETE", f"/babies/{baby['id']}/exercises/{free['exercise_id']}/complete?week_number=0", token)
    assert r.status_code == 200 and not r.json()["completed"]
    steps = client("GET", f"/babies/{baby['id']}/weeks/0", token).json()["steps"]
    assert not next(s for s in steps if s["id"] == free["id"])["done"]


def test_free_access_tiers_and_ad_unlocks(client):
    token = client("POST", "/auth/register", json={"email": "tiers@example.com", "password": "Sunshine2026"}).json()[
        "access_token"]
    baby = client("POST", "/me/babies", token, json={
        "name": "Dan", "birth_date": (date.today() - timedelta(days=3)).isoformat()}).json()
    b = f"/babies/{baby['id']}"

    # Weeks 0–10: first activity free, the second opens with an ad (sent in full only by the ad-unlock call).
    week0 = client("GET", f"{b}/weeks/0", token).json()
    assert not week0["locked"]
    first, second = week0["exercises"][0], week0["exercises"][1]
    assert first["unlock"] == "open" and first["instructions"]
    assert second["unlock"] == "ad" and second["locked"] and second["instructions"] is None
    opened = client("POST", f"{b}/exercises/{second['id']}/ad-unlock?week_number=0", token)
    assert opened.status_code == 200 and opened.json()["instructions"] and not opened.json()["locked"]
    assert client("GET", f"{b}/weeks/0", token).json()["exercises"][1]["locked"]  # opening isn't remembered
    assert client("POST", f"{b}/exercises/{second['id']}/complete?week_number=0", token).status_code == 200

    # Weeks 11–25: the week is locked; an ad opens it with its first two activities, the third stays paid.
    week11 = client("GET", f"{b}/weeks/11", token).json()
    assert week11["locked"] and week11["unlock"] == "ad" and week11["steps"] == [] and week11["exercises"] == []
    assert week11["unlock_ads"] == 1
    r = client("POST", f"{b}/weeks/11/ad-unlock", token)
    assert r.status_code == 200
    opened11 = r.json()
    assert not opened11["locked"] and opened11["steps"]
    access = [c["unlock"] for c in opened11["exercises"]]
    assert access[:2] == ["open", "open"] and all(a == "paid" for a in access[2:])
    if len(access) > 2:
        third = opened11["exercises"][2]
        assert third["instructions"] is None
        assert client("POST", f"{b}/exercises/{third['id']}/complete?week_number=11", token).status_code == 402
        assert client("POST", f"{b}/exercises/{third['id']}/ad-unlock?week_number=11", token).status_code == 402

    # Weeks 26–52: two ads open the week's guide, then each activity opens with one more ad, every time.
    week26 = client("GET", f"{b}/weeks/26", token).json()
    assert week26["locked"] and week26["unlock"] == "ad" and week26["unlock_ads"] == 2 and week26["exercises"] == []
    r = client("POST", f"{b}/weeks/26/ad-unlock", token)
    assert r.status_code == 200
    opened26 = r.json()
    assert not opened26["locked"] and opened26["steps"]
    assert opened26["exercises"] and all(c["unlock"] == "ad" and c["instructions"] is None for c in opened26["exercises"])
    first26 = opened26["exercises"][0]
    one = client("POST", f"{b}/exercises/{first26['id']}/ad-unlock?week_number=26", token)
    assert one.status_code == 200 and one.json()["instructions"]
    assert client("POST", f"{b}/exercises/{first26['id']}/complete?week_number=26", token).status_code == 200
    roadmap26 = next(w for w in client("GET", f"{b}/roadmap", token).json()["weeks"] if w["week_number"] == 26)
    assert roadmap26["unlock"] == "ad" and roadmap26["unlock_ads"] == 2


def test_login_with_unknown_email_is_rejected_like_a_wrong_password(client):
    r = client("POST", "/auth/login", json={"email": "nobody@example.com", "password": "Sunshine2026"})
    assert r.status_code == 401
    assert r.json()["detail"] == "Email or password is incorrect"


def test_a_removed_account_is_told_to_sign_in_again(client):
    token = client("POST", "/auth/register", json={"email": "gone@example.com", "password": "Sunshine2026"}).json()[
        "access_token"]
    baby = client("POST", "/me/babies", token, json={
        "name": "Ori", "birth_date": (date.today() - timedelta(days=3)).isoformat()}).json()
    assert client("GET", f"/babies/{baby['id'] + 999}/today", token).status_code == 404  # someone else's or no baby

    from sqlalchemy import delete

    from app.db import SessionLocal
    from app.models import User

    async def remove():
        async with SessionLocal() as s:
            await s.execute(delete(User).where(User.email == "gone@example.com"))
            await s.commit()

    client.run(remove())
    assert client("GET", f"/babies/{baby['id']}/today", token).status_code == 401


def test_calendar_shows_care_entries_and_completed_activities_by_local_day(client):
    from datetime import datetime, timezone

    token = client("POST", "/auth/register", json={"email": "cal@example.com", "password": "Sunshine2026"}).json()[
        "access_token"]
    other = client("POST", "/auth/register", json={"email": "cal2@example.com", "password": "Sunshine2026"}).json()[
        "access_token"]
    baby = client("POST", "/me/babies", token, json={
        "name": "Mia", "birth_date": (date.today() - timedelta(days=3)).isoformat()}).json()
    b = f"/babies/{baby['id']}"
    tz = {"X-Timezone": "Asia/Jerusalem"}
    now = datetime.now(timezone.utc).replace(microsecond=0)

    feed = client("POST", f"{b}/care-logs", token, json={
        "kind": "feeding", "feeding_method": "bottle", "amount_ml": 90, "breast_side": "left",
        "started_at": (now - timedelta(minutes=30)).isoformat(), "ended_at": (now - timedelta(minutes=10)).isoformat(),
        "client_id": "offline-0001"})
    assert feed.status_code == 201, feed.text
    assert feed.json()["breast_side"] is None and feed.json()["amount_ml"] == 90  # bottle: no side
    again = client("POST", f"{b}/care-logs", token, json={
        "kind": "feeding", "feeding_method": "bottle", "started_at": now.isoformat(), "client_id": "offline-0001"})
    assert again.json()["id"] == feed.json()["id"]  # an offline save sent twice is kept once
    assert client("POST", f"{b}/care-logs", token, json={"kind": "diaper", "started_at": now.isoformat()}).status_code == 422
    client("POST", f"{b}/care-logs", token, json={"kind": "diaper", "diaper": "wet", "started_at": now.isoformat()})

    week0 = client("GET", f"{b}/weeks/0", token).json()
    first = week0["exercises"][0]
    client("POST", f"{b}/exercises/{first['id']}/complete?week_number=0", token)

    today = now.astimezone(__import__("zoneinfo").ZoneInfo("Asia/Jerusalem")).date()
    r = client("GET", f"{b}/calendar?start={(today - timedelta(days=6)).isoformat()}&end={today.isoformat()}", token,
               headers=tz)
    assert r.status_code == 200, r.text
    cal = r.json()
    assert len(cal["days"]) == 7 and cal["timezone"] == "Asia/Jerusalem"
    day = cal["days"][-1]
    assert (day["feedings"], day["diapers"], day["activities"]) == (1, 1, 1)
    assert day["exercises"][0]["title"] == first["title"]
    assert [c["kind"] for c in day["care"]] == ["feeding", "diaper"]  # time order

    # Edit and delete; another parent can't see or touch it.
    log_id = feed.json()["id"]
    r = client("PATCH", f"{b}/care-logs/{log_id}", token, json={"feeding_method": "breast", "breast_side": "right"})
    assert r.status_code == 200 and r.json()["amount_ml"] is None and r.json()["breast_side"] == "right"
    assert client("PATCH", f"{b}/care-logs/{log_id}", other, json={"note": "x"}).status_code == 404
    assert client("GET", f"{b}/calendar?start={today}&end={today}", other).status_code == 404
    assert client("DELETE", f"{b}/care-logs/{log_id}", token).status_code == 204
    assert client("DELETE", f"{b}/care-logs/{log_id}", token).status_code == 404
    assert client("GET", f"{b}/calendar?start={today}&end={today - timedelta(days=1)}", token).status_code == 422


def test_deleting_the_account_in_the_app_removes_everything(client):
    pair = client("POST", "/auth/register", json={"email": "bye@example.com", "password": "Sunshine2026"}).json()
    token = pair["access_token"]
    baby = client("POST", "/me/babies", token, json={
        "name": "Ben", "birth_date": (date.today() - timedelta(days=3)).isoformat()}).json()
    assert client("DELETE", "/me", token).status_code == 204
    assert client("POST", "/auth/login", json={"email": "bye@example.com", "password": "Sunshine2026"}).status_code == 401
    assert client("POST", "/auth/refresh", json={"refresh_token": pair["refresh_token"]}).status_code == 401
    assert client("GET", f"/babies/{baby['id']}/today", token).status_code == 401
    # The e-mail can be used again for a new account.
    assert client("POST", "/auth/register", json={"email": "bye@example.com", "password": "Sunshine2026"}).status_code == 201


def test_the_web_page_deletes_only_after_the_e_mailed_link_is_confirmed(client, monkeypatch):
    import re

    sent = []

    async def fake_send(to, subject, body):
        sent.append(body)
        return True

    monkeypatch.setattr("app.services.account_service.send_email", fake_send)
    client("POST", "/auth/register", json={"email": "web@example.com", "password": "Sunshine2026"})
    form = {"Content-Type": "application/x-www-form-urlencoded"}

    page = client("GET", "/account/delete?lang=he")
    assert page.status_code == 200 and 'dir="rtl"' in page.text and 'name="email"' in page.text
    unknown = client("POST", "/account/delete", content="email=nobody%40example.com", headers=form)
    known = client("POST", "/account/delete", content="email=web%40example.com", headers=form)
    assert unknown.text == known.text and len(sent) == 1  # the page can't tell which e-mails have accounts

    link_token = re.search(r"token=([^&\s]+)", sent[0]).group(1)
    confirm = client("GET", f"/account/delete/confirm?token={link_token}")
    assert "web@example.com" in confirm.text and 'name="token"' in confirm.text
    assert client("POST", "/auth/login", json={"email": "web@example.com", "password": "Sunshine2026"}).status_code == 200

    done = client("POST", "/account/delete/confirm", content=f"token={link_token}", headers=form)
    assert done.status_code == 200
    assert client("POST", "/auth/login", json={"email": "web@example.com", "password": "Sunshine2026"}).status_code == 401
    again = client("POST", "/account/delete/confirm", content=f"token={link_token}", headers=form)
    assert "web@example.com" not in again.text and again.text != done.text  # the link is spent
    assert client("GET", "/account/delete/confirm?token=nonsense").status_code == 200


def test_admin_statistics_and_parent_management(client):
    admin = client("POST", "/auth/login", json={"email": "admin@example.com", "password": "admin12345"}).json()[
        "access_token"]
    parent = client("POST", "/auth/register", json={"email": "Stats.Mom@example.com", "password": "Sunshine2026"},
                    headers={"Accept-Language": "ru-RU"}).json()["access_token"]
    baby = client("POST", "/me/babies", parent, json={
        "name": "Lev", "birth_date": (date.today() - timedelta(days=3)).isoformat()}).json()
    from datetime import datetime, timezone
    client("POST", f"/babies/{baby['id']}/care-logs", parent, json={
        "kind": "diaper", "diaper": "wet", "started_at": datetime.now(timezone.utc).isoformat()})

    m = client("GET", "/admin/metrics", admin).json()
    assert len(m["signups_by_day"]) == 30 and m["signups_by_day"][-1]["count"] >= 1
    assert m["active_parents_7d"] >= 1 and m["care_logs_7d"] >= 1
    assert any(lang["label"] == "ru" for lang in m["languages"])
    assert any(k["label"] == "diaper" for k in m["care_logs_by_kind"])

    page = client("GET", "/admin/parents?q=stats.mom", admin).json()
    assert page["total"] == 1 and page["items"][0]["babies"] == 1 and not page["items"][0]["has_premium"]
    pid = page["items"][0]["id"]
    detail = client("GET", f"/admin/parents/{pid}", admin).json()
    assert detail["babies"][0]["name"] == "Lev" and detail["babies"][0]["care_logs"] == 1 and detail["locale"] == "ru"

    # Free premium for a tester: the parent gets the full plan; ending it takes it away.
    r = client("POST", f"/admin/parents/{pid}/premium", admin, json={"days": 30})
    assert r.status_code == 200 and r.json()["has_premium"] and r.json()["subscription_provider"] == "admin"
    assert client("GET", "/me/subscription", parent).json()["has_premium"]
    assert client("GET", f"/babies/{baby['id']}/weeks/30", parent).json()["locked"] is False
    assert client("DELETE", f"/admin/parents/{pid}/premium", admin).json()["has_premium"] is False
    assert client("POST", f"/admin/parents/{pid}/premium", admin, json={"days": 0}).status_code == 422

    # Only admins; admins can't delete themselves or other admins here.
    assert client("GET", "/admin/parents", parent).status_code == 403
    me = client("GET", "/admin/parents?q=admin@example.com", admin).json()
    assert me["total"] == 0  # the list shows parents only
    assert client("DELETE", f"/admin/parents/{pid}", admin).status_code == 204
    assert client("POST", "/auth/login", json={"email": "stats.mom@example.com", "password": "Sunshine2026"}).status_code == 401
    assert client("GET", f"/admin/parents/{pid}", admin).status_code == 404


def test_admin_ad_level_strict_puts_an_ad_on_every_activity(client):
    admin = client("POST", "/auth/login", json={"email": "admin@example.com", "password": "admin12345"}).json()[
        "access_token"]
    parent = client("POST", "/auth/register", json={"email": "strict@example.com", "password": "Sunshine2026"}).json()[
        "access_token"]
    baby = client("POST", "/me/babies", parent, json={
        "name": "Tal", "birth_date": (date.today() - timedelta(days=8)).isoformat()}).json()
    b = f"/babies/{baby['id']}"

    assert client("GET", "/admin/settings/ads", admin).json() == {"ad_level": "normal"}
    assert client("GET", "/admin/settings/ads", parent).status_code == 403
    first = client("GET", f"{b}/weeks/1", parent).json()["exercises"][0]
    assert first["unlock"] == "open"  # normal: the first activity of weeks 0–10 is free

    assert client("PUT", "/admin/settings/ads", admin, json={"ad_level": "strict"}).json() == {"ad_level": "strict"}
    try:
        cards = client("GET", f"{b}/weeks/1", parent).json()["exercises"]
        assert all(c["unlock"] == "ad" and c["instructions"] is None for c in cards)  # strict: none is free
        opened = client("POST", f"{b}/exercises/{cards[0]['id']}/ad-unlock?week_number=1", parent)
        assert opened.status_code == 200 and opened.json()["instructions"]
        assert client("POST", f"{b}/exercises/{cards[0]['id']}/complete?week_number=1", parent).status_code == 200
        assert client("PUT", "/admin/settings/ads", admin, json={"ad_level": "everything"}).status_code == 422
    finally:
        client("PUT", "/admin/settings/ads", admin, json={"ad_level": "normal"})
    assert client("GET", f"{b}/weeks/1", parent).json()["exercises"][0]["unlock"] == "open"
