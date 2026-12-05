"""Settings the admin changes at runtime (no deploy, no app update). Each process keeps them for 60 seconds."""

from __future__ import annotations

import time

from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.access import AD_LEVELS
from app.models import AppSetting

AD_LEVEL = "ad_level"
TTL_SECONDS = 60

_cache: dict[str, str] = {}
_loaded_at = 0.0


async def refresh(session: AsyncSession) -> None:
    """Reload the settings when this process's copy is older than a minute (one small query)."""
    global _cache, _loaded_at
    if time.monotonic() - _loaded_at < TTL_SECONDS:
        return
    rows = await session.get(AppSetting, AD_LEVEL)
    _cache = {AD_LEVEL: rows.value} if rows else {}
    _loaded_at = time.monotonic()


def ad_level() -> str:
    """normal: today's rules. strict: every activity needs an ad, including the first one in weeks 0–10."""
    value = _cache.get(AD_LEVEL, "normal")
    return value if value in AD_LEVELS else "normal"


def strict_ads() -> bool:
    return ad_level() == "strict"


async def set_ad_level(session: AsyncSession, value: str) -> str:
    global _loaded_at
    row = await session.get(AppSetting, AD_LEVEL)
    if row is None:
        session.add(AppSetting(key=AD_LEVEL, value=value))
    else:
        row.value = value
    await session.commit()
    _cache[AD_LEVEL] = value
    _loaded_at = time.monotonic()  # this process sees it now; the others within a minute
    return value
