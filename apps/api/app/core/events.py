"""In-process domain event bus (core spec §2.3).

- ``IN_TX`` handlers run synchronously inside the publisher's DB transaction (same session).
  If one raises, the exception propagates and the whole unit of work rolls back.
- ``AFTER_COMMIT`` handlers are queued on the session and run only after a successful
  commit. A rollback discards them, and their failures are logged and never re-raised.

Handlers are matched by ``isinstance``, so subscribing to a base class receives every subclass.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, ClassVar, TypeVar

from sqlalchemy.orm import Session

from app.core.db import on_after_commit, utcnow


@dataclass(kw_only=True)
class DomainEvent:
    incident_id: int | None = None
    actor_id: int | None = None
    occurred_at: datetime = field(default_factory=utcnow)


@dataclass(kw_only=True)
class IncidentEvent(DomainEvent):
    """An event about one incident. The timeline module records every IncidentEvent.

    Subclasses set ``timeline_type``, can override ``payload()``, and set ``public``
    (or override ``is_public()``) to control what Viewers can see.
    """

    incident_id: int
    timeline_type: ClassVar[str] = "EVENT"
    public: ClassVar[bool] = True

    def payload(self) -> dict[str, Any]:
        return {}

    def is_public(self) -> bool:
        return self.public


class Phase(Enum):
    IN_TX = "in_tx"
    AFTER_COMMIT = "after_commit"


E = TypeVar("E", bound=DomainEvent)
Handler = Callable[[Session, Any], None]


class EventBus:
    def __init__(self) -> None:
        self._subs: list[tuple[type[DomainEvent], Phase, Handler]] = []

    def subscribe(
        self, event_type: type[E], handler: Callable[[Session, E], None], phase: Phase = Phase.IN_TX
    ) -> None:
        self._subs.append((event_type, phase, handler))

    def unsubscribe(self, handler: Handler) -> None:
        self._subs = [s for s in self._subs if s[2] is not handler]

    def publish(self, session: Session, event: DomainEvent) -> None:
        for event_type, phase, handler in list(self._subs):
            if not isinstance(event, event_type):
                continue
            if phase is Phase.IN_TX:
                handler(session, event)
            else:
                on_after_commit(session, _bind(handler, session, event))


def _bind(handler: Handler, session: Session, event: DomainEvent) -> Callable[[], None]:
    def run() -> None:
        handler(session, event)

    return run


bus = EventBus()
