from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Response, status
from pydantic import BaseModel, StringConstraints
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user, require_responder
from app.modules.timeline import service
from app.modules.users.models import User
from app.modules.users.schemas import UserBrief

router = APIRouter(prefix="/api/v1/incidents/{incident_id}/timeline", tags=["timeline"])


class TimelineEntryOut(BaseModel):
    id: int
    incident_id: int
    seq: int
    type: str
    actor: UserBrief | None
    payload: dict[str, Any]
    is_public: bool
    is_deleted: bool
    created_at: datetime


class NoteIn(BaseModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


@router.get("", response_model=list[TimelineEntryOut])
def list_entries(
    incident_id: int,
    after_seq: int = Query(0, ge=0),
    limit: int = Query(200, ge=1, le=500),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    entries = service.list_entries(db, incident_id, user, after_seq, limit)
    return [service.serialize(e) for e in entries]


@router.post("/notes", response_model=TimelineEntryOut, status_code=status.HTTP_201_CREATED)
def add_note(
    incident_id: int,
    body: NoteIn,
    actor: User = Depends(require_responder),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    entry = service.add_note(db, incident_id, actor, body.message)
    db.commit()
    return service.serialize(entry)


@router.delete("/notes/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(
    incident_id: int,
    entry_id: int,
    actor: User = Depends(require_responder),
    db: Session = Depends(get_db),
) -> Response:
    service.delete_note(db, incident_id, entry_id, actor)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
