"""People coordination: incident roles and the exactly-one-IC rule (participants spec)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import utcnow
from app.core.errors import BusinessRuleViolation, Forbidden, NotFound, ValidationFailed
from app.core.events import bus
from app.modules.incidents.lookup import get_incident
from app.modules.participants.events import (
    CommanderChanged,
    ParticipantJoined,
    ParticipantLeft,
    ParticipantRoleChanged,
)
from app.modules.participants.models import IncidentRole, Participant
from app.modules.users.models import User, UserRole


# ---------------------------------------------------------------------------
# Queries used by other modules
# ---------------------------------------------------------------------------
def get_active(session: Session, incident_id: int, user_id: int) -> Participant | None:
    return session.scalars(
        select(Participant).where(
            Participant.incident_id == incident_id,
            Participant.user_id == user_id,
            Participant.left_at.is_(None),
        )
    ).first()


def get_role(session: Session, incident_id: int, user_id: int) -> IncidentRole | None:
    p = get_active(session, incident_id, user_id)
    return p.role if p else None


def get_active_ic(session: Session, incident_id: int) -> Participant | None:
    return session.scalars(
        select(Participant).where(
            Participant.incident_id == incident_id,
            Participant.role == IncidentRole.IC,
            Participant.left_at.is_(None),
        )
    ).first()


def is_commander(session: Session, incident_id: int, user: User) -> bool:
    """INC-R4: the active IC or any ADMIN may command the incident."""
    if user.role == UserRole.ADMIN:
        return True
    return get_role(session, incident_id, user.id) == IncidentRole.IC


def assert_commander(session: Session, incident_id: int, user: User) -> None:
    if not is_commander(session, incident_id, user):
        raise Forbidden("Only the Incident Commander or an admin can do this",
                        code="NOT_INCIDENT_COMMANDER")


def is_active_participant(session: Session, incident_id: int, user_id: int) -> bool:
    return get_active(session, incident_id, user_id) is not None


def has_ever_participated(session: Session, incident_id: int, user_id: int) -> bool:
    return (
        session.scalar(
            select(Participant.id).where(
                Participant.incident_id == incident_id, Participant.user_id == user_id
            )
        )
        is not None
    )


def list_participants(
    session: Session, incident_id: int, include_left: bool = False
) -> list[Participant]:
    get_incident(session, incident_id)
    stmt = select(Participant).where(Participant.incident_id == incident_id)
    if not include_left:
        stmt = stmt.where(Participant.left_at.is_(None))
    return list(session.scalars(stmt.order_by(Participant.joined_at, Participant.id)))


# ---------------------------------------------------------------------------
# Mutations
# ---------------------------------------------------------------------------
def _eligible_user(session: Session, user_id: int) -> User:
    """PAR-R3: must exist, be active, and be a RESPONDER or ADMIN."""
    user = session.get(User, user_id)
    if user is None:
        raise ValidationFailed("User not found", code="USER_NOT_FOUND")
    if not user.can_take_incident_roles:
        raise BusinessRuleViolation(
            "User cannot take incident roles (inactive or viewer)", code="USER_NOT_ELIGIBLE"
        )
    return user


def _add(
    session: Session, incident_id: int, user: User, role: IncidentRole, actor_id: int | None
) -> Participant:
    p = Participant(incident_id=incident_id, user_id=user.id, role=role, joined_at=utcnow())
    session.add(p)
    session.flush()
    bus.publish(
        session,
        ParticipantJoined(
            incident_id=incident_id,
            actor_id=actor_id,
            user_id=user.id,
            user_name=user.name,
            role=role.value,
        ),
    )
    return p


def add_initial_commander(session: Session, incident_id: int, user: User) -> Participant:
    """Called on declare. The declarer becomes IC. No separate timeline entry is written,
    because INCIDENT_DECLARED already names the declarer."""
    p = Participant(incident_id=incident_id, user_id=user.id, role=IncidentRole.IC)
    session.add(p)
    session.flush()
    return p


def ensure_participant(
    session: Session,
    incident_id: int,
    user: User,
    actor_id: int | None,
    role: IncidentRole = IncidentRole.RESPONDER,
) -> Participant:
    """Idempotent: return the active membership, or add the user (used by action-items)."""
    existing = get_active(session, incident_id, user.id)
    if existing:
        return existing
    return _add(session, incident_id, user, role, actor_id)


def join(session: Session, incident_id: int, actor: User) -> Participant:
    get_incident(session, incident_id, lock=True)
    existing = get_active(session, incident_id, actor.id)
    if existing:  # PAR-R5 idempotent
        return existing
    return _add(session, incident_id, actor, IncidentRole.RESPONDER, actor.id)


def leave(session: Session, incident_id: int, actor: User) -> Participant:
    get_incident(session, incident_id, lock=True)
    p = get_active(session, incident_id, actor.id)
    if p is None:
        raise NotFound("You are not a participant", code="NOT_A_PARTICIPANT")
    return _deactivate(session, p, actor, removed=False)


def _deactivate(session: Session, p: Participant, actor: User, removed: bool) -> Participant:
    if p.role == IncidentRole.IC:
        raise BusinessRuleViolation(
            "The Incident Commander must hand over before leaving", code="IC_MUST_HAND_OVER"
        )
    p.left_at = utcnow()
    session.flush()
    bus.publish(
        session,
        ParticipantLeft(
            incident_id=p.incident_id,
            actor_id=actor.id,
            user_id=p.user_id,
            user_name=p.user.name,
            removed=removed,
        ),
    )
    return p


def add_participant(
    session: Session, incident_id: int, actor: User, user_id: int, role: IncidentRole
) -> Participant:
    get_incident(session, incident_id, lock=True)
    assert_commander(session, incident_id, actor)
    if role == IncidentRole.IC:
        raise BusinessRuleViolation(
            "Use the commander endpoint to assign IC", code="USE_COMMANDER_ENDPOINT"
        )
    user = _eligible_user(session, user_id)
    existing = get_active(session, incident_id, user.id)
    if existing:
        if existing.role != role and existing.role != IncidentRole.IC:
            return _set_role(session, existing, role, actor)
        return existing
    return _add(session, incident_id, user, role, actor.id)


def _set_role(session: Session, p: Participant, role: IncidentRole, actor: User) -> Participant:
    old = p.role
    p.role = role
    session.flush()
    bus.publish(
        session,
        ParticipantRoleChanged(
            incident_id=p.incident_id,
            actor_id=actor.id,
            user_id=p.user_id,
            user_name=p.user.name,
            from_role=old.value,
            to_role=role.value,
        ),
    )
    return p


def change_role(
    session: Session, incident_id: int, actor: User, user_id: int, role: IncidentRole
) -> Participant:
    get_incident(session, incident_id, lock=True)
    assert_commander(session, incident_id, actor)
    p = get_active(session, incident_id, user_id)
    if p is None:
        raise NotFound("User is not a participant", code="NOT_A_PARTICIPANT")
    if role == IncidentRole.IC or p.role == IncidentRole.IC:  # PAR-R4
        raise BusinessRuleViolation(
            "Use the commander endpoint to change the IC", code="USE_COMMANDER_ENDPOINT"
        )
    if p.role == role:
        return p
    return _set_role(session, p, role, actor)


def remove(session: Session, incident_id: int, actor: User, user_id: int) -> Participant:
    get_incident(session, incident_id, lock=True)
    assert_commander(session, incident_id, actor)
    p = get_active(session, incident_id, user_id)
    if p is None:
        raise NotFound("User is not a participant", code="NOT_A_PARTICIPANT")
    return _deactivate(session, p, actor, removed=True)


def hand_over(session: Session, incident_id: int, actor: User, to_user_id: int) -> Participant:
    """PAR-R2: atomic IC handover. The row lock serialises concurrent handovers (PAR-TC-17)."""
    get_incident(session, incident_id, lock=True)
    assert_commander(session, incident_id, actor)
    target = _eligible_user(session, to_user_id)
    current = get_active_ic(session, incident_id)
    if current is not None and current.user_id == target.id:
        raise BusinessRuleViolation("User is already the Incident Commander", code="NO_OP")
    from_user_id = current.user_id if current else None
    if current is not None:
        current.role = IncidentRole.RESPONDER
        session.flush()  # demote first so the one-IC unique index is never violated
    target_p = get_active(session, incident_id, target.id)
    if target_p is None:
        target_p = Participant(incident_id=incident_id, user_id=target.id, role=IncidentRole.IC)
        session.add(target_p)
    else:
        target_p.role = IncidentRole.IC
    session.flush()
    bus.publish(
        session,
        CommanderChanged(
            incident_id=incident_id,
            actor_id=actor.id,
            from_user_id=from_user_id,
            to_user_id=target.id,
            to_user_name=target.name,
        ),
    )
    return target_p
