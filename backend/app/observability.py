"""Error reporting with Sentry. Off unless BS_SENTRY_DSN is set.

Privacy: babies and parents are the product, so nothing personal leaves the server. No request bodies (they hold
emails, passwords, baby names), no headers that carry credentials, no cookies, no IP addresses, no user objects.
An error report has the stack trace, the route, the status and the release (git commit) — enough to fix it.
"""

from __future__ import annotations

import logging
import os
from typing import Any

log = logging.getLogger("observability")

_SECRET_HEADERS = {"authorization", "cookie", "x-api-key", "x-forwarded-for", "cf-connecting-ip", "x-real-ip"}


def scrub_event(event: dict[str, Any], _hint: Any = None) -> dict[str, Any] | None:
    """before_send hook: drop anything that could identify a parent or a baby."""
    req = event.get("request")
    if isinstance(req, dict):
        req.pop("data", None)
        req.pop("cookies", None)
        req.pop("query_string", None)  # e.g. tokens or emails in a query by mistake
        headers = req.get("headers")
        if isinstance(headers, dict):
            req["headers"] = {k: v for k, v in headers.items() if k.lower() not in _SECRET_HEADERS}
        req.pop("env", None)
    event.pop("user", None)
    return event


def init_error_reporting(component: str) -> bool:
    """Start Sentry for this process ("api" or "worker"). Returns True when it is on."""
    from app.config import get_settings

    s = get_settings()
    if not s.sentry_dsn:
        return False
    try:
        import sentry_sdk
    except ImportError:  # the package is in requirements.txt; never let reporting break the app
        log.warning("BS_SENTRY_DSN is set but sentry-sdk is not installed")
        return False
    sentry_sdk.init(
        dsn=s.sentry_dsn,
        environment=os.environ.get("BABYSHARK_ENVIRONMENT") or s.env,
        release=os.environ.get("BABYSHARK_RELEASE") or None,
        send_default_pii=False,
        max_request_body_size="never",
        traces_sample_rate=s.sentry_traces_sample_rate,
        before_send=scrub_event,
    )
    sentry_sdk.set_tag("component", component)
    return True
