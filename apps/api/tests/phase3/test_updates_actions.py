"""Key UPD-TC, ACT-TC, INC-TC-21..26 (resolve guard) and RT-TC cases."""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.errors import BusinessRuleViolation
from app.core.security import create_access_token
from app.modules.action_items.models import ActionStatus as S
from app.modules.action_items.service import validate_transition
from tests.factories import (
    auth,
    declare,
    make_service,
    make_user,
    make_viewer,
    set_status,
    timeline,
)


@pytest.fixture
def ctx(client: TestClient, db: Session):  # type: ignore[no-untyped-def]
    ic = make_user(db)
    inc = declare(client, ic, service_ids=[make_service(db).id], severity="SEV1")
    return ic, inc


def _post(client, user, inc, msg="Investigating", vis="INTERNAL"):  # type: ignore[no-untyped-def]
    return client.post(
        f"/api/v1/incidents/{inc['id']}/updates",
        json={"message": msg, "visibility": vis},
        headers=auth(user),
    )


def _item(client, user, inc, **kw):  # type: ignore[no-untyped-def]
    body = {"title": "Roll back", "type": "MITIGATION", **kw}
    return client.post(f"/api/v1/incidents/{inc['id']}/action-items", json=body, headers=auth(user))


def test_UPD_TC_01_03_06_permissions_and_visibility(client, db, ctx) -> None:  # type: ignore[no-untyped-def]
    ic, inc = ctx
    assert _post(client, ic, inc).status_code == 201
    assert _post(client, ic, inc, "All good", "PUBLIC").status_code == 201
    resp = make_user(db)
    client.post(f"/api/v1/incidents/{inc['id']}/participants/join", headers=auth(resp))
    assert _post(client, resp, inc).status_code == 403
    viewer = make_viewer(db)
    v = client.get(f"/api/v1/incidents/{inc['id']}/updates", headers=auth(viewer)).json()
    assert v["total"] == 1 and v["items"][0]["visibility"] == "PUBLIC"


def test_UPD_TC_13_post_does_not_bump_version(client, ctx) -> None:  # type: ignore[no-untyped-def]
    ic, inc = ctx
    _post(client, ic, inc)
    cur = client.get(f"/api/v1/incidents/{inc['id']}", headers=auth(ic)).json()
    assert cur["version"] == 1 and cur["last_update_at"] >= inc["last_update_at"]


def test_ACT_TC_04_assign_non_participant_auto_joins(client, db, ctx) -> None:  # type: ignore[no-untyped-def]
    ic, inc = ctx
    c = make_user(db)
    assert _item(client, ic, inc, assignee_id=c.id).status_code == 201
    parts = client.get(f"/api/v1/incidents/{inc['id']}/participants", headers=auth(ic)).json()
    assert c.id in [p["user"]["id"] for p in parts]


def test_ACT_TC_05_08_validation(client, db, ctx) -> None:  # type: ignore[no-untyped-def]
    ic, inc = ctx
    assert _item(client, ic, inc, assignee_id=make_viewer(db).id).status_code == 422
    yesterday = (date.today() - timedelta(days=2)).isoformat()
    assert _item(client, ic, inc, due_date=yesterday).json()["error"]["code"] == "DUE_DATE_IN_PAST"


def test_ACT_TC_17_19_transitions() -> None:
    for frm, to in [(S.DONE, S.CANCELLED), (S.CANCELLED, S.DONE), (S.OPEN, S.OPEN)]:
        with pytest.raises(BusinessRuleViolation):
            validate_transition(frm, to)
    validate_transition(S.DONE, S.OPEN)


def test_INC_TC_21_23_25_resolve_guard(client, ctx) -> None:  # type: ignore[no-untyped-def]
    ic, inc = ctx
    item = _item(client, ic, inc).json()
    _item(client, ic, inc, type="FOLLOW_UP")
    res = set_status(client, ic, inc, "RESOLVED")
    assert res.status_code == 422 and res.json()["error"]["code"] == "OPEN_MITIGATIONS"
    assert (
        set_status(
            client, ic, inc, "RESOLVED", override_open_mitigations=True, reason=""
        ).status_code
        == 422
    )
    ok = set_status(
        client, ic, inc, "RESOLVED", override_open_mitigations=True, reason="impact over"
    )
    assert ok.status_code == 200
    last = [e for e in timeline(client, ic, inc["id"]) if e["type"] == "STATUS_CHANGED"][-1]
    assert last["payload"]["override"] is True
    # TC-24: done mitigations do not block
    set_status(client, ic, inc, "INVESTIGATING")
    client.patch(
        f"/api/v1/action-items/{item['id']}/status", json={"status": "DONE"}, headers=auth(ic)
    )
    assert set_status(client, ic, inc, "RESOLVED").status_code == 200


def test_ACT_TC_26_my_actions(client, db, ctx) -> None:  # type: ignore[no-untyped-def]
    ic, inc = ctx
    _item(client, ic, inc, assignee_id=ic.id)
    done = _item(client, ic, inc, assignee_id=ic.id).json()
    client.patch(
        f"/api/v1/action-items/{done['id']}/status", json={"status": "DONE"}, headers=auth(ic)
    )
    assert len(client.get("/api/v1/me/action-items", headers=auth(ic)).json()) == 1


def test_RT_TC_01_02_06_08_realtime(client, db, ctx) -> None:  # type: ignore[no-untyped-def]
    ic, inc = ctx
    with client.websocket_connect(f"/ws/incidents/{inc['id']}") as ws:
        msg = ws.receive()
        assert msg["type"] == "websocket.close" and msg["code"] == 4401
    viewer = make_viewer(db)
    vtoken = create_access_token(viewer.id, viewer.role.value)
    rtoken = create_access_token(ic.id, ic.role.value)
    with (
        client.websocket_connect(f"/ws/incidents/{inc['id']}?token={rtoken}") as ws_r,
        client.websocket_connect(f"/ws/incidents/{inc['id']}?token={vtoken}") as ws_v,
    ):
        _post(client, ic, inc, "internal only")
        set_status(client, ic, inc, "IDENTIFIED")
        r1, r2 = ws_r.receive_json(), ws_r.receive_json()
        assert [r1["type"], r2["type"]] == ["STATUS_UPDATE_POSTED", "STATUS_CHANGED"]
        v1 = ws_v.receive_json()
        assert v1["type"] == "STATUS_CHANGED"  # internal update filtered for viewer
