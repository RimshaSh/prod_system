from __future__ import annotations

from datetime import date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user, require_responder
from app.modules.action_items import service
from app.modules.action_items.models import ActionItem, ActionStatus, ActionType
from app.modules.users.models import User, UserRole
from app.modules.users.schemas import UserBrief

router = APIRouter(prefix="/api/v1", tags=["action-items"])

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Desc = Annotated[str, StringConstraints(max_length=5000)]


class ActionIn(BaseModel):
    title: Title
    description: Desc = ""
    type: ActionType
    assignee_id: int | None = None
    due_date: date | None = None


class ActionPatch(BaseModel):
    title: Title | None = None
    description: Desc | None = None
    type: ActionType | None = None
    assignee_id: int | None = None
    due_date: date | None = None


class StatusIn(BaseModel):
    status: ActionStatus


class ActionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    incident_id: int
    title: str
    description: str
    type: ActionType
    status: ActionStatus
    assignee: UserBrief | None
    due_date: date | None
    created_by_id: int
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None


@router.get("/incidents/{incident_id}/action-items", response_model=list[ActionOut])
def list_items(
    incident_id: int,
    type: ActionType | None = None,
    status_: ActionStatus | None = Query(None, alias="status"),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ActionItem]:
    return service.list_for_incident(db, incident_id, type, status_)


@router.post(
    "/incidents/{incident_id}/action-items",
    response_model=ActionOut,
    status_code=status.HTTP_201_CREATED,
)
def create_item(
    incident_id: int,
    body: ActionIn,
    actor: User = Depends(require_responder),
    db: Session = Depends(get_db),
) -> ActionItem:
    item = service.create(
        db,
        incident_id,
        actor,
        body.title,
        body.description,
        body.type,
        body.assignee_id,
        body.due_date,
    )
    db.commit()
    db.refresh(item)
    return item


@router.patch("/action-items/{item_id}", response_model=ActionOut)
def update_item(
    item_id: int,
    body: ActionPatch,
    actor: User = Depends(require_responder),
    db: Session = Depends(get_db),
) -> ActionItem:
    item = service.update(db, item_id, actor, body.model_dump(exclude_unset=True))
    db.commit()
    return item


@router.patch("/action-items/{item_id}/status", response_model=ActionOut)
def change_status(
    item_id: int,
    body: StatusIn,
    actor: User = Depends(require_responder),
    db: Session = Depends(get_db),
) -> ActionItem:
    item = service.change_status(db, item_id, actor, body.status)
    db.commit()
    return item


@router.get("/me/action-items", response_model=list[ActionOut])
def my_items(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[ActionItem]:
    if user.role == UserRole.VIEWER:
        return []
    return service.my_open_items(db, user)
