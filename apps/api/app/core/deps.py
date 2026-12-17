"""Request dependencies: current user and role guards (core spec §2.5)."""

from __future__ import annotations

from collections.abc import Callable

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import Forbidden, Unauthorized
from app.core.security import decode_access_token
from app.modules.users.models import User, UserRole

_bearer = HTTPBearer(auto_error=False)


def user_from_token(session: Session, token: str) -> User:
    payload = decode_access_token(token)
    try:
        user_id = int(str(payload["sub"]))
    except ValueError as e:
        raise Unauthorized("Invalid token", code="INVALID_TOKEN") from e
    user = session.get(User, user_id)
    if user is None or not user.is_active:
        raise Unauthorized("User not found or inactive", code="UNAUTHORIZED")
    return user


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User:
    if creds is None or creds.scheme.lower() != "bearer" or not creds.credentials:
        raise Unauthorized("Missing bearer token")
    return user_from_token(db, creds.credentials)


def require_role(*roles: UserRole) -> Callable[..., User]:
    def dep(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise Forbidden("Insufficient role")
        return user

    return dep


require_admin = require_role(UserRole.ADMIN)
require_responder = require_role(UserRole.ADMIN, UserRole.RESPONDER)
