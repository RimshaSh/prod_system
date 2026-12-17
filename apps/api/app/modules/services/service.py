"""Service catalog and health calculation (services spec)."""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import BusinessRuleViolation, Conflict, NotFound, ValidationFailed
from app.modules.incidents.models import Incident, IncidentStatus, Severity, incident_services
from app.modules.services.models import HEALTH_RANK, Health, Service
from app.modules.users.models import Team

SEVERITY_HEALTH = {
    Severity.SEV1: Health.MAJOR_OUTAGE,
    Severity.SEV2: Health.PARTIAL_OUTAGE,
    Severity.SEV3: Health.DEGRADED,
    Severity.SEV4: Health.DEGRADED,
}


def compute_health(severities: Iterable[Severity]) -> Health:
    """FR-2.3: the worst severity among open incidents decides the health."""
    worst = Health.OPERATIONAL
    for sev in severities:
        h = SEVERITY_HEALTH[sev]
        if HEALTH_RANK[h] > HEALTH_RANK[worst]:
            worst = h
    return worst


def _worst_severity_by_service(session: Session, service_ids: list[int] | None = None):  # type: ignore[no-untyped-def]
    """One aggregate query: service_id -> worst (min) open severity."""
    stmt = (
        select(incident_services.c.service_id, func.min(Incident.severity))
        .join(Incident, Incident.id == incident_services.c.incident_id)
        .where(Incident.status != IncidentStatus.RESOLVED)
        .group_by(incident_services.c.service_id)
    )
    if service_ids is not None:
        stmt = stmt.where(incident_services.c.service_id.in_(service_ids))
    return {sid: sev for sid, sev in session.execute(stmt)}


def health_map(session: Session, service_ids: list[int] | None = None) -> dict[int, Health]:
    worst = _worst_severity_by_service(session, service_ids)
    return {sid: SEVERITY_HEALTH[sev] for sid, sev in worst.items()}


def list_services(
    session: Session, include_archived: bool = False, q: str | None = None
) -> list[tuple[Service, Health]]:
    stmt = select(Service).order_by(Service.name)
    if not include_archived:
        stmt = stmt.where(Service.is_archived.is_(False))
    if q:
        stmt = stmt.where(func.lower(Service.name).like(f"%{q.strip().lower()}%"))
    services = list(session.scalars(stmt))
    health = health_map(session)
    return [(s, health.get(s.id, Health.OPERATIONAL)) for s in services]


def get_service(session: Session, service_id: int) -> Service:
    svc = session.get(Service, service_id)
    if svc is None:
        raise NotFound("Service not found")
    return svc


def open_incidents_for(session: Session, service_id: int) -> list[Incident]:
    stmt = (
        select(Incident)
        .join(incident_services, incident_services.c.incident_id == Incident.id)
        .where(
            incident_services.c.service_id == service_id,
            Incident.status != IncidentStatus.RESOLVED,
        )
        .order_by(Incident.severity, Incident.declared_at)
    )
    return list(session.scalars(stmt))


def _assert_name_free(session: Session, name: str, exclude_id: int | None = None) -> None:
    stmt = select(Service.id).where(
        func.lower(Service.name) == name.lower(), Service.is_archived.is_(False)
    )
    if exclude_id is not None:
        stmt = stmt.where(Service.id != exclude_id)
    if session.scalar(stmt) is not None:
        raise Conflict("A service with this name already exists", code="SERVICE_NAME_TAKEN")


def _assert_team(session: Session, team_id: int | None) -> None:
    if team_id is not None and session.get(Team, team_id) is None:
        raise ValidationFailed("Team does not exist", code="TEAM_NOT_FOUND")


def _flush(session: Session) -> None:
    try:
        session.flush()
    except IntegrityError as e:  # concurrent create with the same name
        raise Conflict("A service with this name already exists", code="SERVICE_NAME_TAKEN") from e


def create_service(
    session: Session, name: str, description: str, team_id: int | None, tier: int
) -> Service:
    _assert_name_free(session, name)
    _assert_team(session, team_id)
    svc = Service(name=name, description=description, team_id=team_id, tier=tier)
    session.add(svc)
    _flush(session)
    return svc


def update_service(session: Session, service_id: int, changes: dict[str, object]) -> Service:
    svc = get_service(session, service_id)
    if "name" in changes and changes["name"] is not None:
        if not svc.is_archived:
            _assert_name_free(session, str(changes["name"]), exclude_id=svc.id)
        svc.name = str(changes["name"])
    if "team_id" in changes:
        team_id = changes["team_id"]
        _assert_team(session, team_id)  # type: ignore[arg-type]
        svc.team_id = team_id  # type: ignore[assignment]
    if changes.get("description") is not None:
        svc.description = str(changes["description"])
    if changes.get("tier") is not None:
        svc.tier = int(changes["tier"])  # type: ignore[call-overload]
    _flush(session)
    return svc


def archive_service(session: Session, service_id: int) -> Service:
    svc = get_service(session, service_id)
    if svc.is_archived:
        return svc
    if open_incidents_for(session, svc.id):
        raise BusinessRuleViolation(
            "Service has open incidents", code="SERVICE_HAS_OPEN_INCIDENTS"
        )
    svc.is_archived = True
    session.flush()
    return svc


def unarchive_service(session: Session, service_id: int) -> Service:
    svc = get_service(session, service_id)
    if not svc.is_archived:
        return svc
    _assert_name_free(session, svc.name, exclude_id=svc.id)
    svc.is_archived = False
    _flush(session)
    return svc


def assert_attachable(session: Session, service_ids: Iterable[int]) -> list[Service]:
    """SVC-R3: every id must exist and must not be archived. Returns the services in input order."""
    ids = list(dict.fromkeys(service_ids))
    found = {s.id: s for s in session.scalars(select(Service).where(Service.id.in_(ids)))}
    missing = [i for i in ids if i not in found]
    if missing:
        raise ValidationFailed(
            "Unknown service(s)", code="SERVICE_NOT_FOUND", details={"service_ids": missing}
        )
    archived = [i for i in ids if found[i].is_archived]
    if archived:
        raise ValidationFailed(
            "Archived service(s) cannot be attached",
            code="SERVICE_ARCHIVED",
            details={"service_ids": archived},
        )
    return [found[i] for i in ids]
