from functools import lru_cache
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.i18n import resolve_locale
from app.models import Baby, User
from app.security import TokenError, decode_token

SessionDep = Annotated[AsyncSession, Depends(get_session)]
_bearer = HTTPBearer(auto_error=False)


async def get_current_user(
    session: SessionDep,
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")
    try:
        payload = decode_token(creds.credentials, "access")
    except TokenError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")
    user = await session.get(User, int(payload["sub"]))
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User not found")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


async def require_admin(user: CurrentUser) -> User:
    if user.role != "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin role required")
    return user


AdminUser = Annotated[User, Depends(require_admin)]


async def get_owned_baby(baby_id: int, user: CurrentUser, session: SessionDep) -> Baby:
    baby = await session.get(Baby, baby_id)
    # Return 404 (not 403) for other users' babies so ids aren't revealed.
    if baby is None or baby.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Baby not found")
    return baby


OwnedBaby = Annotated[Baby, Depends(get_owned_baby)]


def get_locale(
    lang: Annotated[str | None, Query(description="Override language, e.g. 'he'")] = None,
    accept_language: Annotated[str | None, Header()] = None,
) -> str:
    """Content language for parent-facing responses: ?lang= wins, then Accept-Language, then English."""
    return resolve_locale(lang, accept_language)


Locale = Annotated[str, Depends(get_locale)]


@lru_cache
def push_sender():
    """The process-wide PushSender (FCM when configured). Tests override this dependency."""
    from app.services.notifications import get_push_sender

    return get_push_sender()
