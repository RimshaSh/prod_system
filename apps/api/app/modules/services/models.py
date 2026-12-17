from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, TimestampMixin, utcnow


class Health(str, enum.Enum):
    OPERATIONAL = "OPERATIONAL"
    DEGRADED = "DEGRADED"
    PARTIAL_OUTAGE = "PARTIAL_OUTAGE"
    MAJOR_OUTAGE = "MAJOR_OUTAGE"


HEALTH_RANK = {
    Health.OPERATIONAL: 0,
    Health.DEGRADED: 1,
    Health.PARTIAL_OUTAGE: 2,
    Health.MAJOR_OUTAGE: 3,
}


class Service(Base, TimestampMixin):
    __tablename__ = "services"
    __table_args__ = (CheckConstraint("tier BETWEEN 1 AND 3", name="ck_services_tier"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    team_id: Mapped[int | None] = mapped_column(ForeignKey("teams.id", ondelete="SET NULL"))
    tier: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    is_archived: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )


# SVC-R1: unique (case-insensitive) among non-archived services
Index(
    "uq_services_name_active",
    func.lower(Service.name),
    unique=True,
    postgresql_where=Service.is_archived.is_(False),
)
