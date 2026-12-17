from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user, require_responder
from app.core.pagination import Page, PageParams, page_params
from app.modules.incidents import presenter, service
from app.modules.incidents.lookup import get_incident
from app.modules.incidents.models import IncidentStatus, Severity
from app.modules.incidents.schemas import (
    DeclareIn,
    IncidentOut,
    IncidentPatch,
    ServicesChangeIn,
    SeverityChangeIn,
    StatusChangeIn,
)
from app.modules.users.models import User

router = APIRouter(prefix="/api/v1/incidents", tags=["incidents"])


@router.post("", response_model=IncidentOut, status_code=status.HTTP_201_CREATED)
def declare(
    body: DeclareIn, actor: User = Depends(require_responder), db: Session = Depends(get_db)
) -> IncidentOut:
    incident = service.declare(
        db, actor, body.title, body.description, body.severity, body.service_ids
    )
    db.commit()
    return presenter.build_one(db, incident)


@router.get("", response_model=Page[IncidentOut])
def list_incidents(
    status_: list[IncidentStatus] | None = Query(None, alias="status"),
    severity: list[Severity] | None = Query(None),
    service_id: int | None = None,
    date_from: datetime | None = Query(None, alias="from"),
    date_to: datetime | None = Query(None, alias="to"),
    q: str | None = Query(None, max_length=200),
    params: PageParams = Depends(page_params),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Page[IncidentOut]:
    items, total = service.list_incidents(
        db,
        params,
        statuses=status_,
        severities=severity,
        service_id=service_id,
        date_from=date_from,
        date_to=date_to,
        q=q,
    )
    return Page[IncidentOut](
        items=presenter.build(db, items),
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


@router.get("/{incident_id}", response_model=IncidentOut)
def get(
    incident_id: int, _: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> IncidentOut:
    return presenter.build_one(db, get_incident(db, incident_id))


@router.patch("/{incident_id}", response_model=IncidentOut)
def update_details(
    incident_id: int,
    body: IncidentPatch,
    actor: User = Depends(require_responder),
    db: Session = Depends(get_db),
) -> IncidentOut:
    incident = service.update_details(
        db, actor, incident_id, body.version, body.title, body.description
    )
    db.commit()
    return presenter.build_one(db, incident)


@router.patch("/{incident_id}/status", response_model=IncidentOut)
def change_status(
    incident_id: int,
    body: StatusChangeIn,
    actor: User = Depends(require_responder),
    db: Session = Depends(get_db),
) -> IncidentOut:
    incident = service.change_status(
        db,
        actor,
        incident_id,
        body.status,
        body.version,
        body.override_open_mitigations,
        body.reason or None,
    )
    db.commit()
    return presenter.build_one(db, incident)


@router.patch("/{incident_id}/severity", response_model=IncidentOut)
def change_severity(
    incident_id: int,
    body: SeverityChangeIn,
    actor: User = Depends(require_responder),
    db: Session = Depends(get_db),
) -> IncidentOut:
    incident = service.change_severity(db, actor, incident_id, body.severity, body.version)
    db.commit()
    return presenter.build_one(db, incident)


@router.put("/{incident_id}/services", response_model=IncidentOut)
def set_services(
    incident_id: int,
    body: ServicesChangeIn,
    actor: User = Depends(require_responder),
    db: Session = Depends(get_db),
) -> IncidentOut:
    incident = service.set_services(db, actor, incident_id, body.service_ids, body.version)
    db.commit()
    return presenter.build_one(db, incident)


@router.post("/{incident_id}/acknowledge", response_model=IncidentOut)
def acknowledge(
    incident_id: int, actor: User = Depends(require_responder), db: Session = Depends(get_db)
) -> IncidentOut:
    incident = service.acknowledge(db, actor, incident_id)
    db.commit()
    return presenter.build_one(db, incident)
