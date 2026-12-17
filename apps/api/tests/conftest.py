"""Shared pytest fixtures.

Isolation strategy: tests run against a dedicated Postgres database (``incident_test``).
Migrations run once per session. After every test, all rows are deleted and the id sequences
are reset. Cleaning up for real (instead of rolling back a wrapping transaction) means real
commits, after-commit callbacks and concurrency tests (several connections) behave exactly
as they do in production.
"""

from __future__ import annotations

import os

os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://incident:incident@localhost:5433/incident_test"
)
os.environ["ENV"] = "test"
os.environ["BCRYPT_ROUNDS"] = "4"  # fast hashing in tests
os.environ.setdefault("JWT_SECRET", "test-secret-test-secret-test-secret-0123456789")

from collections.abc import Iterator  # noqa: E402
from pathlib import Path  # noqa: E402

import pytest  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from alembic import command  # noqa: E402
from app.core.db import Base, SessionLocal, get_engine  # noqa: E402
from app.wiring import register_all  # noqa: E402

register_all()

API_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session", autouse=True)
def _migrate() -> None:
    cfg = Config(str(API_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(API_ROOT / "alembic"))
    cfg.attributes["configure_logger"] = False
    with get_engine().begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public;"))
    command.upgrade(cfg, "head")


@pytest.fixture(autouse=True)
def _clean_db() -> Iterator[None]:
    from app.core.ratelimit import login_limiter

    login_limiter.reset()
    yield
    # DELETE + sequence reset is much faster than TRUNCATE for tiny tables.
    with get_engine().begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(table.delete())
            if "id" in table.c and table.c.id.autoincrement:
                conn.execute(
                    text("SELECT setval(pg_get_serial_sequence(:t, 'id'), 1, false)"),
                    {"t": table.name},
                )


@pytest.fixture
def db() -> Iterator[Session]:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


@pytest.fixture
def client() -> Iterator[TestClient]:
    from app.main import app

    with TestClient(app) as c:
        yield c
