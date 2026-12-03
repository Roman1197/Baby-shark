"""Deleting an account: from the app (DELETE /me) or from the public web page (/account/delete).

Deleting the user row removes everything tied to it: babies and their progress, care log and milestones,
subscription state, devices, notification settings and reset codes (every such table cascades on delete).
A store subscription lives with Google or Apple and is not cancelled here; the app and the page say so.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

import jwt
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import User
from app.services.mailer import send_email
from app.i18n.messages import msg

log = logging.getLogger("babyshark.account")

DELETE_LINK_MINUTES = 60
_TYPE = "account_delete"


async def delete_user(session: AsyncSession, user_id: int) -> None:
    await session.execute(delete(User).where(User.id == user_id))
    await session.commit()
    log.info("account %s deleted", user_id)


def deletion_token(user: User, now: datetime | None = None) -> str:
    now = now or datetime.now(timezone.utc)
    s = get_settings()
    return jwt.encode({"sub": str(user.id), "email": user.email, "typ": _TYPE, "iat": now,
                       "exp": now + timedelta(minutes=DELETE_LINK_MINUTES)}, s.jwt_secret, algorithm=s.jwt_algorithm)


async def user_for_token(session: AsyncSession, token: str) -> User | None:
    """The account a deletion link is for, or None when the link is wrong, expired or for an account that changed."""
    s = get_settings()
    try:
        claims = jwt.decode(token, s.jwt_secret, algorithms=[s.jwt_algorithm])
    except jwt.PyJWTError:
        return None
    if claims.get("typ") != _TYPE or not str(claims.get("sub", "")).isdigit():
        return None
    user = await session.get(User, int(claims["sub"]))
    return user if user is not None and user.email == claims.get("email") else None


async def send_deletion_link(session: AsyncSession, email: str, base_url: str, locale: str) -> None:
    """E-mail a confirmation link when the account exists. Callers answer the same way either way."""
    user = await session.scalar(select(User).where(User.email == email))
    if user is None:
        return
    link = f"{base_url.rstrip('/')}/account/delete/confirm?token={deletion_token(user)}&lang={locale}"
    body = msg(locale, "del_mail_body", minutes=DELETE_LINK_MINUTES, link=link)
    if not await send_email(user.email, msg(locale, "del_mail_subject"), body) and not get_settings().is_prod:
        log.warning("DEV ONLY: account deletion link for user %s: %s", user.id, link)
