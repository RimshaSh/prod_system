from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user, require_responder
from app.modules.participants import service
from app.modules.participants.models import Participant
from app.modules.participants.schemas import (
    AddParticipantIn,
    ChangeRoleIn,
    CommanderIn,
    ParticipantOut,
)
from app.modules.users.models import User

router = APIRouter(prefix="/api/v1/incidents/{incident_id}", tags=["participants"])


@router.get("/participants", response_model=list[ParticipantOut])
def list_participants(
    incident_id: int,
    include_left: bool = False,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Participant]:
    return service.list_participants(db, incident_id, include_left)


@router.post("/participants/join", response_model=ParticipantOut)
def join(
    incident_id: int, actor: User = Depends(require_responder), db: Session = Depends(get_db)
) -> Participant:
    p = service.join(db, incident_id, actor)
    db.commit()
    return p


@router.post("/participants/leave", response_model=ParticipantOut)
def leave(
    incident_id: int, actor: User = Depends(require_responder), db: Session = Depends(get_db)
) -> Participant:
    p = service.leave(db, incident_id, actor)
    db.commit()
    return p


@router.post("/participants", response_model=ParticipantOut)
def add_participant(
    incident_id: int,
    body: AddParticipantIn,
    actor: User = Depends(require_responder),
    db: Session = Depends(get_db),
) -> Participant:
    p = service.add_participant(db, incident_id, actor, body.user_id, body.role)
    db.commit()
    return p


@router.patch("/participants/{user_id}", response_model=ParticipantOut)
def change_role(
    incident_id: int,
    user_id: int,
    body: ChangeRoleIn,
    actor: User = Depends(require_responder),
    db: Session = Depends(get_db),
) -> Participant:
    p = service.change_role(db, incident_id, actor, user_id, body.role)
    db.commit()
    return p


@router.delete("/participants/{user_id}", response_model=ParticipantOut)
def remove(
    incident_id: int,
    user_id: int,
    actor: User = Depends(require_responder),
    db: Session = Depends(get_db),
) -> Participant:
    p = service.remove(db, incident_id, actor, user_id)
    db.commit()
    return p


@router.post("/commander", response_model=ParticipantOut)
def hand_over(
    incident_id: int,
    body: CommanderIn,
    actor: User = Depends(require_responder),
    db: Session = Depends(get_db),
) -> Participant:
    p = service.hand_over(db, incident_id, actor, body.user_id)
    db.commit()
    return p
