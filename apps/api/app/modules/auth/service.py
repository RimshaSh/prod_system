"""Auth business logic (auth spec §4)."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import func, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import utcnow
from app.core.errors import Conflict, Unauthorized
from app.core.security import (
    create_access_token,
    dummy_verify,
    hash_password,
    hash_refresh_token,
    new_refresh_token,
    verify_password,
)
from app.modules.auth.models import RefreshToken
from app.modules.auth.schemas import RegisterIn
from app.modules.users.models import User, UserRole

_REGISTER_LOCK_KEY = 815_001  # advisory lock that serialises the first-user (bootstrap) check


def register(session: Session, data: RegisterIn) -> User:
    session.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": _REGISTER_LOCK_KEY})
    if session.scalar(select(User.id).where(User.email == data.email)) is not None:
        raise Conflict("Email already registered", code="EMAIL_TAKEN")
    is_first = (session.scalar(select(func.count(User.id))) or 0) == 0
    user = User(
        email=data.email,
        name=data.name,
        password_hash=hash_password(data.password),
        role=UserRole.ADMIN if is_first else UserRole.RESPONDER,  # AUTH-R4
        is_active=True,
    )
    session.add(user)
    try:
        session.flush()
    except IntegrityError as e:  # lost a race on the unique email
        raise Conflict("Email already registered", code="EMAIL_TAKEN") from e
    return user


def authenticate(session: Session, email: str, password: str) -> User:
    user = session.scalar(select(User).where(User.email == email))
    if user is None:
        dummy_verify(password)
        raise Unauthorized("Invalid email or password", code="INVALID_CREDENTIALS")
    if not verify_password(password, user.password_hash):
        raise Unauthorized("Invalid email or password", code="INVALID_CREDENTIALS")
    if not user.is_active:
        raise Unauthorized("Account is disabled", code="ACCOUNT_DISABLED")
    return user


def issue_tokens(session: Session, user: User) -> tuple[str, str]:
    """Return (access_token, raw_refresh_token)."""
    raw, digest = new_refresh_token()
    session.add(
        RefreshToken(
            user_id=user.id,
            token_hash=digest,
            expires_at=utcnow() + timedelta(days=get_settings().JWT_REFRESH_TTL_DAYS),
        )
    )
    session.flush()
    return create_access_token(user.id, user.role.value), raw


def rotate_refresh(session: Session, raw: str | None) -> tuple[User, str, str]:
    """Validate and rotate a refresh token (AUTH-R7).

    Returns (user, access_token, new_raw_refresh). If a revoked token is presented again,
    all of the user's tokens are revoked (reuse detection). That revocation is committed
    before the 401 is raised.
    """
    if not raw:
        raise Unauthorized("Missing refresh token")
    token = session.scalar(
        select(RefreshToken)
        .where(RefreshToken.token_hash == hash_refresh_token(raw))
        .with_for_update()
    )
    if token is None:
        raise Unauthorized("Invalid refresh token", code="INVALID_REFRESH_TOKEN")
    if token.revoked_at is not None:
        revoke_all_for_user(session, token.user_id)
        session.commit()
        raise Unauthorized("Refresh token reuse detected", code="REFRESH_TOKEN_REUSED")
    if token.expires_at <= utcnow():
        raise Unauthorized("Refresh token expired", code="REFRESH_TOKEN_EXPIRED")
    user = session.get(User, token.user_id)
    if user is None or not user.is_active:
        raise Unauthorized("Account is disabled", code="ACCOUNT_DISABLED")
    token.revoked_at = utcnow()
    access, new_raw = issue_tokens(session, user)
    return user, access, new_raw


def revoke(session: Session, raw: str | None) -> None:
    if not raw:
        return
    token = session.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(raw))
    )
    if token is not None and token.revoked_at is None:
        token.revoked_at = utcnow()


def revoke_all_for_user(session: Session, user_id: int) -> None:
    session.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=utcnow())
    )
