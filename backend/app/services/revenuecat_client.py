"""RevenueCat REST API (v1): read one customer. Needs BS_REVENUECAT_SECRET_KEY (a secret key, server only)."""

from __future__ import annotations

import logging
from urllib.parse import quote

import httpx

from app.config import get_settings

log = logging.getLogger("revenuecat")
API = "https://api.revenuecat.com/v1"


async def fetch_subscriber(app_user_id: str) -> dict | None:
    """The customer record, or None when RevenueCat isn't configured or can't be reached."""
    key = get_settings().revenuecat_secret_key
    if not key:
        return None
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.get(
                f"{API}/subscribers/{quote(app_user_id, safe='')}", headers={"Authorization": f"Bearer {key}"}
            )
        r.raise_for_status()
        return r.json()
    except httpx.HTTPError as e:
        log.warning("RevenueCat lookup failed for %s: %s", app_user_id, e)
        return None
