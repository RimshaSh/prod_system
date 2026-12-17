from __future__ import annotations

import enum

from sqlalchemy import Enum, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base, TimestampMixin
from app.modules.incidents.models import IncidentStatus
from app.modules.users.models import User


class Visibility(str, enum.Enum):
    INTERNAL = "INTERNAL"
    PUBLIC = "PUBLIC"


class StatusUpdate(Base, TimestampMixin):
    __tablename__ = "status_updates"

    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[int] = mapped_column(
        ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    status_at_post: Mapped[IncidentStatus] = mapped_column(
        Enum(IncidentStatus, name="incident_status", create_type=False), nullable=False
    )
    visibility: Mapped[Visibility] = mapped_column(
        Enum(Visibility, name="update_visibility"), nullable=False
    )

    author: Mapped[User] = relationship(lazy="joined")
