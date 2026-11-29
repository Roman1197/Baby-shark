"""Push notification port: PushSender, with a logging sender for dev and the FCM sender for production.

FCM HTTP v1 delivers to both Android and iOS (APNs is configured inside Firebase),
so FirebasePushSender (app/services/fcm.py) covers both platforms.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Protocol
from uuid import uuid4

log = logging.getLogger("notifications")


@dataclass(frozen=True)
class PushMessage:
    token: str
    title: str
    body: str
    data: dict[str, str]
    channel_id: str = "general"  # Android notification channel


@dataclass(frozen=True)
class SendResult:
    message_id: str | None = None
    error_code: str | None = None  # FCM error code, e.g. UNREGISTERED, NOT_FOUND, UNAVAILABLE

    @property
    def ok(self) -> bool:
        return self.message_id is not None


class PushSender(Protocol):
    async def send(self, message: PushMessage) -> SendResult: ...


class LoggingSender:
    """Dev default when no Firebase credentials are set: logs instead of sending."""

    async def send(self, message: PushMessage) -> SendResult:
        log.info("PUSH -> %s… | %s | %s | %s", message.token[:12], message.title, message.body, message.data)
        return SendResult(message_id=f"log-{uuid4().hex[:12]}")


@dataclass
class RecordingSender:
    """Test double: records messages; tokens in `fail` get that FCM error code."""

    fail: dict[str, str] = field(default_factory=dict)
    sent: list[PushMessage] = field(default_factory=list)

    async def send(self, message: PushMessage) -> SendResult:
        if message.token in self.fail:
            return SendResult(error_code=self.fail[message.token])
        self.sent.append(message)
        return SendResult(message_id=f"test-{len(self.sent)}")


def get_push_sender() -> PushSender:
    """FirebasePushSender when credentials are configured, otherwise LoggingSender."""
    from app.config import get_settings

    s = get_settings()
    if s.firebase_credentials_json or s.firebase_credentials_path or s.firebase_use_adc:
        from app.services.fcm import FirebasePushSender

        return FirebasePushSender(
            credentials_json=s.firebase_credentials_json, credentials_path=s.firebase_credentials_path,
            use_adc=s.firebase_use_adc, max_parallel=max(1, s.worker_concurrency),
        )
    log.warning("No FIREBASE_CREDENTIALS_JSON/PATH or BS_FIREBASE_USE_ADC set: push notifications are only logged")
    return LoggingSender()
