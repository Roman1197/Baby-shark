"""Production and scale helpers: rate limiter, ETag/304, production config guard, content cache."""

import asyncio

import pytest

pytest.importorskip("fastapi")


@pytest.fixture
def clean_env(monkeypatch):
    """Settings built in a test must not pick up BS_* variables from the CI job running it."""
    import os

    for k in [k for k in os.environ if k.startswith("BS_")]:
        monkeypatch.delenv(k)


# ------------------------------------------------------------------ rate limiter
def test_sliding_window_limits_and_recovers():
    from app.services.rate_limit import SlidingWindowLimiter

    lim = SlidingWindowLimiter(limit=3, window_seconds=60)
    assert [lim.allow("a", now=t) for t in (0, 1, 2, 3)] == [True, True, True, False]
    assert lim.allow("b", now=3) is True  # other keys are independent
    assert lim.allow("a", now=60.5) is True  # the first hit has left the window


def test_limit_zero_disables_and_keys_are_bounded():
    from app.services.rate_limit import SlidingWindowLimiter

    assert all(SlidingWindowLimiter(limit=0).allow("x") for _ in range(1000))
    lim = SlidingWindowLimiter(limit=1, window_seconds=10, max_keys=100)
    for i in range(1000):
        lim.allow(f"k{i}", now=float(i))
    assert len(lim._hits) <= 100


# ------------------------------------------------------------------ ETag / 304
def _run_asgi(app, headers=()):
    sent = []

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(m):
        sent.append(m)

    scope = {"type": "http", "method": "GET", "path": "/x", "headers": [(k.encode(), v.encode()) for k, v in headers]}
    asyncio.run(app(scope, receive, send))
    return sent


def _json_app(body: bytes, content_type=b"application/json", status=200):
    async def app(scope, receive, send):
        await send({"type": "http.response.start", "status": status,
                    "headers": [(b"content-type", content_type), (b"content-length", str(len(body)).encode())]})
        await send({"type": "http.response.body", "body": body})
    return app


def test_etag_then_304():
    from app.http_cache import ETagMiddleware, etag_for

    body = b'{"week": 2}'
    mw = ETagMiddleware(_json_app(body))
    first = _run_asgi(mw)
    headers = dict(first[0]["headers"])
    assert first[0]["status"] == 200 and first[1]["body"] == body
    assert headers[b"etag"] == etag_for(body).encode() and headers[b"cache-control"] == b"private, no-cache"

    again = _run_asgi(mw, [("if-none-match", etag_for(body))])
    assert again[0]["status"] == 304 and again[1]["body"] == b""
    changed = _run_asgi(mw, [("if-none-match", '"stale"')])
    assert changed[0]["status"] == 200 and changed[1]["body"] == body


def test_etag_skips_non_json_and_errors():
    from app.http_cache import ETagMiddleware

    html = _run_asgi(ETagMiddleware(_json_app(b"<p>", content_type=b"text/html")))
    assert b"etag" not in dict(html[0]["headers"])
    err = _run_asgi(ETagMiddleware(_json_app(b'{"detail":"x"}', status=404)))
    assert err[0]["status"] == 404 and b"etag" not in dict(err[0]["headers"])


# ------------------------------------------------------------------ production guard
def test_production_problems_flag_dev_defaults(clean_env):
    from app.config import Settings

    dev = Settings(_env_file=None)
    assert len(dev.production_problems()) == 4
    ok = Settings(
        _env_file=None, env="prod", jwt_secret="x" * 64, revenuecat_webhook_secret="whsec-real",
        seed_admin_password="a-real-admin-password", cors_origins=["https://admin.babyshark.app"],
    )
    assert ok.is_prod and ok.production_problems() == []


# ------------------------------------------------------------------ content cache
def test_content_cache_ttl_and_invalidate(monkeypatch):
    from app.services import content_cache

    loads = []

    async def fake_load(session):
        loads.append(1)
        return content_cache.Content()

    monkeypatch.setattr(content_cache, "load", fake_load)
    content_cache.invalidate()

    async def go():
        await content_cache.get(None)
        await content_cache.get(None)  # within the TTL: served from memory
        content_cache.invalidate()
        await content_cache.get(None)  # reloaded after an admin write
        await asyncio.gather(*(content_cache.get(None) for _ in range(20)))

    asyncio.run(go())
    assert len(loads) == 2
    content_cache.invalidate()


# ------------------------------------------------------------------ hosted Postgres options
def test_connect_args_for_transaction_pooler_and_ssl(clean_env):
    from app.config import Settings
    from app.db import connect_args

    assert connect_args(Settings(_env_file=None)) == {}
    args = connect_args(Settings(_env_file=None, db_transaction_pooler=True, db_ssl=True))
    assert args["ssl"] == "require" and args["statement_cache_size"] == 0 and args["prepared_statement_cache_size"] == 0
    a, b = args["prepared_statement_name_func"](), args["prepared_statement_name_func"]()
    assert a != b and a.startswith("__asyncpg_")


# ------------------------------------------------------------------ error reporting privacy
def test_error_reports_carry_no_personal_data():
    from app.observability import scrub_event

    event = {
        "request": {
            "url": "https://api/babies/7/today", "method": "POST",
            "data": {"email": "mom@example.com", "password": "secret", "name": "Noa"},
            "cookies": {"s": "x"}, "query_string": "email=mom@example.com",
            "headers": {"Authorization": "Bearer abc", "CF-Connecting-IP": "1.2.3.4", "Accept-Language": "he"},
        },
        "user": {"id": 7, "email": "mom@example.com"},
    }
    out = scrub_event(event)
    assert "data" not in out["request"] and "cookies" not in out["request"] and "query_string" not in out["request"]
    assert out["request"]["headers"] == {"Accept-Language": "he"} and "user" not in out
    assert out["request"]["url"].endswith("/today")


def test_error_reporting_is_off_without_a_dsn(clean_env):
    from app.observability import init_error_reporting

    assert init_error_reporting("api") is False
