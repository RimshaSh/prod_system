"""User and team management (users spec §4)."""

from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import BusinessRuleViolation, Conflict, NotFound
from app.core.pagination import PageParams, paginate
from app.modules.auth.service import revoke_all_for_user
from app.modules.users.models import Team, User, UserRole


def get_user(session: Session, user_id: int) -> User:
    user = session.get(User, user_id)
    if user is None:
        raise NotFound("User not found")
    return user


def list_users(
    session: Session,
    params: PageParams,
    q: str | None = None,
    role: UserRole | None = None,
    is_active: bool | None = None,
) -> tuple[list[User], int]:
    stmt = select(User).order_by(User.name, User.id)
    if q:
        like = f"%{q.strip().lower()}%"
        stmt = stmt.where(or_(func.lower(User.name).like(like), User.email.like(like)))
    if role is not None:
        stmt = stmt.where(User.role == role)
    if is_active is not None:
        stmt = stmt.where(User.is_active.is_(is_active))
    return paginate(session, stmt, params)


def _active_admin_count(session: Session) -> int:
    return (
        session.scalar(
            select(func.count(User.id)).where(User.role == UserRole.ADMIN, User.is_active.is_(True))
        )
        or 0
    )


def _guard_admin_removal(session: Session, target: User) -> None:
    """USR-R2: never remove the last active admin."""
    if target.role == UserRole.ADMIN and target.is_active and _active_admin_count(session) <= 1:
        raise BusinessRuleViolation("Cannot remove the last active admin", code="LAST_ADMIN")


def _guard_self(actor: User | None, target: User) -> None:
    """USR-R1: admins cannot demote or deactivate themselves."""
    if actor is not None and actor.id == target.id:
        raise BusinessRuleViolation("You cannot modify your own account", code="CANNOT_MODIFY_SELF")


def change_role(session: Session, actor: User | None, target_id: int, role: UserRole) -> User:
    target = get_user(session, target_id)
    _guard_self(actor, target)
    if target.role == role:
        return target
    if role != UserRole.ADMIN:
        _guard_admin_removal(session, target)
    target.role = role
    session.flush()
    return target


def deactivate(session: Session, actor: User | None, target_id: int) -> User:
    target = get_user(session, target_id)
    _guard_self(actor, target)
    if not target.is_active:  # USR-R7 idempotent
        return target
    _guard_admin_removal(session, target)
    target.is_active = False
    revoke_all_for_user(session, target.id)  # USR-R3
    session.flush()
    return target


def activate(session: Session, target_id: int) -> User:
    target = get_user(session, target_id)
    target.is_active = True
    session.flush()
    return target


def list_teams(session: Session) -> list[Team]:
    return list(session.scalars(select(Team).order_by(Team.name)))


def create_team(session: Session, name: str) -> Team:
    exists = session.scalar(select(Team.id).where(func.lower(Team.name) == name.lower()))
    if exists is not None:
        raise Conflict("Team name already exists", code="TEAM_NAME_TAKEN")
    team = Team(name=name)
    session.add(team)
    try:
        session.flush()
    except IntegrityError as e:
        raise Conflict("Team name already exists", code="TEAM_NAME_TAKEN") from e
    return team
