from __future__ import annotations

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints, field_validator

from app.modules.incidents.models import IncidentStatus, Severity
from app.modules.services.schemas import ServiceRef
from app.modules.users.schemas import UserBrief

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Description = Annotated[str, StringConstraints(max_length=10_000)]


def _dedupe(ids: list[int]) -> list[int]:
    return list(dict.fromkeys(ids))


class DeclareIn(BaseModel):
    title: Title
    description: Description = ""
    severity: Severity
    service_ids: Annotated[list[int], Field(min_length=1, max_length=50)]

    _dedupe_services = field_validator("service_ids")(_dedupe)


class IncidentPatch(BaseModel):
    title: Title | None = None
    description: Description | None = None
    version: int


class StatusChangeIn(BaseModel):
    status: IncidentStatus
    version: int
    override_open_mitigations: bool = False
    reason: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None


class SeverityChangeIn(BaseModel):
    severity: Severity
    version: int


class ServicesChangeIn(BaseModel):
    service_ids: Annotated[list[int], Field(min_length=1, max_length=50)]
    version: int

    _dedupe_services = field_validator("service_ids")(_dedupe)


class IncidentOut(BaseModel):
    id: int
    key: str
    title: str
    description: str
    severity: Severity
    status: IncidentStatus
    services: list[ServiceRef]
    declared_by: UserBrief
    commander: UserBrief | None
    declared_at: datetime
    acknowledged_at: datetime | None
    resolved_at: datetime | None
    last_update_at: datetime
    version: int
    ic_unavailable: bool
    stale_update: bool
    tta_seconds: int | None
    ttr_seconds: int | None
