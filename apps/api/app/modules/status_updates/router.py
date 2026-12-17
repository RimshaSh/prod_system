from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user, require_responder
from app.core.pagination import Page, PageParams, page_params
from app.modules.incidents.models import IncidentStatus
from app.modules.status_updates import service
from app.modules.status_updates.models import StatusUpdate, Visibility
from app.modules.users.models import User
from app.modules.users.schemas import UserBrief

router = APIRouter(prefix="/api/v1/incidents/{incident_id}/updates", tags=["status-updates"])


class UpdateIn(BaseModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)]
    visibility: Visibility = Visibility.INTERNAL


class UpdateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    incident_id: int
    author: UserBrief
    message: str
    status_at_post: IncidentStatus
    visibility: Visibility
    created_at: datetime


@router.get("", response_model=Page[UpdateOut])
def list_updates(
    incident_id: int,
    params: PageParams = Depends(page_params),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Page[UpdateOut]:
    items, total = service.list_updates(db, incident_id, user, params)
    return Page[UpdateOut](
        items=[UpdateOut.model_validate(i) for i in items],
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


@router.post("", response_model=UpdateOut, status_code=status.HTTP_201_CREATED)
def post_update(
    incident_id: int,
    body: UpdateIn,
    actor: User = Depends(require_responder),
    db: Session = Depends(get_db),
) -> StatusUpdate:
    upd = service.post(db, incident_id, actor, body.message, body.visibility)
    db.commit()
    return upd
