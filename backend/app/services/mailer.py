"""Sends transactional e-mail over SMTP (stdlib only, run in a thread so the event loop keeps serving)."""

from __future__ import annotations

import asyncio
import logging
import smtplib
import ssl
from email.message import EmailMessage

from app.config import get_settings

log = logging.getLogger("babyshark.mail")


def _send_blocking(to: str, subject: str, body: str) -> None:
    s = get_settings()
    msg = EmailMessage()
    msg["From"] = s.smtp_from
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=15) as smtp:
        smtp.starttls(context=ssl.create_default_context())
        if s.smtp_username:
            smtp.login(s.smtp_username, s.smtp_password)
        smtp.send_message(msg)


async def send_email(to: str, subject: str, body: str) -> bool:
    """Return True when the message was handed to the SMTP server."""
    s = get_settings()
    if not s.smtp_host:
        # Never log a recovery code in production. Dev logs it so the flow can be tried without SMTP.
        if s.is_prod:
            log.error("SMTP is not configured: password recovery e-mail was not sent")
        return False
    try:
        await asyncio.to_thread(_send_blocking, to, subject, body)
        return True
    except (smtplib.SMTPException, OSError):
        log.exception("password recovery e-mail failed to send")
        return False
