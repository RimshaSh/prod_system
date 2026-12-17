"""Append-only incident timeline (timeline spec)."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.db import utcnow
from app.core.errors import BusinessRuleViolation, Forbidden, NotFound
from app.core.events import IncidentEvent, Phase, bus
from app.modules.incidents.lookup import get_incident
from app.modules.incidents.models import Incident
from app.modules.participants import service as participants
from app.modules.timeline.events import NoteAdded, NoteDeleted, TimelineEntryRecorded
from app.modules.timeline.models import TimelineEntry
from app.modules.users.models import User, UserRole

DELETED_PLACEHOLDER = "[deleted]"


def _next_seq(session: Session, incident_id: int) -> int:
    """Gapless per-incident seq. The atomic UPDATE ... RETURNING takes the incident row lock,
    so concurrent writers are serialised and can never get the same number (TL-TC-04)."""
    return session.execute(
        update(Incident)
        .where(Incident.id == incident_id)
        .values(timeline_seq=Incident.timeline_seq + 1)
        .returning(Incident.timeline_seq)
        .execution_options(synchronize_session=False)
    ).scalar_one()


def serialize(entry: TimelineEntry) -> dict[str, Any]:
    payload = dict(entry.payload or {})
    if entry.is_deleted and "message" in payload:
        payload["message"] = DELETED_PLACEHOLDER
    return {
        "id": entry.id,
        "incident_id": entry.incident_id,
        "seq": entry.seq,
        "type": entry.type,
        "actor": (
            {"id": entry.actor.id, "name": entry.actor.name, "is_active": entry.actor.is_active}
            if entry.actor
            else None
        ),
        "payload": payload,
        "is_public": entry.is_public,
        "is_deleted": entry.is_deleted,
        "created_at": entry.created_at.isoformat(),
    }


def record(
    session: Session,
    incident_id: int,
    type_: str,
    actor_id: int | None,
    payload: dict[str, Any],
    is_public: bool,
) -> TimelineEntry:
    entry = TimelineEntry(
        incident_id=incident_id,
        seq=_next_seq(session, incident_id),
        type=type_,
        actor_id=actor_id,
        payload=payload,
        is_public=is_public,
        created_at=utcnow(),
    )
    session.add(entry)
    session.flush()
    session.refresh(entry, ["actor"])
    bus.publish(
        session,
        TimelineEntryRecorded(
            incident_id=incident_id, actor_id=actor_id, entry=serialize(entry), is_public=is_public
        ),
    )
    return entry


def _on_incident_event(session: Session, event: IncidentEvent) -> None:
    """IN_TX subscriber: every incident event becomes a timeline entry (TL-R1)."""
    record(
        session,
        event.incident_id,
        event.timeline_type,
        event.actor_id,
        event.payload(),
        event.is_public(),
    )


_registered = False


def register_subscribers() -> None:
    global _registered
    if _registered:
        return
    bus.subscribe(IncidentEvent, _on_incident_event, Phase.IN_TX)
    _registered = True


# ---------------------------------------------------------------------------
# Queries and notes
# ---------------------------------------------------------------------------
def list_entries(
    session: Session, incident_id: int, viewer: User, after_seq: int = 0, limit: int = 200
) -> list[TimelineEntry]:
    get_incident(session, incident_id)
    stmt = (
        select(TimelineEntry)
        .where(TimelineEntry.incident_id == incident_id, TimelineEntry.seq > after_seq)
        .order_by(TimelineEntry.seq)
        .limit(limit)
    )
    if viewer.role == UserRole.VIEWER:
        stmt = stmt.where(TimelineEntry.is_public.is_(True))
    return list(session.scalars(stmt))


def list_for_postmortem(session: Session, incident_id: int) -> list[TimelineEntry]:
    """All entries except deleted notes and their deletion markers."""
    stmt = (
        select(TimelineEntry)
        .where(
            TimelineEntry.incident_id == incident_id,
            TimelineEntry.is_deleted.is_(False),
            TimelineEntry.type != "NOTE_DELETED",
        )
        .order_by(TimelineEntry.seq)
    )
    return list(session.scalars(stmt))


def add_note(session: Session, incident_id: int, actor: User, message: str) -> TimelineEntry:
    get_incident(session, incident_id)
    if actor.role != UserRole.ADMIN and not participants.is_active_participant(
        session, incident_id, actor.id
    ):
        raise Forbidden("Only participants can add notes", code="NOT_A_PARTICIPANT")
    bus.publish(session, NoteAdded(incident_id=incident_id, actor_id=actor.id, message=message))
    return session.scalars(
        select(TimelineEntry)
        .where(TimelineEntry.incident_id == incident_id)
        .order_by(TimelineEntry.seq.desc())
        .limit(1)
    ).one()


def delete_note(session: Session, incident_id: int, entry_id: int, actor: User) -> TimelineEntry:
    get_incident(session, incident_id)
    entry = session.scalars(
        select(TimelineEntry)
        .where(TimelineEntry.id == entry_id, TimelineEntry.incident_id == incident_id)
        .with_for_update(of=TimelineEntry)
    ).first()
    if entry is None or (entry.type == "NOTE" and entry.is_deleted):
        raise NotFound("Note not found", code="NOTE_NOT_FOUND")
    if entry.type != "NOTE":
        raise BusinessRuleViolation("Only notes can be deleted", code="NOT_A_NOTE")
    if entry.actor_id != actor.id:  # TL-R3: author only, not even admins
        raise Forbidden("Only the author can delete a note", code="NOT_NOTE_AUTHOR")
    entry.is_deleted = True
    entry.deleted_by_id = actor.id
    entry.deleted_at = utcnow()
    session.flush()
    bus.publish(
        session, NoteDeleted(incident_id=incident_id, actor_id=actor.id, deleted_seq=entry.seq)
    )
    return entry
