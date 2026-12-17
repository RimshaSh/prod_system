from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Index, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base, utcnow
from app.modules.users.models import User


class IncidentRole(str, enum.Enum):
    IC = "IC"
    COMMS_LEAD = "COMMS_LEAD"
    RESPONDER = "RESPONDER"


class Participant(Base):
    __tablename__ = "participants"
    __table_args__ = (
        # one active membership per user per incident
        Index(
            "uq_participants_active_user",
            "incident_id",
            "user_id",
            unique=True,
            postgresql_where=text("left_at IS NULL"),
        ),
        # PAR-R1: at most one active IC per incident (enforced by the database)
        Index(
            "uq_participants_one_ic",
            "incident_id",
            unique=True,
            postgresql_where=text("role = 'IC' AND left_at IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[int] = mapped_column(
        ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    role: Mapped[IncidentRole] = mapped_column(
        Enum(IncidentRole, name="incident_role"), nullable=False
    )
    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    left_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    user: Mapped[User] = relationship(lazy="joined")
