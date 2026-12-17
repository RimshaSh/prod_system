from __future__ import annotations

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.modules.users.models import UserRole

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    name: str
    role: UserRole
    is_active: bool
    created_at: datetime


class UserBrief(BaseModel):
    """Compact user reference embedded in other resources."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    is_active: bool


class RoleChange(BaseModel):
    role: UserRole


class TeamIn(BaseModel):
    name: Name


class TeamOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    created_at: datetime
