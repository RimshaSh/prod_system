"""Builds IncidentOut, including the computed fields (INC-R10, INC-R11, USR-R4)."""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import utcnow
from app.modules.incidents.models import Incident, IncidentStatus, Severity
from app.modules.incidents.schemas import IncidentOut
from app.modules.participants.models import IncidentRole, Participant
from app.modules.services.schemas import ServiceRef
from app.modules.users.models import User
from app.modules.users.schemas import UserBrief


def is_stale(incident: Incident, now: datetime | None = None) -> bool:
    """INC-R10: open SEV1/SEV2 incident with no update for more than the threshold (strictly)."""
    if incident.status == IncidentStatus.RESOLVED:
        return False
    if incident.severity not in (Severity.SEV1, Severity.SEV2):
        return False
    threshold = timedelta(minutes=get_settings().STALE_UPDATE_MINUTES_SEV12)
    return (now or utcnow()) - incident.last_update_at > threshold


def _seconds(start: datetime | None, end: datetime | None) -> int | None:
    if start is None or end is None:
        return None
    return int((end - start).total_seconds())


def commanders(session: Session, incident_ids: list[int]) -> dict[int, User]:
    """incident_id -> active IC user, fetched in one query."""
    if not incident_ids:
        return {}
    rows = session.execute(
        select(Participant.incident_id, User)
        .join(User, User.id == Participant.user_id)
        .where(
            Participant.incident_id.in_(incident_ids),
            Participant.role == IncidentRole.IC,
            Participant.left_at.is_(None),
        )
    )
    return {iid: user for iid, user in rows}


def build(session: Session, incidents: list[Incident]) -> list[IncidentOut]:
    ics = commanders(session, [i.id for i in incidents])
    now = utcnow()
    out = []
    for i in incidents:
        ic = ics.get(i.id)
        out.append(
            IncidentOut(
                id=i.id,
                key=i.key,
                title=i.title,
                description=i.description,
                severity=i.severity,
                status=i.status,
                services=[ServiceRef.model_validate(s) for s in i.services],
                declared_by=UserBrief.model_validate(i.declared_by),
                commander=UserBrief.model_validate(ic) if ic else None,
                declared_at=i.declared_at,
                acknowledged_at=i.acknowledged_at,
                resolved_at=i.resolved_at,
                last_update_at=i.last_update_at,
                version=i.version,
                ic_unavailable=ic is None or not ic.is_active,
                stale_update=is_stale(i, now),
                tta_seconds=_seconds(i.declared_at, i.acknowledged_at),
                ttr_seconds=_seconds(i.declared_at, i.resolved_at),
            )
        )
    return out


def build_one(session: Session, incident: Incident) -> IncidentOut:
    return build(session, [incident])[0]
