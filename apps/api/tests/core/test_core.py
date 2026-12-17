"""CORE-TC-* (modules/core/test-cases.md)."""

from __future__ import annotations

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.db import SessionLocal, utcnow
from app.core.errors import Unauthorized
from app.core.events import DomainEvent, EventBus, Phase
from app.core.pagination import PageParams
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.main import create_app
from app.modules.users.models import Team, UserRole
from tests.factories import auth, make_admin, make_user, make_viewer


# --- config -----------------------------------------------------------------
def test_CORE_TC_01_config_requires_jwt_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("JWT_SECRET", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)  # type: ignore[call-arg]


def test_CORE_TC_02_config_rejects_short_secret() -> None:
    with pytest.raises(ValidationError):
        Settings(JWT_SECRET="short", _env_file=None)  # type: ignore[call-arg]


# --- passwords & tokens -------------------------------------------------------
def test_CORE_TC_03_password_hash_roundtrip() -> None:
    h = hash_password("S3cret!pass")
    assert h != "S3cret!pass"
    assert verify_password("S3cret!pass", h)


def test_CORE_TC_04_wrong_password_fails() -> None:
    assert not verify_password("wrong", hash_password("S3cret!pass"))


def test_CORE_TC_03b_long_passwords_fully_significant() -> None:
    """bcrypt's 72-byte limit is avoided by pre-hashing: a difference at char 100 still matters."""
    base = "a1" * 50
    h = hash_password(base + "X")
    assert verify_password(base + "X", h)
    assert not verify_password(base + "Y", h)


def test_CORE_TC_05_access_token_roundtrip() -> None:
    payload = decode_access_token(create_access_token(5, "RESPONDER"))
    assert payload["sub"] == "5"
    assert payload["role"] == "RESPONDER"


def test_CORE_TC_06_expired_token_rejected() -> None:
    past = utcnow() - timedelta(hours=1)
    token = create_access_token(5, "RESPONDER", now=past, expires_at=past + timedelta(minutes=1))
    with pytest.raises(Unauthorized) as exc:
        decode_access_token(token)
    assert exc.value.code == "TOKEN_EXPIRED"


def test_CORE_TC_07_tampered_token_rejected() -> None:
    token = create_access_token(5, "RESPONDER")
    tampered = token[:-2] + ("A" if token[-2] != "A" else "B") + token[-1]
    with pytest.raises(Unauthorized):
        decode_access_token(tampered)


# --- auth dependencies --------------------------------------------------------
def test_CORE_TC_08_missing_authorization_header(client: TestClient) -> None:
    res = client.get("/api/v1/auth/me")
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "UNAUTHORIZED"


def test_CORE_TC_09_inactive_user_token_rejected(client: TestClient, db: Session) -> None:
    user = make_user(db)
    headers = auth(user)
    user.is_active = False
    db.commit()
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401


def test_CORE_TC_10_require_role_forbids(client: TestClient, db: Session) -> None:
    viewer = make_viewer(db)
    other = make_user(db)
    res = client.patch(
        f"/api/v1/users/{other.id}/role", json={"role": "VIEWER"}, headers=auth(viewer)
    )
    assert res.status_code == 403
    assert res.json()["error"]["code"] == "FORBIDDEN"


# --- event bus ----------------------------------------------------------------
class _Evt(DomainEvent):
    pass


def _count_teams() -> int:
    with SessionLocal() as s:
        return len(list(s.scalars(select(Team))))


def test_CORE_TC_11_in_tx_handler_runs_in_transaction() -> None:
    bus = EventBus()
    bus.subscribe(_Evt, lambda s, e: s.add(Team(name="from-handler")))
    with SessionLocal() as s:
        bus.publish(s, _Evt())
        s.commit()
    assert _count_teams() == 1


def test_CORE_TC_12_in_tx_failure_aborts_everything() -> None:
    bus = EventBus()

    def boom(s: Session, e: DomainEvent) -> None:
        raise RuntimeError("boom")

    bus.subscribe(_Evt, boom)
    with SessionLocal() as s:
        s.add(Team(name="main-write"))
        with pytest.raises(RuntimeError):
            bus.publish(s, _Evt())
            s.commit()
        s.rollback()
    assert _count_teams() == 0


def test_CORE_TC_13_after_commit_runs_only_after_commit() -> None:
    bus = EventBus()
    calls: list[str] = []
    bus.subscribe(_Evt, lambda s, e: calls.append("ran"), Phase.AFTER_COMMIT)
    with SessionLocal() as s:
        bus.publish(s, _Evt())
        assert calls == []
        s.commit()
    assert calls == ["ran"]


def test_CORE_TC_14_after_commit_discarded_on_rollback() -> None:
    bus = EventBus()
    calls: list[str] = []
    bus.subscribe(_Evt, lambda s, e: calls.append("ran"), Phase.AFTER_COMMIT)
    with SessionLocal() as s:
        s.add(Team(name="x"))
        s.flush()
        bus.publish(s, _Evt())
        s.rollback()
        s.commit()  # a later, unrelated commit must not fire the stale callback
    assert calls == []


def test_CORE_TC_15_after_commit_failure_is_isolated() -> None:
    bus = EventBus()
    calls: list[str] = []

    def boom(s: Session, e: DomainEvent) -> None:
        raise RuntimeError("after-commit boom")

    bus.subscribe(_Evt, boom, Phase.AFTER_COMMIT)
    bus.subscribe(_Evt, lambda s, e: calls.append("second"), Phase.AFTER_COMMIT)
    with SessionLocal() as s:
        s.add(Team(name="kept"))
        bus.publish(s, _Evt())
        s.commit()  # must not raise
    assert calls == ["second"]
    assert _count_teams() == 1


# --- error envelope -----------------------------------------------------------
def test_CORE_TC_16_uniform_validation_error_shape(client: TestClient) -> None:
    res = client.post("/api/v1/auth/register", json={"email": "nope"})
    assert res.status_code == 422
    body = res.json()["error"]
    assert body["code"] == "VALIDATION_ERROR"
    assert isinstance(body["details"], list) and body["details"]


def test_CORE_TC_17_unhandled_error_hides_internals() -> None:
    app = create_app()

    @app.get("/boom")
    def boom() -> None:
        raise RuntimeError("secret internal detail")

    with TestClient(app, raise_server_exceptions=False) as c:
        res = c.get("/boom")
    assert res.status_code == 500
    assert res.json() == {"error": {"code": "INTERNAL_ERROR", "message": "Internal server error"}}
    assert "secret" not in res.text


# --- pagination ---------------------------------------------------------------
@pytest.mark.parametrize("qs", ["page_size=0", "page_size=101", "page=0"])
def test_CORE_TC_18_pagination_bounds(client: TestClient, db: Session, qs: str) -> None:
    admin = make_admin(db)
    assert client.get(f"/api/v1/users?{qs}", headers=auth(admin)).status_code == 422


def test_CORE_TC_19_pagination_defaults() -> None:
    p = PageParams()
    assert (p.page, p.page_size, p.offset) == (1, 20, 0)


def test_unknown_route_uses_error_envelope(client: TestClient) -> None:
    res = client.get("/api/v1/does-not-exist")
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "NOT_FOUND"


def test_roles_enum_values() -> None:
    assert {r.value for r in UserRole} == {"ADMIN", "RESPONDER", "VIEWER"}
