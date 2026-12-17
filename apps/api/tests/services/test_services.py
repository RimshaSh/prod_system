"""SVC-TC-* (modules/services/test-cases.md)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.orm import Session

from app.core.db import get_engine
from app.core.errors import ValidationFailed
from app.modules.incidents.models import Severity
from app.modules.services.models import Health
from app.modules.services.service import assert_attachable, compute_health
from tests.factories import (
    auth,
    declare,
    make_admin,
    make_service,
    make_team,
    make_user,
    set_status,
)

S = Severity


@pytest.mark.parametrize(
    ("tc", "sevs", "expected"),
    [
        ("01", [], Health.OPERATIONAL),
        ("02", [S.SEV3], Health.DEGRADED),
        ("03", [S.SEV4], Health.DEGRADED),
        ("04", [S.SEV2], Health.PARTIAL_OUTAGE),
        ("05", [S.SEV3, S.SEV1, S.SEV2], Health.MAJOR_OUTAGE),
    ],
)
def test_SVC_TC_01_to_05_compute_health(tc: str, sevs: list[Severity], expected: Health) -> None:
    assert compute_health(sevs) == expected


def test_SVC_TC_06_resolved_incidents_ignored(client: TestClient, db: Session) -> None:
    u, svc = make_user(db), make_service(db)
    inc = declare(client, u, service_ids=[svc.id], severity="SEV1")
    assert set_status(client, u, inc, "RESOLVED").status_code == 200
    assert (
        client.get(f"/api/v1/services/{svc.id}", headers=auth(u)).json()["health"] == "OPERATIONAL"
    )


def test_SVC_TC_07_health_follows_severity(client: TestClient, db: Session) -> None:
    u, svc = make_user(db), make_service(db)
    inc = declare(client, u, service_ids=[svc.id], severity="SEV3")
    assert client.get(f"/api/v1/services/{svc.id}", headers=auth(u)).json()["health"] == "DEGRADED"
    client.patch(
        f"/api/v1/incidents/{inc['id']}/severity",
        json={"severity": "SEV1", "version": inc["version"]},
        headers=auth(u),
    )
    svc_out = client.get(f"/api/v1/services/{svc.id}", headers=auth(u)).json()
    assert svc_out["health"] == "MAJOR_OUTAGE"


def test_SVC_TC_08_create_service(client: TestClient, db: Session) -> None:
    admin = make_admin(db)
    res = client.post("/api/v1/services", json={"name": "API", "tier": 1}, headers=auth(admin))
    assert res.status_code == 201
    assert res.json()["health"] == "OPERATIONAL" and res.json()["open_incidents"] == []


def test_SVC_TC_09_non_admin_create(client: TestClient, db: Session) -> None:
    u = make_user(db)
    assert client.post("/api/v1/services", json={"name": "API"}, headers=auth(u)).status_code == 403


def test_SVC_TC_10_duplicate_name_case_insensitive(client: TestClient, db: Session) -> None:
    admin = make_admin(db)
    client.post("/api/v1/services", json={"name": "API"}, headers=auth(admin))
    res = client.post("/api/v1/services", json={"name": " api "}, headers=auth(admin))
    assert res.status_code == 409 and res.json()["error"]["code"] == "SERVICE_NAME_TAKEN"


def test_SVC_TC_11_and_12_name_reuse_after_archive_and_unarchive_clash(
    client: TestClient, db: Session
) -> None:
    admin = make_admin(db)
    old = client.post("/api/v1/services", json={"name": "API"}, headers=auth(admin)).json()
    client.post(f"/api/v1/services/{old['id']}/archive", headers=auth(admin))
    new = client.post("/api/v1/services", json={"name": "API"}, headers=auth(admin))
    assert new.status_code == 201  # TC-11
    res = client.post(f"/api/v1/services/{old['id']}/unarchive", headers=auth(admin))
    assert res.status_code == 409  # TC-12


@pytest.mark.parametrize("tier", [0, 4])
def test_SVC_TC_13_invalid_tier(client: TestClient, db: Session, tier: int) -> None:
    admin = make_admin(db)
    res = client.post("/api/v1/services", json={"name": "X", "tier": tier}, headers=auth(admin))
    assert res.status_code == 422


@pytest.mark.parametrize("name", ["", "   ", "x" * 101])
def test_SVC_TC_14_blank_or_long_name(client: TestClient, db: Session, name: str) -> None:
    admin = make_admin(db)
    assert (
        client.post("/api/v1/services", json={"name": name}, headers=auth(admin)).status_code == 422
    )


def test_SVC_TC_15_unknown_team(client: TestClient, db: Session) -> None:
    admin = make_admin(db)
    res = client.post("/api/v1/services", json={"name": "X", "team_id": 9999}, headers=auth(admin))
    assert res.status_code == 422
    team = make_team(db)
    ok = client.post(
        "/api/v1/services", json={"name": "X", "team_id": team.id}, headers=auth(admin)
    )
    assert ok.status_code == 201


def test_SVC_TC_16_archive_with_open_incidents(client: TestClient, db: Session) -> None:
    admin, svc = make_admin(db), make_service(db)
    declare(client, admin, service_ids=[svc.id])
    res = client.post(f"/api/v1/services/{svc.id}/archive", headers=auth(admin))
    assert res.status_code == 422 and res.json()["error"]["code"] == "SERVICE_HAS_OPEN_INCIDENTS"


def test_SVC_TC_17_archive_success_and_listing(client: TestClient, db: Session) -> None:
    admin, svc = make_admin(db), make_service(db, "old")
    make_service(db, "live")
    assert client.post(f"/api/v1/services/{svc.id}/archive", headers=auth(admin)).status_code == 200
    names = [s["name"] for s in client.get("/api/v1/services", headers=auth(admin)).json()]
    assert names == ["live"]
    all_names = [
        s["name"]
        for s in client.get("/api/v1/services?include_archived=true", headers=auth(admin)).json()
    ]
    assert sorted(all_names) == ["live", "old"]


def test_SVC_TC_18_assert_attachable_rejects_archived(db: Session) -> None:
    ok, arch = make_service(db), make_service(db, archived=True)
    with pytest.raises(ValidationFailed) as exc:
        assert_attachable(db, [ok.id, arch.id])
    assert exc.value.code == "SERVICE_ARCHIVED"


def test_SVC_TC_19_assert_attachable_rejects_unknown(db: Session) -> None:
    ok = make_service(db)
    with pytest.raises(ValidationFailed) as exc:
        assert_attachable(db, [ok.id, 9999])
    assert exc.value.code == "SERVICE_NOT_FOUND"


def test_SVC_TC_20_list_uses_constant_queries(client: TestClient, db: Session) -> None:
    u = make_user(db)
    for _ in range(50):
        make_service(db)
    statements: list[str] = []

    def count(*args: object, **kw: object) -> None:
        statements.append(str(args[2]))

    engine = get_engine()
    event.listen(engine, "before_cursor_execute", count)
    try:
        res = client.get("/api/v1/services", headers=auth(u))
    finally:
        event.remove(engine, "before_cursor_execute", count)
    assert len(res.json()) == 50
    assert len(statements) <= 4  # user lookup + services + health aggregate (no N+1)


def test_SVC_TC_21_detail_lists_open_incidents(client: TestClient, db: Session) -> None:
    u, svc = make_user(db), make_service(db)
    declare(client, u, service_ids=[svc.id], severity="SEV3")
    declare(client, u, service_ids=[svc.id], severity="SEV2")
    done = declare(client, u, service_ids=[svc.id], severity="SEV1")
    set_status(client, u, done, "RESOLVED")
    body = client.get(f"/api/v1/services/{svc.id}", headers=auth(u)).json()
    assert len(body["open_incidents"]) == 2
    assert body["health"] == "PARTIAL_OUTAGE"


def test_update_service_rename_and_tier(client: TestClient, db: Session) -> None:
    admin, svc = make_admin(db), make_service(db, "a")
    make_service(db, "b")
    clash = client.patch(f"/api/v1/services/{svc.id}", json={"name": "B"}, headers=auth(admin))
    assert clash.status_code == 409
    ok = client.patch(
        f"/api/v1/services/{svc.id}", json={"name": "c", "tier": 1}, headers=auth(admin)
    )
    assert ok.status_code == 200 and ok.json()["name"] == "c" and ok.json()["tier"] == 1
