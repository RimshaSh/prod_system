from __future__ import annotations

import enum

from sqlalchemy import Boolean, Enum, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, TimestampMixin


class UserRole(str, enum.Enum):
    ADMIN = "ADMIN"
    RESPONDER = "RESPONDER"
    VIEWER = "VIEWER"


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False)  # stored lowercase
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(200), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, name="user_role"), nullable=False, default=UserRole.RESPONDER
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    @property
    def can_take_incident_roles(self) -> bool:
        return self.is_active and self.role in (UserRole.ADMIN, UserRole.RESPONDER)


class Team(Base, TimestampMixin):
    __tablename__ = "teams"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)


Index("uq_teams_name_lower", func.lower(Team.name), unique=True)
