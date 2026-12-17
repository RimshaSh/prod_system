"""Test data helpers. They write directly through the ORM and commit, so the API sees the data."""

from __future__ import annotations

import itertools

from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.modules.users.models import Team, User, UserRole

DEFAULT_PASSWORD = "Passw0rd!"
_seq = itertools.count(1)


def make_user(
    db: Session,
    *,
    email: str | None = None,
    name: str | None = None,
    role: UserRole = UserRole.RESPONDER,
    password: str = DEFAULT_PASSWORD,
    active: bool = True,
) -> User:
    n = next(_seq)
    user = User(
        email=(email or f"user{n}@example.com").lower(),
        name=name or f"User {n}",
        password_hash=hash_password(password),
        role=role,
        is_active=active,
    )
    db.add(user)
    db.commit()
    return user


def make_admin(db: Session, **kw: object) -> User:
    return make_user(db, role=UserRole.ADMIN, **kw)  # type: ignore[arg-type]


def make_viewer(db: Session, **kw: object) -> User:
    return make_user(db, role=UserRole.VIEWER, **kw)  # type: ignore[arg-type]


def make_team(db: Session, name: str | None = None) -> Team:
    team = Team(name=name or f"Team {next(_seq)}")
    db.add(team)
    db.commit()
    return team


def token_for(user: User) -> str:
    return create_access_token(user.id, user.role.value)


def auth(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {token_for(user)}"}
