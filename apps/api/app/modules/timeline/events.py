from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, ClassVar

from app.core.events import DomainEvent, IncidentEvent


@dataclass(kw_only=True)
class NoteAdded(IncidentEvent):
    timeline_type: ClassVar[str] = "NOTE"
    public: ClassVar[bool] = False
    message: str

    def payload(self) -> dict[str, Any]:
        return {"message": self.message}


@dataclass(kw_only=True)
class NoteDeleted(IncidentEvent):
    timeline_type: ClassVar[str] = "NOTE_DELETED"
    public: ClassVar[bool] = False
    deleted_seq: int

    def payload(self) -> dict[str, Any]:
        return {"deleted_seq": self.deleted_seq}


@dataclass(kw_only=True)
class TimelineEntryRecorded(DomainEvent):
    """Published after a timeline entry is written. The realtime module broadcasts it after
    commit. ``entry`` is a JSON-ready snapshot (see timeline.service.serialize)."""

    entry: dict[str, Any] = field(default_factory=dict)
    is_public: bool = False
