"""Password hashing (stdlib scrypt) and JWT access and refresh tokens (PyJWT)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Literal

import jwt

from app.config import get_settings

_SCRYPT_N, _SCRYPT_R, _SCRYPT_P = 2**14, 8, 1


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=_SCRYPT_N, r=_SCRYPT_R, p=_SCRYPT_P)
    return "scrypt$" + base64.b64encode(salt).decode() + "$" + base64.b64encode(digest).decode()


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, salt_b64, digest_b64 = stored.split("$")
    except ValueError:
        return False
    if scheme != "scrypt":
        return False
    salt = base64.b64decode(salt_b64)
    expected = base64.b64decode(digest_b64)
    actual = hashlib.scrypt(password.encode(), salt=salt, n=_SCRYPT_N, r=_SCRYPT_R, p=_SCRYPT_P)
    return hmac.compare_digest(actual, expected)


TokenKind = Literal["access", "refresh"]


def create_token(user_id: int, role: str, kind: TokenKind) -> str:
    s = get_settings()
    now = datetime.now(timezone.utc)
    ttl = timedelta(minutes=s.access_token_minutes) if kind == "access" else timedelta(days=s.refresh_token_days)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": role,
        "typ": kind,
        "iat": now,
        "iat_ms": int(now.timestamp() * 1000),  # JWT's iat is whole seconds; this orders tokens around a reset
        "exp": now + ttl,
        "jti": secrets.token_hex(8),
    }
    return jwt.encode(payload, s.jwt_secret, algorithm=s.jwt_algorithm)


class TokenError(Exception):
    pass


def decode_token(token: str, expected_kind: TokenKind) -> dict[str, Any]:
    s = get_settings()
    try:
        payload = jwt.decode(token, s.jwt_secret, algorithms=[s.jwt_algorithm])
    except jwt.PyJWTError as exc:
        raise TokenError(str(exc)) from exc
    if payload.get("typ") != expected_kind:
        raise TokenError("wrong token type")
    return payload


def session_still_valid(payload: dict[str, Any], valid_after: datetime | None) -> bool:
    """False for a token issued before the account's sessions were ended (a password reset)."""
    if valid_after is None:
        return True
    if valid_after.tzinfo is None:
        valid_after = valid_after.replace(tzinfo=timezone.utc)
    cutoff_ms = int(valid_after.timestamp() * 1000)
    issued_ms = payload.get("iat_ms")
    if not isinstance(issued_ms, int):  # tokens from before this change carry whole seconds only
        issued = payload.get("iat")
        return isinstance(issued, (int, float)) and issued * 1000 >= cutoff_ms
    return issued_ms >= cutoff_ms
