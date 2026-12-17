"""Test data helpers. They write directly through the ORM and commit, so the API sees the data."""

from __future__ import annotations

import itertools
from typing import TYPE_CHECKING

from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.modules.users.models import Team, User, UserRole

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from httpx import Response

    from app.modules.services.models import Service

DEFAULT_PASSWORD = "Passw0rd!"
_seq = itertools.count(1)


def make_user(
    db: Session,
    *,
    email: str | None = None,
    name: str | None = None,
    role: UserRole = UserRole.RESPONDER,
    password: str = DEFAULT_PASSWORD,
    active: bool = True,
) -> User:
    n = next(_seq)
    user = User(
        email=(email or f"user{n}@example.com").lower(),
        name=name or f"User {n}",
        password_hash=hash_password(password),
        role=role,
        is_active=active,
    )
    db.add(user)
    db.commit()
    return user


def make_admin(db: Session, **kw: object) -> User:
    return make_user(db, role=UserRole.ADMIN, **kw)  # type: ignore[arg-type]


def make_viewer(db: Session, **kw: object) -> User:
    return make_user(db, role=UserRole.VIEWER, **kw)  # type: ignore[arg-type]


def make_team(db: Session, name: str | None = None) -> Team:
    team = Team(name=name or f"Team {next(_seq)}")
    db.add(team)
    db.commit()
    return team


def token_for(user: User) -> str:
    return create_access_token(user.id, user.role.value)


def auth(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {token_for(user)}"}


# ---------------------------------------------------------------------------
# Phase 2 helpers
# ---------------------------------------------------------------------------
def make_service(
    db: Session, name: str | None = None, *, archived: bool = False, tier: int = 2
) -> Service:
    from app.modules.services.models import Service

    svc = Service(name=name or f"svc-{next(_seq)}", tier=tier, is_archived=archived)
    db.add(svc)
    db.commit()
    return svc


def declare(
    client: TestClient,
    user: User,
    *,
    service_ids: list[int],
    severity: str = "SEV2",
    title: str = "Checkout is down",
    description: str = "",
) -> dict:  # type: ignore[type-arg]
    res = client.post(
        "/api/v1/incidents",
        json={
            "title": title,
            "description": description,
            "severity": severity,
            "service_ids": service_ids,
        },
        headers=auth(user),
    )
    assert res.status_code == 201, res.text
    return res.json()  # type: ignore[no-any-return]


def set_status(
    client: TestClient,
    user: User,
    incident: dict,
    status: str,
    **extra: object,  # type: ignore[type-arg]
) -> Response:
    cur = client.get(f"/api/v1/incidents/{incident['id']}", headers=auth(user)).json()
    return client.patch(
        f"/api/v1/incidents/{incident['id']}/status",
        json={"status": status, "version": cur["version"], **extra},
        headers=auth(user),
    )


def timeline(client: TestClient, user: User, incident_id: int, **params: object) -> list[dict]:  # type: ignore[type-arg]
    res = client.get(f"/api/v1/incidents/{incident_id}/timeline", params=params, headers=auth(user))
    assert res.status_code == 200, res.text
    return res.json()  # type: ignore[no-any-return]
