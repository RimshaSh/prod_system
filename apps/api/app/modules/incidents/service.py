"""Incident lifecycle (incidents spec)."""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import datetime
from typing import Any

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from app.core.db import utcnow
from app.core.errors import BusinessRuleViolation, Conflict, Forbidden, ValidationFailed
from app.core.events import bus
from app.core.pagination import PageParams, paginate
from app.modules.incidents import presenter
from app.modules.incidents.events import (
    IncidentAcknowledged,
    IncidentDeclared,
    IncidentReopened,
    IncidentResolved,
    IncidentServicesChanged,
    IncidentSeverityChanged,
    IncidentStatusChanged,
    IncidentUpdated,
)
from app.modules.incidents.lookup import get_incident
from app.modules.incidents.models import Incident, IncidentStatus, Severity, incident_services
from app.modules.participants import service as participants
from app.modules.services import service as services
from app.modules.users.models import User, UserRole

# ---------------------------------------------------------------------------
# Resolve guards (FR-6.4). action-items registers one in Phase 3. A guard returns
# a list of blocking items; an empty list means resolving may go ahead.
# ---------------------------------------------------------------------------
ResolveGuard = Callable[[Session, int], list[dict[str, Any]]]
_resolve_guards: list[ResolveGuard] = []


def register_resolve_guard(guard: ResolveGuard) -> None:
    if guard not in _resolve_guards:
        _resolve_guards.append(guard)


# ---------------------------------------------------------------------------
# State machine (INC §4)
# ---------------------------------------------------------------------------
def validate_transition(frm: IncidentStatus, to: IncidentStatus) -> None:
    if frm == to:
        raise BusinessRuleViolation("Incident already has this status", code="NO_OP_TRANSITION")
    if frm == IncidentStatus.RESOLVED and to != IncidentStatus.INVESTIGATING:
        raise BusinessRuleViolation(
            "A resolved incident can only be reopened to INVESTIGATING",
            code="INVALID_TRANSITION",
        )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _lock_for_command(session: Session, incident_id: int, actor: User, version: int) -> Incident:
    """Lock the row, check commander rights, then check the optimistic version (INC-R4, R5)."""
    incident = get_incident(session, incident_id, lock=True)
    participants.assert_commander(session, incident_id, actor)
    if incident.version != version:
        raise Conflict(
            "This incident was changed by someone else",
            code="VERSION_CONFLICT",
            details=presenter.build_one(session, incident).model_dump(mode="json"),
        )
    return incident


def _bump(incident: Incident) -> None:
    incident.version += 1


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------
def declare(
    session: Session,
    actor: User,
    title: str,
    description: str,
    severity: Severity,
    service_ids: list[int],
) -> Incident:
    svcs = services.assert_attachable(session, service_ids)
    now = utcnow()
    incident = Incident(
        title=title,
        description=description,
        severity=severity,
        status=IncidentStatus.INVESTIGATING,
        declared_by_id=actor.id,
        declared_at=now,
        last_update_at=now,
        version=1,
        timeline_seq=0,
    )
    incident.services = svcs
    session.add(incident)
    session.flush()
    participants.add_initial_commander(session, incident.id, actor)
    bus.publish(
        session,
        IncidentDeclared(
            incident_id=incident.id,
            actor_id=actor.id,
            title=title,
            severity=severity.value,
            service_ids=[s.id for s in svcs],
        ),
    )
    return incident


def change_status(
    session: Session,
    actor: User,
    incident_id: int,
    to: IncidentStatus,
    version: int,
    override: bool = False,
    reason: str | None = None,
) -> Incident:
    incident = _lock_for_command(session, incident_id, actor, version)
    frm = incident.status
    validate_transition(frm, to)
    now = utcnow()
    event_cls: type[IncidentStatusChanged] = IncidentStatusChanged
    used_override = False

    if to == IncidentStatus.RESOLVED:
        blocking = [item for guard in _resolve_guards for item in guard(session, incident.id)]
        if blocking:
            if not override:
                raise BusinessRuleViolation(
                    "Open mitigation action items must be closed before resolving",
                    code="OPEN_MITIGATIONS",
                    details={"items": blocking},
                )
            if not reason:
                raise ValidationFailed(
                    "A reason is required to override open mitigations",
                    code="OVERRIDE_REASON_REQUIRED",
                )
            used_override = True
        incident.resolved_at = now
        if incident.acknowledged_at is None:
            incident.acknowledged_at = now
        event_cls = IncidentResolved
    elif frm == IncidentStatus.RESOLVED:  # reopen (INC-R7)
        incident.resolved_at = None
        event_cls = IncidentReopened
    elif frm == IncidentStatus.INVESTIGATING and incident.acknowledged_at is None:
        incident.acknowledged_at = now  # INC-R9

    incident.status = to
    _bump(incident)
    session.flush()
    bus.publish(
        session,
        event_cls(
            incident_id=incident.id,
            actor_id=actor.id,
            from_status=frm.value,
            to_status=to.value,
            override=used_override,
            reason=reason if used_override else None,
        ),
    )
    return incident


def change_severity(
    session: Session, actor: User, incident_id: int, severity: Severity, version: int
) -> Incident:
    incident = _lock_for_command(session, incident_id, actor, version)
    if incident.status == IncidentStatus.RESOLVED:
        raise BusinessRuleViolation("Incident is resolved", code="INCIDENT_RESOLVED")
    if incident.severity == severity:
        raise BusinessRuleViolation("Severity unchanged", code="NO_OP")
    frm = incident.severity
    incident.severity = severity
    _bump(incident)
    session.flush()
    bus.publish(
        session,
        IncidentSeverityChanged(
            incident_id=incident.id,
            actor_id=actor.id,
            from_severity=frm.value,
            to_severity=severity.value,
        ),
    )
    return incident


def set_services(
    session: Session, actor: User, incident_id: int, service_ids: list[int], version: int
) -> Incident:
    incident = _lock_for_command(session, incident_id, actor, version)
    if incident.status == IncidentStatus.RESOLVED:
        raise BusinessRuleViolation("Incident is resolved", code="INCIDENT_RESOLVED")
    current = {s.id for s in incident.services}
    wanted = list(dict.fromkeys(service_ids))
    added = [i for i in wanted if i not in current]
    removed = sorted(current - set(wanted))
    if not added and not removed:
        raise BusinessRuleViolation("Services unchanged", code="NO_OP")
    # Only newly added services must be attachable. Archiving is blocked while the service
    # is in an open incident, so services already attached can never be archived.
    new_svcs = services.assert_attachable(session, added) if added else []
    keep = [s for s in incident.services if s.id in set(wanted)]
    incident.services = keep + new_svcs
    _bump(incident)
    session.flush()
    bus.publish(
        session,
        IncidentServicesChanged(
            incident_id=incident.id, actor_id=actor.id, added=added, removed=removed
        ),
    )
    return incident


def update_details(
    session: Session,
    actor: User,
    incident_id: int,
    version: int,
    title: str | None,
    description: str | None,
) -> Incident:
    incident = _lock_for_command(session, incident_id, actor, version)
    changes = []
    if title is not None and title != incident.title:
        changes.append(("title", incident.title, title))
        incident.title = title
    if description is not None and description != incident.description:
        changes.append(("description", incident.description, description))
        incident.description = description
    if not changes:
        return incident
    _bump(incident)
    session.flush()
    for name, old, new in changes:
        bus.publish(
            session,
            IncidentUpdated(
                incident_id=incident.id, actor_id=actor.id, field_name=name, old=old, new=new
            ),
        )
    return incident


def acknowledge(session: Session, actor: User, incident_id: int) -> Incident:
    incident = get_incident(session, incident_id, lock=True)
    if actor.role != UserRole.ADMIN and not participants.is_active_participant(
        session, incident_id, actor.id
    ):
        raise Forbidden("Only participants can acknowledge", code="NOT_A_PARTICIPANT")
    if incident.acknowledged_at is not None:  # idempotent (INC-TC-35)
        return incident
    incident.acknowledged_at = utcnow()
    session.flush()
    bus.publish(session, IncidentAcknowledged(incident_id=incident.id, actor_id=actor.id))
    return incident


# ---------------------------------------------------------------------------
# Queries
# ---------------------------------------------------------------------------
_KEY_RE = re.compile(r"^\s*INC-(\d+)\s*$", re.IGNORECASE)


def list_query(
    statuses: list[IncidentStatus] | None = None,
    severities: list[Severity] | None = None,
    service_id: int | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    q: str | None = None,
) -> Select[Any]:
    if date_from and date_to and date_from > date_to:
        raise ValidationFailed("'from' must not be after 'to'", code="INVALID_DATE_RANGE")
    stmt = select(Incident).order_by(Incident.declared_at.desc(), Incident.id.desc())
    if statuses:
        stmt = stmt.where(Incident.status.in_(statuses))
    if severities:
        stmt = stmt.where(Incident.severity.in_(severities))
    if service_id is not None:
        stmt = stmt.where(
            Incident.id.in_(
                select(incident_services.c.incident_id).where(
                    incident_services.c.service_id == service_id
                )
            )
        )
    if date_from:
        stmt = stmt.where(Incident.declared_at >= date_from)
    if date_to:
        stmt = stmt.where(Incident.declared_at <= date_to)
    if q and q.strip():
        m = _KEY_RE.match(q)
        if m:
            stmt = stmt.where(Incident.id == int(m.group(1)))
        else:
            like = f"%{q.strip().lower()}%"
            stmt = stmt.where(or_(func.lower(Incident.title).like(like)))
    return stmt


def list_incidents(
    session: Session, params: PageParams, **filters: Any
) -> tuple[list[Incident], int]:
    return paginate(session, list_query(**filters), params)
