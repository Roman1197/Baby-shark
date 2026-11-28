"""Small in-memory sliding-window rate limiter for the auth endpoints.

It is per API process, so the real limit is (processes × limit). That is enough to stop password guessing
and signup floods without a Redis dependency. Mobile carriers put many phones behind one IP (CGNAT),
so the strict limit is per (email, IP) pair and the per-IP limit is ten times looser. Keying the strict
limit on the pair, not the email alone, stops a stranger from locking someone out of their account.
"""

from __future__ import annotations

import time
from collections import deque

from fastapi import HTTPException, Request, status


class SlidingWindowLimiter:
    def __init__(self, limit: int, window_seconds: float = 60.0, max_keys: int = 50_000) -> None:
        self.limit = limit
        self.window = window_seconds
        self.max_keys = max_keys
        self._hits: dict[str, deque[float]] = {}

    def allow(self, key: str, now: float | None = None) -> bool:
        """Record one attempt for key. False when the key is over its limit. limit <= 0 disables it."""
        if self.limit <= 0:
            return True
        now = time.monotonic() if now is None else now
        hits = self._hits.get(key)
        if hits is None:
            if len(self._hits) >= self.max_keys:
                self._prune(now)
            hits = self._hits[key] = deque()
        while hits and now - hits[0] >= self.window:
            hits.popleft()
        if len(hits) >= self.limit:
            return False
        hits.append(now)
        return True

    def _prune(self, now: float) -> None:
        for k in [k for k, h in self._hits.items() if not h or now - h[-1] >= self.window]:
            del self._hits[k]
        if len(self._hits) >= self.max_keys:  # still full: forget the oldest half
            for k in list(self._hits)[: self.max_keys // 2]:
                del self._hits[k]


def client_ip(request: Request) -> str:
    """The caller's IP. Production traffic only arrives through the Cloudflare tunnel (the API port is
    bound to 127.0.0.1), so Cloudflare's header is trustworthy there."""
    return (
        request.headers.get("cf-connecting-ip")
        or (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
        or (request.client.host if request.client else "unknown")
    )


def _limits() -> tuple[SlidingWindowLimiter, SlidingWindowLimiter]:
    global _per_account, _per_ip
    if _per_account is None or _per_ip is None:
        from app.config import get_settings

        n = get_settings().auth_rate_limit_per_minute
        _per_account, _per_ip = SlidingWindowLimiter(n), SlidingWindowLimiter(n * 10)
    return _per_account, _per_ip


_per_account: SlidingWindowLimiter | None = None
_per_ip: SlidingWindowLimiter | None = None


def check_auth_attempt(request: Request, email: str) -> None:
    per_account, per_ip = _limits()
    ip = client_ip(request)
    if not per_ip.allow(ip) or not per_account.allow(f"{email.lower()}|{ip}"):
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS, "Too many attempts. Please wait a minute and try again.",
            headers={"Retry-After": "60"},
        )
