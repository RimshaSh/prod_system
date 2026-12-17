"""Status updates: internal and public communication (status-updates spec)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, ClassVar

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.db import utcnow
from app.core.errors import Forbidden
from app.core.events import IncidentEvent, bus
from app.core.pagination import PageParams, paginate
from app.modules.incidents.lookup import get_incident
from app.modules.incidents.models import Incident
from app.modules.participants import service as participants
from app.modules.participants.models import IncidentRole
from app.modules.status_updates.models import StatusUpdate, Visibility
from app.modules.users.models import User, UserRole


@dataclass(kw_only=True)
class StatusUpdatePosted(IncidentEvent):
    timeline_type: ClassVar[str] = "STATUS_UPDATE_POSTED"
    update_id: int
    message: str
    visibility: str
    status: str

    def payload(self) -> dict[str, Any]:
        return {
            "update_id": self.update_id,
            "message": self.message,
            "visibility": self.visibility,
            "status": self.status,
        }

    def is_public(self) -> bool:
        return self.visibility == Visibility.PUBLIC.value


def can_post(session: Session, incident_id: int, user: User) -> bool:
    """UPD-R1: the active IC, an active COMMS_LEAD, or an ADMIN."""
    if user.role == UserRole.ADMIN:
        return True
    return participants.get_role(session, incident_id, user.id) in (
        IncidentRole.IC,
        IncidentRole.COMMS_LEAD,
    )


def post(
    session: Session, incident_id: int, actor: User, message: str, visibility: Visibility
) -> StatusUpdate:
    incident = get_incident(session, incident_id)
    if not can_post(session, incident_id, actor):
        raise Forbidden("Only the IC or a Comms Lead can post updates", code="NOT_ALLOWED_TO_POST")
    upd = StatusUpdate(
        incident_id=incident_id,
        author_id=actor.id,
        message=message,
        status_at_post=incident.status,
        visibility=visibility,
        created_at=utcnow(),
    )
    session.add(upd)
    session.flush()
    # UPD-R4: refresh last_update_at without bumping the version (avoids conflicts)
    session.execute(
        update(Incident)
        .where(Incident.id == incident_id)
        .values(last_update_at=upd.created_at)
        .execution_options(synchronize_session=False)
    )
    bus.publish(
        session,
        StatusUpdatePosted(
            incident_id=incident_id,
            actor_id=actor.id,
            update_id=upd.id,
            message=message,
            visibility=visibility.value,
            status=incident.status.value,
        ),
    )
    return upd


def list_updates(
    session: Session, incident_id: int, viewer: User, params: PageParams
) -> tuple[list[StatusUpdate], int]:
    get_incident(session, incident_id)
    stmt = (
        select(StatusUpdate)
        .where(StatusUpdate.incident_id == incident_id)
        .order_by(StatusUpdate.created_at.desc(), StatusUpdate.id.desc())
    )
    if viewer.role == UserRole.VIEWER:
        stmt = stmt.where(StatusUpdate.visibility == Visibility.PUBLIC)
    return paginate(session, stmt, params)
