"""Database engine, session handling and after-commit callbacks (core spec §2.2, §2.3).

Unit of work: request handlers call ``session.commit()`` explicitly once the mutation is done.
``get_db`` rolls back anything left uncommitted and always closes the session.

After-commit callbacks (``on_after_commit``) are queued on the session and run only after a
successful commit, through SQLAlchemy session events. A rollback discards them.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterator
from datetime import UTC, datetime

from sqlalchemy import DateTime, Engine, create_engine, event, func
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from app.core.config import get_settings

log = logging.getLogger(__name__)

_AFTER_COMMIT_KEY = "after_commit_callbacks"


def utcnow() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), default=utcnow, nullable=False
    )


_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def get_engine() -> Engine:
    global _engine, _session_factory
    if _engine is None:
        _engine = create_engine(get_settings().DATABASE_URL, pool_pre_ping=True, future=True)
        _session_factory = sessionmaker(bind=_engine, expire_on_commit=False, autoflush=True)
    return _engine


def SessionLocal() -> Session:  # noqa: N802 - conventional name
    get_engine()
    assert _session_factory is not None
    return _session_factory()


def get_db() -> Iterator[Session]:
    """FastAPI dependency: one session per request."""
    session = SessionLocal()
    try:
        yield session
    finally:
        if session.in_transaction():
            session.rollback()
        session.close()


# ---------------------------------------------------------------------------
# After-commit callbacks
# ---------------------------------------------------------------------------
def on_after_commit(session: Session, callback: Callable[[], None]) -> None:
    """Queue ``callback`` to run after the session's current transaction commits."""
    session.info.setdefault(_AFTER_COMMIT_KEY, []).append(callback)


@event.listens_for(Session, "after_commit")
def _run_after_commit(session: Session) -> None:
    callbacks: list[Callable[[], None]] = session.info.pop(_AFTER_COMMIT_KEY, [])
    for cb in callbacks:
        try:
            cb()
        except Exception:  # an after-commit failure must never reach the client (CORE-TC-15)
            log.exception("after-commit callback failed")


@event.listens_for(Session, "after_rollback")
def _discard_after_commit(session: Session) -> None:
    session.info.pop(_AFTER_COMMIT_KEY, None)
