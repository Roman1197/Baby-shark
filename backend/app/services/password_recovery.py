"""Password recovery by e-mailed one-time code.

Codes are 6 digits, stored as an HMAC (never in clear), expire after BS_PASSWORD_RESET_MINUTES, and stop working
after BS_PASSWORD_RESET_MAX_ATTEMPTS wrong tries. Requesting a new code invalidates the previous ones.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import PasswordResetCode, User
from app.services.mailer import send_email

log = logging.getLogger("babyshark.recovery")


def _code_hash(user_id: int, code: str) -> str:
    key = hashlib.sha256(("reset|" + get_settings().jwt_secret).encode()).digest()
    return hmac.new(key, f"{user_id}:{code}".encode(), hashlib.sha256).hexdigest()


async def request_code(session: AsyncSession, user: User) -> None:
    """Issue a new code for the account and e-mail it. Callers answer the same way whether or not the account exists."""
    s = get_settings()
    code = f"{secrets.randbelow(1_000_000):06d}"
    now = datetime.now(timezone.utc)
    await session.execute(delete(PasswordResetCode).where(PasswordResetCode.user_id == user.id))
    session.add(PasswordResetCode(
        user_id=user.id,
        code_hash=_code_hash(user.id, code),
        expires_at=now + timedelta(minutes=s.password_reset_minutes),
    ))
    await session.commit()
    body = (
        f"Your Baby Shark password reset code is: {code}\n\n"
        f"It works for {s.password_reset_minutes} minutes. If you did not ask for it, ignore this e-mail."
    )
    sent = await send_email(user.email, "Your Baby Shark reset code", body)
    if not sent and not s.is_prod:
        log.warning("DEV ONLY: reset code for user %s is %s", user.id, code)


async def consume_code(session: AsyncSession, user: User, code: str) -> bool:
    """True when the code is right and still valid. Each wrong try counts; a right code clears all codes."""
    s = get_settings()
    now = datetime.now(timezone.utc)
    row = await session.scalar(
        select(PasswordResetCode)
        .where(PasswordResetCode.user_id == user.id, PasswordResetCode.expires_at > now)
        .order_by(PasswordResetCode.id.desc())
        .limit(1)
    )
    if row is None or row.attempts >= s.password_reset_max_attempts:
        return False
    if hmac.compare_digest(row.code_hash, _code_hash(user.id, code)):
        await session.execute(delete(PasswordResetCode).where(PasswordResetCode.user_id == user.id))
        await session.commit()
        return True
    row.attempts += 1
    await session.commit()
    return False
