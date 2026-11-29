"""Firebase Cloud Messaging (HTTP v1) sender, via firebase-admin.

Credentials come from FIREBASE_CREDENTIALS_JSON (the service-account JSON itself) or
FIREBASE_CREDENTIALS_PATH (a path to it). Never commit them.
"""

from __future__ import annotations

import asyncio
import json
import logging
from concurrent.futures import ThreadPoolExecutor

from app.services.notifications import PushMessage, SendResult

log = logging.getLogger("fcm")
APP_NAME = "babyshark"


class FirebasePushSender:
    def __init__(
        self, *, credentials_json: str | None = None, credentials_path: str | None = None, use_adc: bool = False,
        max_parallel: int = 32,
    ) -> None:
        import firebase_admin
        from firebase_admin import credentials

        if credentials_json:
            cred = credentials.Certificate(json.loads(credentials_json))
        elif credentials_path:
            cred = credentials.Certificate(credentials_path)
        elif use_adc:  # Cloud Run's own service account (it needs the Firebase Cloud Messaging API Admin role)
            cred = credentials.ApplicationDefault()
        else:
            raise ValueError("Set FIREBASE_CREDENTIALS_JSON or FIREBASE_CREDENTIALS_PATH")
        try:
            self._app = firebase_admin.get_app(APP_NAME)
        except ValueError:
            self._app = firebase_admin.initialize_app(cred, name=APP_NAME)
        # Own thread pool: asyncio's default one has only cpu+4 threads, which would cap the worker's
        # parallel sends far below its concurrency on a small VM. Each send is an HTTPS call that mostly waits.
        self._pool = ThreadPoolExecutor(max_workers=max_parallel, thread_name_prefix="fcm")

    async def send(self, message: PushMessage) -> SendResult:
        # firebase-admin is synchronous; keep the event loop free.
        return await asyncio.get_running_loop().run_in_executor(self._pool, self._send, message)

    def _send(self, m: PushMessage) -> SendResult:
        from firebase_admin import exceptions, messaging

        msg = messaging.Message(
            token=m.token,
            notification=messaging.Notification(title=m.title, body=m.body),
            data=m.data,
            android=messaging.AndroidConfig(
                priority="high",
                notification=messaging.AndroidNotification(channel_id=m.channel_id),
            ),
            apns=messaging.APNSConfig(payload=messaging.APNSPayload(aps=messaging.Aps(sound="default"))),
        )
        try:
            return SendResult(message_id=messaging.send(msg, app=self._app))
        except messaging.UnregisteredError:
            return SendResult(error_code="UNREGISTERED")
        except exceptions.FirebaseError as e:
            log.warning("FCM send failed: %s %s", e.code, e)
            return SendResult(error_code=str(e.code or "UNKNOWN"))
