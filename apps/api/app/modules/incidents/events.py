"""Domain events published by the incidents module (incidents spec §6)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, ClassVar

from app.core.events import IncidentEvent


@dataclass(kw_only=True)
class IncidentDeclared(IncidentEvent):
    timeline_type: ClassVar[str] = "INCIDENT_DECLARED"
    title: str
    severity: str
    service_ids: list[int]

    def payload(self) -> dict[str, Any]:
        return {"title": self.title, "severity": self.severity, "service_ids": self.service_ids}


@dataclass(kw_only=True)
class IncidentStatusChanged(IncidentEvent):
    timeline_type: ClassVar[str] = "STATUS_CHANGED"
    from_status: str
    to_status: str
    override: bool = False
    reason: str | None = None

    def payload(self) -> dict[str, Any]:
        p: dict[str, Any] = {"from": self.from_status, "to": self.to_status}
        if self.override:
            p["override"] = True
            p["reason"] = self.reason
        return p


@dataclass(kw_only=True)
class IncidentResolved(IncidentStatusChanged):
    pass


@dataclass(kw_only=True)
class IncidentReopened(IncidentStatusChanged):
    timeline_type: ClassVar[str] = "INCIDENT_REOPENED"


@dataclass(kw_only=True)
class IncidentSeverityChanged(IncidentEvent):
    timeline_type: ClassVar[str] = "SEVERITY_CHANGED"
    from_severity: str
    to_severity: str

    def payload(self) -> dict[str, Any]:
        return {"from": self.from_severity, "to": self.to_severity}


@dataclass(kw_only=True)
class IncidentServicesChanged(IncidentEvent):
    timeline_type: ClassVar[str] = "SERVICES_CHANGED"
    added: list[int] = field(default_factory=list)
    removed: list[int] = field(default_factory=list)

    def payload(self) -> dict[str, Any]:
        return {"added": self.added, "removed": self.removed}


@dataclass(kw_only=True)
class IncidentUpdated(IncidentEvent):
    """A title or description edit. Title changes are public; description changes are internal."""

    timeline_type: ClassVar[str] = "INCIDENT_EDITED"
    field_name: str
    old: str
    new: str

    def payload(self) -> dict[str, Any]:
        return {"field": self.field_name, "from": self.old, "to": self.new}

    def is_public(self) -> bool:
        return self.field_name == "title"


@dataclass(kw_only=True)
class IncidentAcknowledged(IncidentEvent):
    timeline_type: ClassVar[str] = "INCIDENT_ACKNOWLEDGED"
