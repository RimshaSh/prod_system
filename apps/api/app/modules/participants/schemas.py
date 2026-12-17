from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.modules.participants.models import IncidentRole
from app.modules.users.schemas import UserBrief


class ParticipantOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user: UserBrief
    role: IncidentRole
    joined_at: datetime
    left_at: datetime | None


class AddParticipantIn(BaseModel):
    user_id: int
    role: IncidentRole = IncidentRole.RESPONDER


class ChangeRoleIn(BaseModel):
    role: IncidentRole


class CommanderIn(BaseModel):
    user_id: int
