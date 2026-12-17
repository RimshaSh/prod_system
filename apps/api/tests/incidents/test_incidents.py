"""Key INC-TC-* and PAR-TC-* cases (modules/incidents, modules/participants test-cases.md)."""

from __future__ import annotations

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.db import utcnow
from app.modules.incidents.models import Incident, IncidentStatus, Severity, format_key
from app.modules.incidents.presenter import is_stale
from app.modules.participants.models import IncidentRole, Participant
from tests.factories import (
    auth,
    declare,
    make_admin,
    make_service,
    make_user,
    make_viewer,
    set_status,
)

BASE = "/api/v1/incidents"


@pytest.fixture
def svc(db: Session):  # type: ignore[no-untyped-def]
    return make_service(db)


# --- declare -------------------------------------------------------------------
def test_INC_TC_01_declare_success(client: TestClient, db: Session, svc) -> None:  # type: ignore[no-untyped-def]
    u = make_user(db)
    inc = declare(client, u, service_ids=[svc.id])
    assert inc["status"] == "INVESTIGATING" and inc["key"] == "INC-0001"
    assert inc["commander"]["id"] == u.id and inc["version"] == 1


def test_INC_TC_02_viewer_cannot_declare(client: TestClient, db: Session, svc) -> None:  # type: ignore[no-untyped-def]
    body = {"title": "x", "severity": "SEV1", "service_ids": [svc.id]}
    assert client.post(BASE, json=body, headers=auth(make_viewer(db))).status_code == 403


@pytest.mark.parametrize(
    ("ids", "code"), [([], None), ([9999], "SERVICE_NOT_FOUND")]
)
def test_INC_TC_03_05_bad_services(client: TestClient, db: Session, ids, code) -> None:  # type: ignore[no-untyped-def]
    body = {"title": "x", "severity": "SEV1", "service_ids": ids}
    res = client.post(BASE, json=body, headers=auth(make_user(db)))
    assert res.status_code == 422
    if code:
        assert res.json()["error"]["code"] == code


def test_INC_TC_04_archived_service(client: TestClient, db: Session) -> None:
    arch = make_service(db, archived=True)
    body = {"title": "x", "severity": "SEV1", "service_ids": [arch.id]}
    res = client.post(BASE, json=body, headers=auth(make_user(db)))
    assert res.json()["error"]["code"] == "SERVICE_ARCHIVED"


def test_INC_TC_10_key_formatting() -> None:
    assert format_key(42) == "INC-0042" and format_key(12345) == "INC-12345"


# --- transitions ---------------------------------------------------------------
def test_INC_TC_11_15_17_lifecycle(client: TestClient, db: Session, svc) -> None:  # type: ignore[no-untyped-def]
    u = make_user(db)
    inc = declare(client, u, service_ids=[svc.id])
    r = set_status(client, u, inc, "IDENTIFIED").json()
    assert r["version"] == 2 and r["acknowledged_at"]
    r = set_status(client, u, inc, "RESOLVED").json()
    assert r["resolved_at"] and r["ttr_seconds"] is not None
    r = set_status(client, u, inc, "INVESTIGATING").json()  # reopen
    assert r["resolved_at"] is None


def test_INC_TC_14_16_invalid_transitions(client: TestClient, db: Session, svc) -> None:  # type: ignore[no-untyped-def]
    u = make_user(db)
    inc = declare(client, u, service_ids=[svc.id])
    assert set_status(client, u, inc, "INVESTIGATING").json()["error"]["code"] == "NO_OP_TRANSITION"
    set_status(client, u, inc, "RESOLVED")
    res = set_status(client, u, inc, "IDENTIFIED")
    assert res.json()["error"]["code"] == "INVALID_TRANSITION"


def test_INC_TC_18_19_commander_permissions(client: TestClient, db: Session, svc) -> None:  # type: ignore[no-untyped-def]
    ic, other, admin = make_user(db), make_user(db), make_admin(db)
    inc = declare(client, ic, service_ids=[svc.id])
    client.post(f"{BASE}/{inc['id']}/participants/join", headers=auth(other))
    res = set_status(client, other, inc, "IDENTIFIED")
    assert res.status_code == 403 and res.json()["error"]["code"] == "NOT_INCIDENT_COMMANDER"
    assert set_status(client, admin, inc, "IDENTIFIED").status_code == 200


def test_INC_TC_29_severity_on_resolved(client: TestClient, db: Session, svc) -> None:  # type: ignore[no-untyped-def]
    u = make_user(db)
    inc = declare(client, u, service_ids=[svc.id])
    r = set_status(client, u, inc, "RESOLVED").json()
    res = client.patch(
        f"{BASE}/{inc['id']}/severity", json={"severity": "SEV1", "version": r["version"]},
        headers=auth(u),
    )
    assert res.json()["error"]["code"] == "INCIDENT_RESOLVED"


def test_INC_TC_30_replace_services(client: TestClient, db: Session, svc) -> None:  # type: ignore[no-untyped-def]
    u, s2 = make_user(db), make_service(db)
    inc = declare(client, u, service_ids=[svc.id])
    res = client.put(
        f"{BASE}/{inc['id']}/services", json={"service_ids": [svc.id, s2.id], "version": 1},
        headers=auth(u),
    )
    assert res.status_code == 200 and len(res.json()["services"]) == 2


def test_INC_TC_33_stale_version_rejected(client: TestClient, db: Session, svc) -> None:  # type: ignore[no-untyped-def]
    u = make_user(db)
    inc = declare(client, u, service_ids=[svc.id])
    client.patch(f"{BASE}/{inc['id']}/status", json={"status": "IDENTIFIED", "version": 1},
                 headers=auth(u))
    res = client.patch(f"{BASE}/{inc['id']}/severity", json={"severity": "SEV1", "version": 1},
                       headers=auth(u))
    assert res.status_code == 409
    assert res.json()["error"]["details"]["version"] == 2


def test_INC_TC_35_acknowledge_once(client: TestClient, db: Session, svc) -> None:  # type: ignore[no-untyped-def]
    u = make_user(db)
    inc = declare(client, u, service_ids=[svc.id])
    first = client.post(f"{BASE}/{inc['id']}/acknowledge", headers=auth(u)).json()
    second = client.post(f"{BASE}/{inc['id']}/acknowledge", headers=auth(u)).json()
    assert first["acknowledged_at"] == second["acknowledged_at"] is not None


@pytest.mark.parametrize(
    ("sev", "status", "minutes", "expected"),
    [
        (Severity.SEV1, IncidentStatus.INVESTIGATING, 31, True),
        (Severity.SEV3, IncidentStatus.INVESTIGATING, 120, False),
        (Severity.SEV1, IncidentStatus.RESOLVED, 120, False),
        (Severity.SEV2, IncidentStatus.INVESTIGATING, 30, False),
    ],
)
def test_INC_TC_37_40_stale_flag(sev, status, minutes, expected) -> None:  # type: ignore[no-untyped-def]
    now = utcnow()
    inc = Incident(severity=sev, status=status, last_update_at=now - timedelta(minutes=minutes))
    assert is_stale(inc, now) is expected


def test_INC_TC_41_46_list_filters(client: TestClient, db: Session, svc) -> None:  # type: ignore[no-untyped-def]
    u = make_user(db)
    declare(client, u, service_ids=[svc.id], severity="SEV1", title="Database down")
    b = declare(client, u, service_ids=[svc.id], severity="SEV3", title="Slow UI")
    hdr = auth(u)
    assert client.get(f"{BASE}?severity=SEV1", headers=hdr).json()["total"] == 1
    assert client.get(f"{BASE}?q=database", headers=hdr).json()["items"][0]["title"] == "Database down"
    assert client.get(f"{BASE}?q=INC-0002", headers=hdr).json()["items"][0]["id"] == b["id"]
    items = client.get(BASE, headers=hdr).json()["items"]
    assert [i["id"] for i in items] == [2, 1]  # newest first
    bad = client.get(f"{BASE}?from=2026-02-01T00:00:00Z&to=2026-01-01T00:00:00Z", headers=hdr)
    assert bad.status_code == 422


# --- participants ----------------------------------------------------------------
def test_PAR_TC_02_06_join_leave(client: TestClient, db: Session, svc) -> None:  # type: ignore[no-untyped-def]
    ic, b = make_user(db), make_user(db)
    inc = declare(client, ic, service_ids=[svc.id])
    url = f"{BASE}/{inc['id']}/participants"
    assert client.post(f"{url}/join", headers=auth(b)).json()["role"] == "RESPONDER"
    assert client.post(f"{url}/join", headers=auth(b)).status_code == 200  # idempotent
    assert client.post(f"{url}/leave", headers=auth(b)).status_code == 200
    res = client.post(f"{url}/leave", headers=auth(ic))
    assert res.json()["error"]["code"] == "IC_MUST_HAND_OVER"


def test_PAR_TC_09_10_handover(client: TestClient, db: Session, svc) -> None:  # type: ignore[no-untyped-def]
    a, c = make_user(db), make_user(db)
    inc = declare(client, a, service_ids=[svc.id])
    res = client.post(f"{BASE}/{inc['id']}/commander", json={"user_id": c.id}, headers=auth(a))
    assert res.status_code == 200 and res.json()["role"] == "IC"
    parts = client.get(f"{BASE}/{inc['id']}/participants", headers=auth(a)).json()
    roles = {p["user"]["id"]: p["role"] for p in parts}
    assert roles == {a.id: "RESPONDER", c.id: "IC"}


def test_PAR_TC_12_handover_to_viewer(client: TestClient, db: Session, svc) -> None:  # type: ignore[no-untyped-def]
    a, v = make_user(db), make_viewer(db)
    inc = declare(client, a, service_ids=[svc.id])
    res = client.post(f"{BASE}/{inc['id']}/commander", json={"user_id": v.id}, headers=auth(a))
    assert res.json()["error"]["code"] == "USER_NOT_ELIGIBLE"


def test_PAR_TC_15_USR_TC_14_deactivated_ic(client: TestClient, db: Session, svc) -> None:  # type: ignore[no-untyped-def]
    a, b, admin = make_user(db), make_user(db), make_admin(db)
    inc = declare(client, a, service_ids=[svc.id])
    client.post(f"/api/v1/users/{a.id}/deactivate", headers=auth(admin))
    assert client.get(f"{BASE}/{inc['id']}", headers=auth(b)).json()["ic_unavailable"] is True
    client.post(f"{BASE}/{inc['id']}/commander", json={"user_id": b.id}, headers=auth(admin))
    assert client.get(f"{BASE}/{inc['id']}", headers=auth(b)).json()["ic_unavailable"] is False


def test_PAR_TC_16_db_enforces_one_ic(client: TestClient, db: Session, svc) -> None:  # type: ignore[no-untyped-def]
    a, b = make_user(db), make_user(db)
    inc = declare(client, a, service_ids=[svc.id])
    db.add(Participant(incident_id=inc["id"], user_id=b.id, role=IncidentRole.IC))
    with pytest.raises(IntegrityError):
        db.commit()


def test_PAR_TC_19_patch_role_to_ic_refused(client: TestClient, db: Session, svc) -> None:  # type: ignore[no-untyped-def]
    a, b = make_user(db), make_user(db)
    inc = declare(client, a, service_ids=[svc.id])
    client.post(f"{BASE}/{inc['id']}/participants/join", headers=auth(b))
    res = client.patch(f"{BASE}/{inc['id']}/participants/{b.id}", json={"role": "IC"},
                       headers=auth(a))
    assert res.json()["error"]["code"] == "USE_COMMANDER_ENDPOINT"
    ok = client.patch(f"{BASE}/{inc['id']}/participants/{b.id}", json={"role": "COMMS_LEAD"},
                      headers=auth(a))
    assert ok.json()["role"] == "COMMS_LEAD"
