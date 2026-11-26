"""Push notification port. Swap LoggingSender for an FCM implementation in production.

FCM HTTP v1 delivers to both Android and iOS (APNs is configured inside Firebase),
so a single FcmSender covers both platforms.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Protocol

log = logging.getLogger("notifications")


@dataclass(frozen=True)
class PushMessage:
    token: str
    title: str
    body: str
    data: dict[str, str]


class PushSender(Protocol):
    async def send(self, message: PushMessage) -> None: ...


class LoggingSender:
    """Dev default: logs instead of sending."""

    async def send(self, message: PushMessage) -> None:
        log.info("PUSH -> %s… | %s | %s | %s", message.token[:12], message.title, message.body, message.data)
