"""Incident lookups that other modules can use without importing the incidents service."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFound
from app.modules.incidents.models import Incident


def get_incident(session: Session, incident_id: int, *, lock: bool = False) -> Incident:
    """Load an incident or raise 404. ``lock=True`` takes a row lock (SELECT ... FOR UPDATE),
    which serialises concurrent mutations of the same incident."""
    stmt = select(Incident).where(Incident.id == incident_id)
    if lock:
        stmt = stmt.with_for_update(of=Incident)
    incident = session.scalars(stmt).first()
    if incident is None:
        raise NotFound("Incident not found", code="INCIDENT_NOT_FOUND")
    if lock:
        session.refresh(incident)  # make sure in-memory state matches the locked row
    return incident
