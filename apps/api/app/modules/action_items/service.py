"""Action items: mitigation and follow-up work (action-items spec)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any, ClassVar

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import utcnow
from app.core.errors import BusinessRuleViolation, Forbidden, NotFound, ValidationFailed
from app.core.events import IncidentEvent, bus
from app.modules.action_items.models import OPEN_STATUSES, ActionItem, ActionStatus, ActionType
from app.modules.incidents.lookup import get_incident
from app.modules.incidents.models import Incident, IncidentStatus
from app.modules.participants import service as participants
from app.modules.users.models import User, UserRole

S = ActionStatus
ALLOWED: dict[ActionStatus, set[ActionStatus]] = {
    S.OPEN: {S.IN_PROGRESS, S.DONE, S.CANCELLED},
    S.IN_PROGRESS: {S.OPEN, S.DONE, S.CANCELLED},
    S.DONE: {S.OPEN},
    S.CANCELLED: {S.OPEN},
}


# --- events (internal, recorded on the timeline) -------------------------------
@dataclass(kw_only=True)
class _ActionEvent(IncidentEvent):
    public: ClassVar[bool] = False
    item_id: int
    title: str
    data: dict[str, Any] = field(default_factory=dict)

    def payload(self) -> dict[str, Any]:
        return {"item_id": self.item_id, "title": self.title, **self.data}


@dataclass(kw_only=True)
class ActionItemCreated(_ActionEvent):
    timeline_type: ClassVar[str] = "ACTION_ITEM_CREATED"


@dataclass(kw_only=True)
class ActionItemUpdated(_ActionEvent):
    timeline_type: ClassVar[str] = "ACTION_ITEM_UPDATED"


@dataclass(kw_only=True)
class ActionItemStatusChanged(_ActionEvent):
    timeline_type: ClassVar[str] = "ACTION_ITEM_STATUS_CHANGED"


@dataclass(kw_only=True)
class ActionItemAssigned(_ActionEvent):
    timeline_type: ClassVar[str] = "ACTION_ITEM_ASSIGNED"


# --- rules ---------------------------------------------------------------------
def validate_transition(frm: ActionStatus, to: ActionStatus) -> None:
    if frm == to:
        raise BusinessRuleViolation("Status unchanged", code="NO_OP_TRANSITION")
    if to not in ALLOWED[frm]:
        raise BusinessRuleViolation(f"Cannot go from {frm} to {to}", code="INVALID_TRANSITION")


def _eligible_assignee(session: Session, user_id: int) -> User:
    user = session.get(User, user_id)
    if user is None:
        raise ValidationFailed("Assignee not found", code="USER_NOT_FOUND")
    if not user.can_take_incident_roles:
        raise BusinessRuleViolation("Assignee cannot take incident work", code="USER_NOT_ELIGIBLE")
    return user


def _check_due(due: date | None) -> None:
    if due is not None and due < utcnow().date():
        raise ValidationFailed("Due date cannot be in the past", code="DUE_DATE_IN_PAST")


def _check_type_allowed(incident: Incident, type_: ActionType) -> None:
    if type_ == ActionType.MITIGATION and incident.status == IncidentStatus.RESOLVED:
        raise BusinessRuleViolation(
            "Mitigations cannot be added to a resolved incident", code="INCIDENT_RESOLVED"
        )


def get_item(session: Session, item_id: int) -> ActionItem:
    item = session.get(ActionItem, item_id)
    if item is None:
        raise NotFound("Action item not found")
    return item


def _publish(
    session: Session, cls: type[_ActionEvent], item: ActionItem, actor: User, **data: Any
) -> None:
    bus.publish(
        session,
        cls(
            incident_id=item.incident_id,
            actor_id=actor.id,
            item_id=item.id,
            title=item.title,
            data=data,
        ),
    )


# --- commands --------------------------------------------------------------------
def create(
    session: Session,
    incident_id: int,
    actor: User,
    title: str,
    description: str,
    type_: ActionType,
    assignee_id: int | None,
    due_date: date | None,
) -> ActionItem:
    incident = get_incident(session, incident_id, lock=True)
    if actor.role != UserRole.ADMIN and not participants.is_active_participant(
        session, incident_id, actor.id
    ):
        raise Forbidden("Only participants can create action items", code="NOT_A_PARTICIPANT")
    _check_type_allowed(incident, type_)
    _check_due(due_date)
    assignee = _eligible_assignee(session, assignee_id) if assignee_id else None
    if assignee:
        participants.ensure_participant(session, incident_id, assignee, actor.id)  # ACT-R3
    item = ActionItem(
        incident_id=incident_id,
        title=title,
        description=description,
        type=type_,
        assignee_id=assignee.id if assignee else None,
        due_date=due_date,
        created_by_id=actor.id,
    )
    session.add(item)
    session.flush()
    _publish(
        session, ActionItemCreated, item, actor, type=type_.value, assignee_id=item.assignee_id
    )
    return item


def _can_edit(session: Session, item: ActionItem, actor: User) -> bool:
    if actor.role == UserRole.ADMIN or actor.id in (item.created_by_id, item.assignee_id):
        return True
    return participants.is_commander(session, item.incident_id, actor)


def update(session: Session, item_id: int, actor: User, changes: dict[str, Any]) -> ActionItem:
    item = get_item(session, item_id)
    if not _can_edit(session, item, actor):
        raise Forbidden("Not allowed to edit this action item")
    incident = get_incident(session, item.incident_id, lock=True)
    if "type" in changes and changes["type"] and changes["type"] != item.type:
        _check_type_allowed(incident, changes["type"])
        item.type = changes["type"]
    if "due_date" in changes and changes["due_date"] != item.due_date:
        _check_due(changes["due_date"])
        item.due_date = changes["due_date"]
    for f in ("title", "description"):
        if changes.get(f) is not None:
            setattr(item, f, changes[f])
    if "assignee_id" in changes and changes["assignee_id"] != item.assignee_id:
        old = item.assignee_id
        new_id = changes["assignee_id"]
        if new_id is not None:
            user = _eligible_assignee(session, new_id)
            participants.ensure_participant(session, item.incident_id, user, actor.id)
        item.assignee_id = new_id
        session.flush()
        _publish(session, ActionItemAssigned, item, actor, **{"from": old, "to": new_id})
    session.flush()
    _publish(
        session,
        ActionItemUpdated,
        item,
        actor,
        fields=sorted(k for k in changes if k != "assignee_id"),
    )
    session.refresh(item, ["assignee"])
    return item


def change_status(session: Session, item_id: int, actor: User, to: ActionStatus) -> ActionItem:
    item = get_item(session, item_id)
    allowed = (
        actor.role == UserRole.ADMIN
        or actor.id == item.assignee_id
        or (item.assignee_id is None and actor.id == item.created_by_id)
        or participants.is_commander(session, item.incident_id, actor)
    )
    if not allowed:
        raise Forbidden("Not allowed to change this action item's status")
    frm = item.status
    validate_transition(frm, to)
    item.status = to
    item.completed_at = utcnow() if to == S.DONE else None
    session.flush()
    _publish(session, ActionItemStatusChanged, item, actor, **{"from": frm.value, "to": to.value})
    return item


# --- queries ---------------------------------------------------------------------
def list_for_incident(
    session: Session,
    incident_id: int,
    type_: ActionType | None = None,
    status: ActionStatus | None = None,
) -> list[ActionItem]:
    get_incident(session, incident_id)
    stmt = select(ActionItem).where(ActionItem.incident_id == incident_id)
    if type_:
        stmt = stmt.where(ActionItem.type == type_)
    if status:
        stmt = stmt.where(ActionItem.status == status)
    return list(session.scalars(stmt.order_by(ActionItem.created_at, ActionItem.id)))


def my_open_items(session: Session, user: User, limit: int | None = None) -> list[ActionItem]:
    stmt = (
        select(ActionItem)
        .join(Incident, Incident.id == ActionItem.incident_id)
        .where(ActionItem.assignee_id == user.id, ActionItem.status.in_(OPEN_STATUSES))
        .order_by(ActionItem.due_date.asc().nulls_last(), Incident.severity, ActionItem.id)
    )
    if limit:
        stmt = stmt.limit(limit)
    return list(session.scalars(stmt))


def open_mitigations(session: Session, incident_id: int) -> list[dict[str, Any]]:
    """Resolve guard (FR-6.4): open or in-progress mitigation items."""
    items = session.scalars(
        select(ActionItem).where(
            ActionItem.incident_id == incident_id,
            ActionItem.type == ActionType.MITIGATION,
            ActionItem.status.in_(OPEN_STATUSES),
        )
    )
    return [{"id": i.id, "title": i.title, "status": i.status.value} for i in items]
