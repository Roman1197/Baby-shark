import asyncio

from fastapi import APIRouter, HTTPException, Request, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy import select

from app.deps import SessionDep
from app.models import User
from app.schemas.auth import LoginRequest, RefreshRequest, RegisterRequest, TokenPair
from app.security import TokenError, create_token, decode_token, hash_password, verify_password
from app.services.rate_limit import check_auth_attempt

router = APIRouter(prefix="/auth", tags=["auth"])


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
    if await session.scalar(select(User).where(User.email == email)):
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
    return _pair(user)


@router.post("/login", response_model=TokenPair)
async def login(body: LoginRequest, request: Request, session: SessionDep) -> TokenPair:
    check_auth_attempt(request, body.email)
    user = await session.scalar(select(User).where(User.email == body.email.lower()))
    if user is None or not await asyncio.to_thread(verify_password, body.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Email or password is incorrect")
    return _pair(user)


@router.post("/refresh", response_model=TokenPair)
async def refresh(body: RefreshRequest, session: SessionDep) -> TokenPair:
    try:
        payload = decode_token(body.refresh_token, "refresh")
    except TokenError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired refresh token")
    user = await session.get(User, int(payload["sub"]))
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User not found")
    return _pair(user)


# Apple / Google Sign-In: add POST /auth/apple and POST /auth/google here. Verify the
# provider ID token (JWKS), upsert a parent user by provider subject, and return _pair(user).
# Those are additive endpoints, so the existing token contract stays unchanged.
