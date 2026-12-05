import asyncio
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, Request, status
from app.fs import IntegrityError

from app.deps import Locale, SessionDep
from app.i18n import resolve_locale
from app.domain.password import password_problems
from app.models import User
from app.schemas.auth import (
    ForgotPasswordRequest,
    GoogleSignInRequest,
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenPair,
)
from app.security import TokenError, session_still_valid, create_token, decode_token, hash_password, verify_password
from app.services import google_auth, password_recovery
from app.services.rate_limit import check_auth_attempt

router = APIRouter(prefix="/auth", tags=["auth"])


async def _seen(session: SessionDep, user: User, request: Request) -> None:
    """Record that the parent is using the app now, and in which language (admin statistics). At most one write
    per 12 hours per parent (the statistics count days), so token refreshes stay free."""
    now = datetime.now(timezone.utc)
    if user.last_active_at is None or now - user.last_active_at > timedelta(hours=12):
        user.last_active_at = now
    user.locale = resolve_locale(None, request.headers.get("accept-language"))
    await session.commit()  # writes nothing when neither changed


def _pair(user: User) -> TokenPair:
    return TokenPair(
        access_token=create_token(user.id, user.role, "access"),
        refresh_token=create_token(user.id, user.role, "refresh"),
        role=user.role,  # type: ignore[arg-type]
    )


@router.post("/register", response_model=TokenPair, status_code=status.HTTP_201_CREATED)
async def register(body: RegisterRequest, request: Request, session: SessionDep) -> TokenPair:
    email = body.email.lower()
    check_auth_attempt(request, email)
    _require_strong_password(body.password, email)
    if await session.first(User, email=email):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists")
    # scrypt takes ~50 ms of CPU and releases the GIL: run it off the event loop so other requests keep flowing.
    password_hash = await asyncio.to_thread(hash_password, body.password)
    user = User(email=email, password_hash=password_hash, role="parent")
    session.add(user)
    try:
        await session.commit()
    except IntegrityError:  # the same email signed up at the same moment (double tap, two devices)
        await session.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists")
    await session.refresh(user)
    await _seen(session, user, request)
    return _pair(user)


def _require_strong_password(password: str, email: str) -> None:
    problems = password_problems(password, email)
    if problems:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "weak_password", "reasons": problems},
        )


@router.post("/login", response_model=TokenPair)
async def login(body: LoginRequest, request: Request, session: SessionDep) -> TokenPair:
    check_auth_attempt(request, body.email)
    user = await session.first(User, email=body.email.lower())
    # Check a password even when there is no account, so the answer takes as long either way and its
    # timing can't tell which e-mails are registered.
    stored = user.password_hash if user is not None else await _dummy_hash()
    if not await asyncio.to_thread(verify_password, body.password, stored) or user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Email or password is incorrect")
    await _seen(session, user, request)
    return _pair(user)


_dummy: str | None = None


async def _dummy_hash() -> str:
    global _dummy
    if _dummy is None:
        _dummy = await asyncio.to_thread(hash_password, "timing-equaliser-not-a-password")
    return _dummy


@router.post("/google", response_model=TokenPair)
async def google(body: GoogleSignInRequest, request: Request, session: SessionDep) -> TokenPair:
    """Sign in or sign up with a Google ID token. An account with the same verified e-mail is linked."""
    if not google_auth.audiences():
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Google sign-in isn't set up")
    check_auth_attempt(request, "google")
    try:
        who = await google_auth.verify(body.id_token)
    except google_auth.GoogleTokenError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Google sign-in failed")
    user = await google_auth.user_for(session, who)
    await _seen(session, user, request)
    return _pair(user)


@router.post("/password/forgot", status_code=status.HTTP_202_ACCEPTED)
async def forgot_password(
    body: ForgotPasswordRequest, request: Request, session: SessionDep, locale: Locale
) -> dict[str, str]:
    """E-mail a reset code. Always answers the same way, so it cannot reveal which e-mails have accounts."""
    email = body.email.lower()
    check_auth_attempt(request, email)
    user = await session.first(User, email=email)
    if user is not None:
        await password_recovery.request_code(session, user, locale)
    return {"status": "sent"}


@router.post("/password/reset", status_code=status.HTTP_204_NO_CONTENT)
async def reset_password(body: ResetPasswordRequest, request: Request, session: SessionDep) -> None:
    email = body.email.lower()
    check_auth_attempt(request, email)
    _require_strong_password(body.new_password, email)  # checked first, so a weak try does not use up the code
    user = await session.first(User, email=email)
    if user is None or not await password_recovery.consume_code(session, user, body.code):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "The code is wrong or has expired")
    user.password_hash = await asyncio.to_thread(hash_password, body.new_password)
    # Every phone that was signed in must sign in again with the new password.
    user.sessions_valid_after = datetime.now(timezone.utc)
    await session.commit()


@router.post("/refresh", response_model=TokenPair)
async def refresh(body: RefreshRequest, request: Request, session: SessionDep) -> TokenPair:
    try:
        payload = decode_token(body.refresh_token, "refresh")
    except TokenError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired refresh token")
    user = await session.get(User, int(payload["sub"]))
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User not found")
    if not session_still_valid(payload, user.sessions_valid_after):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Please sign in again")
    await _seen(session, user, request)
    return _pair(user)


# Apple / Google Sign-In: add POST /auth/apple and POST /auth/google here. Verify the
# provider ID token (JWKS), upsert a parent user by provider subject, and return _pair(user).
# Those are additive endpoints, so the existing token contract stays unchanged.
