"""Sign in with Google: the token checks (no network: a local key stands in for Google's) and the endpoint."""

import os
import time

import pytest

cryptography = pytest.importorskip("cryptography")
jwt = pytest.importorskip("jwt")

from cryptography.hazmat.primitives.asymmetric import rsa  # noqa: E402

CLIENT = "web-client-id.apps.googleusercontent.com"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


class _Keys:
    """Stands in for Google's published keys."""

    def get_signing_key_from_jwt(self, token):
        return type("K", (), {"key": KEY.public_key()})()


def _token(**overrides) -> str:
    now = int(time.time())
    claims = {"iss": "https://accounts.google.com", "aud": CLIENT, "sub": "1234567890", "iat": now, "exp": now + 600,
              "email": "Parent@Gmail.com", "email_verified": True, **overrides}
    return jwt.encode(claims, KEY, algorithm="RS256", headers={"kid": "test"})


def check(token):
    from app.services.google_auth import identity_from_token

    return identity_from_token(token, [CLIENT], keys=_Keys())


def test_a_valid_google_token_gives_the_account_id_and_lowercase_email():
    who = check(_token())
    assert who.subject == "1234567890" and who.email == "parent@gmail.com"


@pytest.mark.parametrize("bad", [
    {"aud": "someone-elses-app"},
    {"iss": "https://evil.example.com"},
    {"email_verified": False},
    {"exp": int(time.time()) - 60},
])
def test_tokens_for_other_apps_issuers_unverified_or_expired_are_refused(bad):
    from app.services.google_auth import GoogleTokenError

    with pytest.raises(GoogleTokenError):
        check(_token(**bad))


def test_a_token_signed_by_another_key_is_refused():
    from app.services.google_auth import GoogleTokenError

    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    forged = jwt.encode({"iss": "accounts.google.com", "aud": CLIENT, "sub": "1", "iat": int(time.time()),
                         "exp": int(time.time()) + 60, "email": "a@b.co", "email_verified": True}, other, algorithm="RS256")
    with pytest.raises(GoogleTokenError):
        check(forged)


TEST_DB = os.environ.get("BS_TEST_DATABASE_URL")


@pytest.fixture(scope="module")
def call():
    os.environ["BS_DATABASE_URL"] = TEST_DB  # type: ignore[assignment]
    import asyncio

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
def google(monkeypatch):
    """The endpoint with sign-in turned on and Google's keys replaced by the local one."""
    from app.services import google_auth

    monkeypatch.setattr(google_auth, "audiences", lambda: [CLIENT])
    monkeypatch.setattr(google_auth, "_keys", lambda: _Keys())


@pytest.mark.skipif(not TEST_DB, reason="BS_TEST_DATABASE_URL not set")
def test_google_sign_in_creates_once_then_signs_in(call, google):
    first = call("POST", "/auth/google", json={"id_token": _token(sub="g-1", email="new@gmail.com")})
    assert first.status_code == 200 and first.json()["role"] == "parent"
    again = call("POST", "/auth/google", json={"id_token": _token(sub="g-1", email="new@gmail.com")})
    assert again.status_code == 200
    me = lambda r: call("GET", "/me/babies", headers={"Authorization": f"Bearer {r.json()['access_token']}"})  # noqa: E731
    assert me(first).status_code == me(again).status_code == 200
    # No password works for an account made with Google.
    assert call("POST", "/auth/login", json={"email": "new@gmail.com", "password": "google$no-password"}).status_code == 401


@pytest.mark.skipif(not TEST_DB, reason="BS_TEST_DATABASE_URL not set")
def test_google_links_an_existing_password_account_with_the_same_email(call, google):
    call("POST", "/auth/register", json={"email": "both@gmail.com", "password": "Sunshine2026"})
    token = call("POST", "/auth/login", json={"email": "both@gmail.com", "password": "Sunshine2026"}).json()["access_token"]
    birth = "2026-11-20"
    call("POST", "/me/babies", json={"name": "Noa", "birth_date": birth}, headers={"Authorization": f"Bearer {token}"})

    r = call("POST", "/auth/google", json={"id_token": _token(sub="g-2", email="Both@gmail.com")})
    assert r.status_code == 200
    babies = call("GET", "/me/babies", headers={"Authorization": f"Bearer {r.json()['access_token']}"}).json()
    assert [b["name"] for b in babies] == ["Noa"]  # the same account, not a new one
    assert call("POST", "/auth/login", json={"email": "both@gmail.com", "password": "Sunshine2026"}).status_code == 200


@pytest.mark.skipif(not TEST_DB, reason="BS_TEST_DATABASE_URL not set")
def test_bad_google_tokens_are_401_and_sign_in_is_off_without_a_client_id(call, google, monkeypatch):
    assert call("POST", "/auth/google", json={"id_token": _token(aud="other-app")}).status_code == 401
    from app.services import google_auth

    monkeypatch.setattr(google_auth, "audiences", lambda: [])
    assert call("POST", "/auth/google", json={"id_token": _token()}).status_code == 503
