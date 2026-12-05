"""Settings the admin changes at runtime (no deploy, no app update). Each process keeps them for 60 seconds."""

from __future__ import annotations

import time

from datetime import datetime, timezone

from app.domain.access import AD_LEVELS
from app.fs import FsSession, client
from app.models import AppSetting

AD_LEVEL = "ad_level"
TTL_SECONDS = 60

_cache: dict[str, str] = {}
_loaded_at = 0.0


def _doc(key: str):  # noqa: ANN202 (a Firestore document reference)
    return client().collection(AppSetting.__collection__).document(key)


async def refresh(session: FsSession) -> None:
    """Reload the settings when this process's copy is older than a minute (one document read)."""
    global _cache, _loaded_at
    if time.monotonic() - _loaded_at < TTL_SECONDS:
        return
    snap = await _doc(AD_LEVEL).get()
    _cache = {AD_LEVEL: snap.get("value")} if snap.exists else {}
    _loaded_at = time.monotonic()


def ad_level() -> str:
    """normal: today's rules. strict: every activity needs an ad, including the first one in weeks 0–10."""
    value = _cache.get(AD_LEVEL, "normal")
    return value if value in AD_LEVELS else "normal"


def strict_ads() -> bool:
    return ad_level() == "strict"


async def set_ad_level(session: FsSession, value: str) -> str:
    global _loaded_at
    await _doc(AD_LEVEL).set({"key": AD_LEVEL, "value": value, "updated_at": datetime.now(timezone.utc)})
    _cache[AD_LEVEL] = value
    _loaded_at = time.monotonic()  # this process sees it now; the others within a minute
    return value
