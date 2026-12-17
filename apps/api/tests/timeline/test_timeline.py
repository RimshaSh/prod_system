"""TL-TC-* (modules/timeline/test-cases.md)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.db import SessionLocal
from app.core.events import IncidentEvent, Phase, bus
from app.modules.timeline import service as timeline_service
from app.modules.users.models import User
from tests.factories import (
    auth,
    declare,
    make_admin,
    make_service,
    make_user,
    make_viewer,
    set_status,
    timeline,
)


@pytest.fixture
def setup(client: TestClient, db: Session) -> tuple[User, dict]:  # type: ignore[type-arg]
    u = make_user(db)
    inc = declare(client, u, service_ids=[make_service(db).id])
    return u, inc


def _note(client: TestClient, u: User, inc_id: int, msg: str = "Rolled back v1.2.3"):  # type: ignore[no-untyped-def]
    return client.post(
        f"/api/v1/incidents/{inc_id}/timeline/notes", json={"message": msg}, headers=auth(u)
    )


def test_TL_TC_01_declare_creates_seq_1(client: TestClient, setup) -> None:  # type: ignore[no-untyped-def]
    u, inc = setup
    entries = timeline(client, u, inc["id"])
    assert [(e["seq"], e["type"]) for e in entries] == [(1, "INCIDENT_DECLARED")]


def test_TL_TC_02_gapless_seq(client: TestClient, setup) -> None:  # type: ignore[no-untyped-def]
    u, inc = setup
    set_status(client, u, inc, "IDENTIFIED")
    _note(client, u, inc["id"])
    client.patch(
        f"/api/v1/incidents/{inc['id']}/severity",
        json={"severity": "SEV1", "version": 2},
        headers=auth(u),
    )
    assert [e["seq"] for e in timeline(client, u, inc["id"])] == [1, 2, 3, 4]


def test_TL_TC_03_seq_per_incident(client: TestClient, db: Session) -> None:
    u, svc = make_user(db), make_service(db)
    a = declare(client, u, service_ids=[svc.id])
    b = declare(client, u, service_ids=[svc.id])
    assert timeline(client, u, a["id"])[0]["seq"] == 1
    assert timeline(client, u, b["id"])[0]["seq"] == 1


def test_TL_TC_05_atomic_with_the_change(client: TestClient, setup) -> None:  # type: ignore[no-untyped-def]
    u, inc = setup

    def boom(session: Session, event: IncidentEvent) -> None:
        raise RuntimeError("timeline write failed")

    bus.subscribe(IncidentEvent, boom, Phase.IN_TX)
    try:
        with TestClient(client.app, raise_server_exceptions=False) as c:
            res = set_status(c, u, inc, "IDENTIFIED")
        assert res.status_code == 500
    finally:
        bus.unsubscribe(boom)
    current = client.get(f"/api/v1/incidents/{inc['id']}", headers=auth(u)).json()
    assert current["status"] == "INVESTIGATING" and current["version"] == 1
    assert len(timeline(client, u, inc["id"])) == 1


def test_TL_TC_06_status_change_payload(client: TestClient, setup) -> None:  # type: ignore[no-untyped-def]
    u, inc = setup
    set_status(client, u, inc, "IDENTIFIED")
    set_status(client, u, inc, "MONITORING")
    last = timeline(client, u, inc["id"])[-1]
    assert last["type"] == "STATUS_CHANGED"
    assert last["payload"] == {"from": "IDENTIFIED", "to": "MONITORING"}


def test_TL_TC_08_and_09_visibility(client: TestClient, db: Session, setup) -> None:  # type: ignore[no-untyped-def]
    u, inc = setup
    _note(client, u, inc["id"])  # internal
    set_status(client, u, inc, "IDENTIFIED")  # public
    viewer = make_viewer(db)
    viewer_types = [e["type"] for e in timeline(client, viewer, inc["id"])]
    assert viewer_types == ["INCIDENT_DECLARED", "STATUS_CHANGED"]  # TC-08
    assert len(timeline(client, u, inc["id"])) == 3  # TC-09


def test_TL_TC_10_after_seq(client: TestClient, setup) -> None:  # type: ignore[no-untyped-def]
    u, inc = setup
    for i in range(4):
        _note(client, u, inc["id"], f"n{i}")
    assert [e["seq"] for e in timeline(client, u, inc["id"], after_seq=3)] == [4, 5]


def test_TL_TC_11_after_seq_beyond_end(client: TestClient, setup) -> None:  # type: ignore[no-untyped-def]
    u, inc = setup
    assert timeline(client, u, inc["id"], after_seq=99) == []


@pytest.mark.parametrize("limit", [0, 501])
def test_TL_TC_12_limit_bounds(client: TestClient, setup, limit: int) -> None:  # type: ignore[no-untyped-def]
    u, inc = setup
    res = client.get(
        f"/api/v1/incidents/{inc['id']}/timeline", params={"limit": limit}, headers=auth(u)
    )
    assert res.status_code == 422


def test_TL_TC_13_add_note(client: TestClient, setup) -> None:  # type: ignore[no-untyped-def]
    u, inc = setup
    res = _note(client, u, inc["id"])
    assert res.status_code == 201
    body = res.json()
    assert body["type"] == "NOTE" and body["is_public"] is False
    assert body["payload"]["message"] == "Rolled back v1.2.3"
    assert body["actor"]["id"] == u.id


def test_TL_TC_14_note_by_non_participant(client: TestClient, db: Session, setup) -> None:  # type: ignore[no-untyped-def]
    _, inc = setup
    outsider = make_user(db)
    assert _note(client, outsider, inc["id"]).status_code == 403
    assert _note(client, make_viewer(db), inc["id"]).status_code == 403


@pytest.mark.parametrize("msg", ["", "   ", "x" * 2001])
def test_TL_TC_15_note_limits(client: TestClient, setup, msg: str) -> None:  # type: ignore[no-untyped-def]
    u, inc = setup
    assert _note(client, u, inc["id"], msg).status_code == 422


def test_TL_TC_16_author_deletes_note(client: TestClient, setup) -> None:  # type: ignore[no-untyped-def]
    u, inc = setup
    note = _note(client, u, inc["id"]).json()
    res = client.delete(
        f"/api/v1/incidents/{inc['id']}/timeline/notes/{note['id']}", headers=auth(u)
    )
    assert res.status_code == 204
    entries = timeline(client, u, inc["id"])
    deleted = next(e for e in entries if e["id"] == note["id"])
    assert deleted["is_deleted"] and deleted["payload"]["message"] == "[deleted]"
    assert entries[-1]["type"] == "NOTE_DELETED"
    assert entries[-1]["payload"] == {"deleted_seq": note["seq"]}


def test_TL_TC_17_other_user_cannot_delete(client: TestClient, db: Session, setup) -> None:  # type: ignore[no-untyped-def]
    u, inc = setup
    note = _note(client, u, inc["id"]).json()
    admin = make_admin(db)
    res = client.delete(
        f"/api/v1/incidents/{inc['id']}/timeline/notes/{note['id']}", headers=auth(admin)
    )
    assert res.status_code == 403


def test_TL_TC_18_delete_non_note(client: TestClient, setup) -> None:  # type: ignore[no-untyped-def]
    u, inc = setup
    declared = timeline(client, u, inc["id"])[0]
    res = client.delete(
        f"/api/v1/incidents/{inc['id']}/timeline/notes/{declared['id']}", headers=auth(u)
    )
    assert res.status_code == 422 and res.json()["error"]["code"] == "NOT_A_NOTE"


def test_TL_TC_19_delete_twice(client: TestClient, setup) -> None:  # type: ignore[no-untyped-def]
    u, inc = setup
    note = _note(client, u, inc["id"]).json()
    url = f"/api/v1/incidents/{inc['id']}/timeline/notes/{note['id']}"
    assert client.delete(url, headers=auth(u)).status_code == 204
    assert client.delete(url, headers=auth(u)).status_code == 404


def test_TL_TC_20_no_update_endpoint(client: TestClient, setup) -> None:  # type: ignore[no-untyped-def]
    u, inc = setup
    note = _note(client, u, inc["id"]).json()
    url = f"/api/v1/incidents/{inc['id']}/timeline/notes/{note['id']}"
    assert client.patch(url, json={"message": "x"}, headers=auth(u)).status_code == 405
    assert client.put(url, json={"message": "x"}, headers=auth(u)).status_code == 405


def test_TL_TC_21_postmortem_list_excludes_deleted_notes(client: TestClient, setup) -> None:  # type: ignore[no-untyped-def]
    u, inc = setup
    keep = _note(client, u, inc["id"], "keep").json()
    gone = _note(client, u, inc["id"], "gone").json()
    client.delete(f"/api/v1/incidents/{inc['id']}/timeline/notes/{gone['id']}", headers=auth(u))
    with SessionLocal() as s:
        ids = [e.id for e in timeline_service.list_for_postmortem(s, inc["id"])]
    assert keep["id"] in ids and gone["id"] not in ids
    assert len(ids) == 2  # declared + kept note (deletion marker excluded too)


def test_TL_TC_22_note_on_resolved_incident(client: TestClient, setup) -> None:  # type: ignore[no-untyped-def]
    u, inc = setup
    set_status(client, u, inc, "RESOLVED")
    assert _note(client, u, inc["id"]).status_code == 201


def test_TL_TC_24_description_edit_is_internal(client: TestClient, setup) -> None:  # type: ignore[no-untyped-def]
    u, inc = setup
    client.patch(
        f"/api/v1/incidents/{inc['id']}",
        json={"description": "root cause unknown", "version": 1},
        headers=auth(u),
    )
    client.patch(
        f"/api/v1/incidents/{inc['id']}", json={"title": "New title", "version": 2}, headers=auth(u)
    )
    entries = timeline(client, u, inc["id"])[1:]
    assert [(e["payload"]["field"], e["is_public"]) for e in entries] == [
        ("description", False),
        ("title", True),
    ]


def test_timeline_unknown_incident(client: TestClient, db: Session) -> None:
    u = make_user(db)
    res = client.get("/api/v1/incidents/9999/timeline", headers=auth(u))
    assert res.status_code == 404
