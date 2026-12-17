from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user, require_admin
from app.modules.services import service
from app.modules.services.models import Health, Service
from app.modules.services.schemas import (
    OpenIncidentRef,
    ServiceDetailOut,
    ServiceIn,
    ServiceOut,
    ServicePatch,
)
from app.modules.users.models import User

router = APIRouter(prefix="/api/v1/services", tags=["services"])


def _out(svc: Service, health: Health) -> ServiceOut:
    return ServiceOut.model_validate({**_fields(svc), "health": health})


def _fields(svc: Service) -> dict[str, object]:
    return {
        "id": svc.id,
        "name": svc.name,
        "description": svc.description,
        "team_id": svc.team_id,
        "tier": svc.tier,
        "is_archived": svc.is_archived,
        "created_at": svc.created_at,
    }


def _detail(db: Session, svc: Service) -> ServiceDetailOut:
    incidents = service.open_incidents_for(db, svc.id)
    health = service.compute_health(i.severity for i in incidents)
    return ServiceDetailOut.model_validate(
        {
            **_fields(svc),
            "health": health,
            "open_incidents": [
                OpenIncidentRef(id=i.id, key=i.key, title=i.title, severity=i.severity.value)
                for i in incidents
            ],
        }
    )


@router.get("", response_model=list[ServiceOut])
def list_services(
    include_archived: bool = False,
    q: str | None = Query(None, max_length=100),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ServiceOut]:
    return [_out(s, h) for s, h in service.list_services(db, include_archived, q)]


@router.get("/{service_id}", response_model=ServiceDetailOut)
def get_service(
    service_id: int, _: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> ServiceDetailOut:
    return _detail(db, service.get_service(db, service_id))


@router.post("", response_model=ServiceDetailOut, status_code=status.HTTP_201_CREATED)
def create_service(
    body: ServiceIn, _: User = Depends(require_admin), db: Session = Depends(get_db)
) -> ServiceDetailOut:
    svc = service.create_service(db, body.name, body.description, body.team_id, body.tier)
    db.commit()
    return _detail(db, svc)


@router.patch("/{service_id}", response_model=ServiceDetailOut)
def update_service(
    service_id: int,
    body: ServicePatch,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ServiceDetailOut:
    svc = service.update_service(db, service_id, body.model_dump(exclude_unset=True))
    db.commit()
    return _detail(db, svc)


@router.post("/{service_id}/archive", response_model=ServiceDetailOut)
def archive_service(
    service_id: int, _: User = Depends(require_admin), db: Session = Depends(get_db)
) -> ServiceDetailOut:
    svc = service.archive_service(db, service_id)
    db.commit()
    return _detail(db, svc)


@router.post("/{service_id}/unarchive", response_model=ServiceDetailOut)
def unarchive_service(
    service_id: int, _: User = Depends(require_admin), db: Session = Depends(get_db)
) -> ServiceDetailOut:
    svc = service.unarchive_service(db, service_id)
    db.commit()
    return _detail(db, svc)
