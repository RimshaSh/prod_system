from __future__ import annotations

from dataclasses import dataclass
from typing import Any, ClassVar

from app.core.events import IncidentEvent


@dataclass(kw_only=True)
class ParticipantJoined(IncidentEvent):
    timeline_type: ClassVar[str] = "PARTICIPANT_JOINED"
    user_id: int
    user_name: str
    role: str

    def payload(self) -> dict[str, Any]:
        return {"user_id": self.user_id, "user_name": self.user_name, "role": self.role}


@dataclass(kw_only=True)
class ParticipantLeft(IncidentEvent):
    timeline_type: ClassVar[str] = "PARTICIPANT_LEFT"
    user_id: int
    user_name: str
    removed: bool = False

    def payload(self) -> dict[str, Any]:
        return {"user_id": self.user_id, "user_name": self.user_name, "removed": self.removed}


@dataclass(kw_only=True)
class ParticipantRoleChanged(IncidentEvent):
    timeline_type: ClassVar[str] = "PARTICIPANT_ROLE_CHANGED"
    user_id: int
    user_name: str
    from_role: str
    to_role: str

    def payload(self) -> dict[str, Any]:
        return {
            "user_id": self.user_id,
            "user_name": self.user_name,
            "from": self.from_role,
            "to": self.to_role,
        }


@dataclass(kw_only=True)
class CommanderChanged(IncidentEvent):
    timeline_type: ClassVar[str] = "COMMANDER_CHANGED"
    from_user_id: int | None
    to_user_id: int
    to_user_name: str

    def payload(self) -> dict[str, Any]:
        return {
            "from_user_id": self.from_user_id,
            "to_user_id": self.to_user_id,
            "to_user_name": self.to_user_name,
        }
