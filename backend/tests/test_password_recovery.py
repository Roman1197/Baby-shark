"""Password policy and e-mail code recovery. The policy tests need no database; the flow tests need PostgreSQL
(BS_TEST_DATABASE_URL), like the other API tests."""

import asyncio
import os
import re

import pytest

from app.domain.password import PASSWORD_MIN_LENGTH, password_problems

TEST_DB = os.environ.get("BS_TEST_DATABASE_URL")


def test_strong_password_passes():
    assert password_problems("Sunshine2026", "ana@example.com") == []


def test_short_password_is_refused():
    assert "too_short" in password_problems("abc12345", "ana@example.com")
    assert len("x" * PASSWORD_MIN_LENGTH) == PASSWORD_MIN_LENGTH


def test_letters_only_or_digits_only_are_refused():
    assert password_problems("onlylettersxx", "a@example.com") == ["needs_letter_and_digit"]
    assert password_problems("1234567890123", "a@example.com") == ["needs_letter_and_digit"]


def test_common_password_is_refused_even_if_long_enough():
    assert "too_common" in password_problems("Password123", "a@example.com")


def test_password_containing_the_email_name_is_refused():
    assert "contains_email" in password_problems("noa.levy2026x", "noa.levy@example.com")


pytestmark_db = pytest.mark.skipif(not TEST_DB, reason="BS_TEST_DATABASE_URL not set")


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

    def go(method, url, **kw):
        async def run():
            async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
                return await c.request(method, url, **kw)
        return loop.run_until_complete(run())

    yield go
    loop.run_until_complete(engine.dispose())
    loop.close()


@pytest.fixture
def sent(monkeypatch):
    """Capture the code the service would e-mail instead of talking to SMTP."""
    mail = []

    async def fake_send(to, subject, body):
        mail.append((to, body))
        return True

    monkeypatch.setattr("app.services.password_recovery.send_email", fake_send)
    return mail


def _code(mail):
    return re.search(r"code is: (\d{6})", mail[-1][1]).group(1)


@pytest.mark.skipif(not TEST_DB, reason="BS_TEST_DATABASE_URL not set")
def test_weak_password_is_refused_at_register_with_reasons(call):
    r = call("POST", "/auth/register", json={"email": "weak@example.com", "password": "short"})
    assert r.status_code == 422
    assert r.json()["detail"]["code"] == "weak_password"
    assert "too_short" in r.json()["detail"]["reasons"]


@pytest.mark.skipif(not TEST_DB, reason="BS_TEST_DATABASE_URL not set")
def test_login_with_wrong_password_is_401(call):
    call("POST", "/auth/register", json={"email": "wrong@example.com", "password": "Sunshine2026"})
    r = call("POST", "/auth/login", json={"email": "wrong@example.com", "password": "not-the-password1"})
    assert r.status_code == 401


@pytest.mark.skipif(not TEST_DB, reason="BS_TEST_DATABASE_URL not set")
def test_forgot_answers_the_same_for_unknown_email(call, sent):
    unknown = call("POST", "/auth/password/forgot", json={"email": "nobody@example.com"})
    call("POST", "/auth/register", json={"email": "known@example.com", "password": "Sunshine2026"})
    known = call("POST", "/auth/password/forgot", json={"email": "known@example.com"})
    assert unknown.status_code == known.status_code == 202
    assert unknown.json() == known.json()
    assert [to for to, _ in sent] == ["known@example.com"]


@pytest.mark.skipif(not TEST_DB, reason="BS_TEST_DATABASE_URL not set")
def test_reset_with_code_changes_password_and_code_is_single_use(call, sent):
    call("POST", "/auth/register", json={"email": "reset@example.com", "password": "Sunshine2026"})
    call("POST", "/auth/password/forgot", json={"email": "reset@example.com"})
    code = _code(sent)
    body = {"email": "reset@example.com", "code": code, "new_password": "Newpassword2027"}

    assert call("POST", "/auth/password/reset", json=body).status_code == 204
    assert call("POST", "/auth/login", json={"email": "reset@example.com", "password": "Newpassword2027"}).status_code == 200
    assert call("POST", "/auth/password/reset", json=body).status_code == 400  # code already used


@pytest.mark.skipif(not TEST_DB, reason="BS_TEST_DATABASE_URL not set")
def test_wrong_code_is_refused_and_weak_new_password_keeps_the_code(call, sent):
    call("POST", "/auth/register", json={"email": "otp@example.com", "password": "Sunshine2026"})
    call("POST", "/auth/password/forgot", json={"email": "otp@example.com"})
    code = _code(sent)
    wrong = "000000" if code != "000000" else "111111"

    bad = call("POST", "/auth/password/reset", json={"email": "otp@example.com", "code": wrong, "new_password": "Newpassword2027"})
    assert bad.status_code == 400

    weak = call("POST", "/auth/password/reset", json={"email": "otp@example.com", "code": code, "new_password": "short"})
    assert weak.status_code == 422
    good = call("POST", "/auth/password/reset", json={"email": "otp@example.com", "code": code, "new_password": "Newpassword2027"})
    assert good.status_code == 204  # the weak try did not use up the code


@pytest.mark.skipif(not TEST_DB, reason="BS_TEST_DATABASE_URL not set")
def test_code_stops_working_after_max_wrong_tries(call, sent):
    call("POST", "/auth/register", json={"email": "tries@example.com", "password": "Sunshine2026"})
    call("POST", "/auth/password/forgot", json={"email": "tries@example.com"})
    code = _code(sent)
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(5):
        call("POST", "/auth/password/reset", json={"email": "tries@example.com", "code": wrong, "new_password": "Newpassword2027"})
    r = call("POST", "/auth/password/reset", json={"email": "tries@example.com", "code": code, "new_password": "Newpassword2027"})
    assert r.status_code == 400


@pytest.mark.skipif(not TEST_DB, reason="BS_TEST_DATABASE_URL not set")
def test_reset_signs_out_other_devices_and_new_sign_in_works(call, sent):
    old = call("POST", "/auth/register", json={"email": "phones@example.com", "password": "Sunshine2026"}).json()
    call("POST", "/auth/password/forgot", json={"email": "phones@example.com"})
    body = {"email": "phones@example.com", "code": _code(sent), "new_password": "Newpassword2027"}
    assert call("POST", "/auth/password/reset", json=body).status_code == 204

    assert call("POST", "/auth/refresh", json={"refresh_token": old["refresh_token"]}).status_code == 401
    new = call("POST", "/auth/login", json={"email": "phones@example.com", "password": "Newpassword2027"}).json()
    assert call("POST", "/auth/refresh", json={"refresh_token": new["refresh_token"]}).status_code == 200


@pytest.mark.skipif(not TEST_DB, reason="BS_TEST_DATABASE_URL not set")
def test_reset_e_mail_is_in_the_parents_language(call, sent):
    call("POST", "/auth/register", json={"email": "ru@example.com", "password": "Sunshine2026"})
    call("POST", "/auth/password/forgot", json={"email": "ru@example.com"}, headers={"Accept-Language": "ru-RU"})
    assert "Ваш код для сброса пароля" in sent[-1][1]
