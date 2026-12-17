from __future__ import annotations

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.modules.services.models import Health

ServiceName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Tier = Annotated[int, Field(ge=1, le=3)]


class ServiceIn(BaseModel):
    name: ServiceName
    description: Annotated[str, StringConstraints(max_length=2000)] = ""
    team_id: int | None = None
    tier: Tier = 2


class ServicePatch(BaseModel):
    name: ServiceName | None = None
    description: Annotated[str, StringConstraints(max_length=2000)] | None = None
    team_id: int | None = None
    tier: Tier | None = None


class OpenIncidentRef(BaseModel):
    id: int
    key: str
    title: str
    severity: str


class ServiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str
    team_id: int | None
    tier: int
    is_archived: bool
    health: Health
    created_at: datetime


class ServiceDetailOut(ServiceOut):
    open_incidents: list[OpenIncidentRef]


class ServiceRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    tier: int
