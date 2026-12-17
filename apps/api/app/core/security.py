"""Password hashing and JWT helpers (core spec §2.5).

bcrypt only uses the first 72 bytes of its input. Passwords may be up to 128 characters
(AUTH-R2), so the password is first reduced with SHA-256 (base64 encoded, 44 bytes). That
way every character counts.
"""

from __future__ import annotations

import base64
import hashlib
import secrets
from datetime import datetime, timedelta

import bcrypt
import jwt

from app.core.config import get_settings
from app.core.db import utcnow
from app.core.errors import Unauthorized

ALGORITHM = "HS256"


def _prehash(password: str) -> bytes:
    return base64.b64encode(hashlib.sha256(password.encode("utf-8")).digest())


def hash_password(password: str) -> str:
    rounds = get_settings().BCRYPT_ROUNDS
    return bcrypt.hashpw(_prehash(password), bcrypt.gensalt(rounds=rounds)).decode()


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(_prehash(password), password_hash.encode())
    except ValueError:
        return False


_DUMMY_HASH: str | None = None


def dummy_verify(password: str) -> None:
    """Spend about the same time as a real check, so timing doesn't reveal unknown emails."""
    global _DUMMY_HASH
    if _DUMMY_HASH is None:
        _DUMMY_HASH = hash_password("dummy-password-1")
    verify_password(password, _DUMMY_HASH)


def create_access_token(
    user_id: int, role: str, *, expires_at: datetime | None = None, now: datetime | None = None
) -> str:
    s = get_settings()
    iat = now or utcnow()
    exp = expires_at or iat + timedelta(minutes=s.JWT_ACCESS_TTL_MIN)
    payload = {"sub": str(user_id), "role": role, "iat": int(iat.timestamp()), "exp": exp}
    return jwt.encode(payload, s.JWT_SECRET, algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict[str, object]:
    try:
        payload = jwt.decode(token, get_settings().JWT_SECRET, algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError as e:
        raise Unauthorized("Token expired", code="TOKEN_EXPIRED") from e
    except jwt.PyJWTError as e:
        raise Unauthorized("Invalid token", code="INVALID_TOKEN") from e
    if "sub" not in payload:
        raise Unauthorized("Invalid token", code="INVALID_TOKEN")
    return payload


def new_refresh_token() -> tuple[str, str]:
    """Return (raw_token, sha256_hex)."""
    raw = secrets.token_urlsafe(32)
    return raw, hash_refresh_token(raw)


def hash_refresh_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()
