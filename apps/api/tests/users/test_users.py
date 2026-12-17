"""USR-TC-* (modules/users/test-cases.md). USR-TC-14 is covered with incidents (Phase 2)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.errors import BusinessRuleViolation
from app.modules.users import service
from app.modules.users.models import UserRole
from tests.factories import DEFAULT_PASSWORD, auth, make_admin, make_user, make_viewer


def test_USR_TC_01_list_users(client: TestClient, db: Session) -> None:
    u = make_user(db)
    make_user(db)
    make_viewer(db)
    res = client.get("/api/v1/users", headers=auth(u))
    assert res.status_code == 200
    body = res.json()
    assert body["total"] == 3 and len(body["items"]) == 3
    assert all("password_hash" not in i for i in body["items"])


def test_USR_TC_02_search(client: TestClient, db: Session) -> None:
    u = make_user(db, name="Alice Smith")
    make_user(db, name="Bob", email="bob@x.com")
    make_user(db, name="Carol", email="ALIson@x.com")
    res = client.get("/api/v1/users?q=ALI", headers=auth(u)).json()
    assert {i["name"] for i in res["items"]} == {"Alice Smith", "Carol"}


def test_USR_TC_03_filter_inactive(client: TestClient, db: Session) -> None:
    u = make_user(db)
    make_user(db, name="Gone", active=False)
    res = client.get("/api/v1/users?is_active=false", headers=auth(u)).json()
    assert [i["name"] for i in res["items"]] == ["Gone"]


def test_USR_TC_04_unknown_user(client: TestClient, db: Session) -> None:
    u = make_user(db)
    assert client.get("/api/v1/users/9999", headers=auth(u)).status_code == 404


def test_USR_TC_05_admin_changes_role(client: TestClient, db: Session) -> None:
    admin, b = make_admin(db), make_user(db)
    res = client.patch(f"/api/v1/users/{b.id}/role", json={"role": "VIEWER"}, headers=auth(admin))
    assert res.status_code == 200 and res.json()["role"] == "VIEWER"


def test_USR_TC_06_non_admin_changes_role(client: TestClient, db: Session) -> None:
    a, b = make_user(db), make_user(db)
    res = client.patch(f"/api/v1/users/{b.id}/role", json={"role": "VIEWER"}, headers=auth(a))
    assert res.status_code == 403


def test_USR_TC_07_invalid_role(client: TestClient, db: Session) -> None:
    admin, b = make_admin(db), make_user(db)
    res = client.patch(f"/api/v1/users/{b.id}/role", json={"role": "GOD"}, headers=auth(admin))
    assert res.status_code == 422


def test_USR_TC_08_admin_demotes_self(client: TestClient, db: Session) -> None:
    admin = make_admin(db)
    make_admin(db)
    res = client.patch(
        f"/api/v1/users/{admin.id}/role", json={"role": "RESPONDER"}, headers=auth(admin)
    )
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "CANNOT_MODIFY_SELF"


def test_USR_TC_09_admin_deactivates_self(client: TestClient, db: Session) -> None:
    admin = make_admin(db)
    res = client.post(f"/api/v1/users/{admin.id}/deactivate", headers=auth(admin))
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "CANNOT_MODIFY_SELF"


def test_USR_TC_10_last_admin_protection(db: Session) -> None:
    only_admin = make_admin(db)
    with pytest.raises(BusinessRuleViolation) as exc:
        service.change_role(db, None, only_admin.id, UserRole.RESPONDER)
    assert exc.value.code == "LAST_ADMIN"
    with pytest.raises(BusinessRuleViolation):
        service.deactivate(db, None, only_admin.id)


def test_USR_TC_10b_demote_other_admin_allowed_when_two(client: TestClient, db: Session) -> None:
    a, b = make_admin(db), make_admin(db)
    res = client.patch(f"/api/v1/users/{b.id}/role", json={"role": "RESPONDER"}, headers=auth(a))
    assert res.status_code == 200


def test_USR_TC_11_deactivate_revokes_sessions(client: TestClient, db: Session) -> None:
    admin, b = make_admin(db), make_user(db)
    login = client.post("/api/v1/auth/login", json={"email": b.email, "password": DEFAULT_PASSWORD})
    access = login.json()["access_token"]
    assert client.post(f"/api/v1/users/{b.id}/deactivate", headers=auth(admin)).status_code == 200
    assert client.post("/api/v1/auth/refresh").status_code == 401
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access}"})
    assert me.status_code == 401


def test_USR_TC_12_deactivate_idempotent(client: TestClient, db: Session) -> None:
    admin, b = make_admin(db), make_user(db)
    for _ in range(2):
        res = client.post(f"/api/v1/users/{b.id}/deactivate", headers=auth(admin))
        assert res.status_code == 200 and res.json()["is_active"] is False


def test_USR_TC_13_reactivate(client: TestClient, db: Session) -> None:
    admin, b = make_admin(db), make_user(db, active=False)
    assert client.post(f"/api/v1/users/{b.id}/activate", headers=auth(admin)).status_code == 200
    login = client.post("/api/v1/auth/login", json={"email": b.email, "password": DEFAULT_PASSWORD})
    assert login.status_code == 200


def test_USR_TC_15_create_team(client: TestClient, db: Session) -> None:
    admin = make_admin(db)
    res = client.post("/api/v1/teams", json={"name": "Payments"}, headers=auth(admin))
    assert res.status_code == 201 and res.json()["name"] == "Payments"
    assert client.get("/api/v1/teams", headers=auth(admin)).json()[0]["name"] == "Payments"


def test_USR_TC_16_duplicate_team_name(client: TestClient, db: Session) -> None:
    admin = make_admin(db)
    client.post("/api/v1/teams", json={"name": "Payments"}, headers=auth(admin))
    res = client.post("/api/v1/teams", json={"name": " payments "}, headers=auth(admin))
    assert res.status_code == 409


def test_USR_TC_16b_team_create_requires_admin(client: TestClient, db: Session) -> None:
    u = make_user(db)
    assert client.post("/api/v1/teams", json={"name": "X"}, headers=auth(u)).status_code == 403


def test_USR_TC_17_pagination(client: TestClient, db: Session) -> None:
    u = make_user(db)
    for _ in range(24):
        make_user(db)
    res = client.get("/api/v1/users?page_size=10&page=3", headers=auth(u)).json()
    assert res["total"] == 25 and len(res["items"]) == 5
