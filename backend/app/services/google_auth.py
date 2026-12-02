"""Sign in with Google: check a Google ID token and find, link or create the parent's account.

The app gets the ID token from Google (Android Credential Manager) and sends it to POST /auth/google. The token
must be signed by Google, issued for one of our OAuth client ids (BS_GOOGLE_CLIENT_IDS) and carry a verified
e-mail. An existing account with that e-mail is linked, so a parent never ends up with two accounts.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from functools import lru_cache

import jwt
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import User

GOOGLE_CERTS_URL = "https://www.googleapis.com/oauth2/v3/certs"
GOOGLE_ISSUERS = frozenset({"accounts.google.com", "https://accounts.google.com"})
# Stored as the password hash of accounts made with Google: it never matches a password (security.verify_password
# accepts only "scrypt$…"). A password reset can still give the account a password later.
NO_PASSWORD = "google$no-password"


class GoogleTokenError(Exception):
    """The token isn't a valid Google sign-in for this app."""


@dataclass(frozen=True)
class GoogleIdentity:
    subject: str  # Google's stable account id
    email: str


def audiences() -> list[str]:
    """Our OAuth client ids (the Web client id the app requests tokens for). Empty: Google sign-in is off."""
    return [c.strip() for c in get_settings().google_client_ids.split(",") if c.strip()]


@lru_cache
def _keys() -> jwt.PyJWKClient:
    return jwt.PyJWKClient(GOOGLE_CERTS_URL, cache_keys=True, lifespan=3600)


def identity_from_token(token: str, allowed: list[str], keys=None) -> GoogleIdentity:
    """Blocking: fetches Google's keys when they aren't cached. Raises GoogleTokenError."""
    try:
        key = (keys or _keys()).get_signing_key_from_jwt(token).key
        claims = jwt.decode(token, key, algorithms=["RS256"], audience=allowed,
                            options={"require": ["exp", "iat", "iss", "aud", "sub"]})
    except jwt.PyJWTError as exc:
        raise GoogleTokenError(str(exc)) from exc
    if claims.get("iss") not in GOOGLE_ISSUERS:
        raise GoogleTokenError("not issued by Google")
    email = str(claims.get("email") or "").strip().lower()
    if not email or claims.get("email_verified") not in (True, "true"):
        raise GoogleTokenError("Google account e-mail is not verified")
    return GoogleIdentity(subject=str(claims["sub"]), email=email)


async def verify(token: str) -> GoogleIdentity:
    return await asyncio.to_thread(identity_from_token, token, audiences())


async def user_for(session: AsyncSession, who: GoogleIdentity) -> User:
    """The account for this Google identity: already linked, linked now by e-mail, or new."""
    user = await session.scalar(select(User).where(User.google_sub == who.subject))
    if user is not None:
        return user
    user = await session.scalar(select(User).where(User.email == who.email))
    if user is not None:
        user.google_sub = who.subject  # Google verified the e-mail, so this is the same parent
    else:
        user = User(email=who.email, password_hash=NO_PASSWORD, role="parent", google_sub=who.subject)
        session.add(user)
    try:
        await session.commit()
    except IntegrityError:  # the same first sign-in on two phones at once
        await session.rollback()
        user = await session.scalar(select(User).where(User.google_sub == who.subject))
        if user is None:
            raise
    await session.refresh(user)
    return user
