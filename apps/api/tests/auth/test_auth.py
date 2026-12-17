"""AUTH-TC-* (modules/auth/test-cases.md). AUTH-TC-21/22 are frontend tests."""

from __future__ import annotations

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import SessionLocal, utcnow
from app.core.security import hash_refresh_token
from app.modules.auth.models import RefreshToken
from app.modules.users.models import User
from tests.factories import DEFAULT_PASSWORD, auth, make_user

REG = "/api/v1/auth/register"
LOGIN = "/api/v1/auth/login"
REFRESH = "/api/v1/auth/refresh"
LOGOUT = "/api/v1/auth/logout"


def _register(client: TestClient, email: str = "a@x.com", **kw: str):  # type: ignore[no-untyped-def]
    body = {"email": email, "name": "Alice", "password": "Passw0rd!", **kw}
    return client.post(REG, json=body)


def _login(client: TestClient, email: str, password: str = DEFAULT_PASSWORD):  # type: ignore[no-untyped-def]
    return client.post(LOGIN, json={"email": email, "password": password})


def _tokens(user_id: int) -> list[RefreshToken]:
    with SessionLocal() as s:
        return list(s.scalars(select(RefreshToken).where(RefreshToken.user_id == user_id)))


# --- register -----------------------------------------------------------------
def test_AUTH_TC_01_register_success(client: TestClient, db: Session) -> None:
    make_user(db)  # not the first user
    res = _register(client)
    assert res.status_code == 201
    body = res.json()
    assert body["role"] == "RESPONDER"
    assert body["email"] == "a@x.com"
    assert "password" not in body and "password_hash" not in body


def test_AUTH_TC_02_first_user_becomes_admin(client: TestClient) -> None:
    assert _register(client).json()["role"] == "ADMIN"
    assert _register(client, email="b@x.com").json()["role"] == "RESPONDER"


def test_AUTH_TC_03_duplicate_email_case_insensitive(client: TestClient) -> None:
    assert _register(client, email="a@x.com").status_code == 201
    res = _register(client, email="  A@X.com ")
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "EMAIL_TAKEN"


@pytest.mark.parametrize("pw", ["short1", "allletters", "12345678"])
def test_AUTH_TC_04_weak_password_rejected(client: TestClient, pw: str) -> None:
    assert _register(client, password=pw).status_code == 422


def test_AUTH_TC_05_password_too_long(client: TestClient) -> None:
    assert _register(client, password="a1" * 64 + "b").status_code == 422  # 129 chars
    assert _register(client, password="a1" * 64).status_code == 201  # exactly 128 chars


def test_AUTH_TC_06_invalid_email(client: TestClient) -> None:
    assert _register(client, email="not-an-email").status_code == 422


def test_AUTH_TC_07_blank_name(client: TestClient) -> None:
    assert _register(client, name="   ").status_code == 422


# --- login --------------------------------------------------------------------
def test_AUTH_TC_08_login_success(client: TestClient, db: Session) -> None:
    user = make_user(db)
    res = _login(client, user.email)
    assert res.status_code == 200
    assert res.json()["access_token"]
    assert res.json()["user"]["id"] == user.id
    cookie = res.headers["set-cookie"].lower()
    assert "refresh_token=" in cookie and "httponly" in cookie and "path=/api/v1/auth" in cookie


def test_AUTH_TC_09_login_wrong_password(client: TestClient, db: Session) -> None:
    user = make_user(db)
    res = _login(client, user.email, "WrongPass1")
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_AUTH_TC_10_login_unknown_email_same_response(client: TestClient, db: Session) -> None:
    user = make_user(db)
    wrong_pw = _login(client, user.email, "WrongPass1").json()
    unknown = _login(client, "ghost@x.com", "WrongPass1").json()
    assert unknown == wrong_pw


def test_AUTH_TC_11_login_email_case_insensitive(client: TestClient, db: Session) -> None:
    make_user(db, email="a@x.com")
    assert _login(client, "  A@X.COM ").status_code == 200


def test_AUTH_TC_12_deactivated_user_login(client: TestClient, db: Session) -> None:
    user = make_user(db, active=False)
    res = _login(client, user.email)
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "ACCOUNT_DISABLED"


# --- refresh ------------------------------------------------------------------
def test_AUTH_TC_13_refresh_rotates(client: TestClient, db: Session) -> None:
    user = make_user(db)
    _login(client, user.email)
    old_cookie = client.cookies.get("refresh_token")
    res = client.post(REFRESH)
    assert res.status_code == 200
    assert res.json()["access_token"]
    new_cookie = client.cookies.get("refresh_token")
    assert new_cookie and new_cookie != old_cookie
    toks = {t.token_hash: t for t in _tokens(user.id)}
    assert toks[hash_refresh_token(old_cookie)].revoked_at is not None  # type: ignore[arg-type]
    assert toks[hash_refresh_token(new_cookie)].revoked_at is None


def test_AUTH_TC_14_refresh_reuse_detection(client: TestClient, db: Session) -> None:
    user = make_user(db)
    _login(client, user.email)
    token_a = client.cookies.get("refresh_token")
    assert client.post(REFRESH).status_code == 200  # A -> B
    client.cookies.clear()
    res = client.post(REFRESH, cookies={"refresh_token": token_a})  # type: ignore[dict-item]
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "REFRESH_TOKEN_REUSED"
    assert all(t.revoked_at is not None for t in _tokens(user.id))  # B revoked too


def test_AUTH_TC_15_refresh_expired(client: TestClient, db: Session) -> None:
    user = make_user(db)
    _login(client, user.email)
    with SessionLocal() as s:
        for t in s.scalars(select(RefreshToken)):
            t.expires_at = utcnow() - timedelta(seconds=1)
        s.commit()
    res = client.post(REFRESH)
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "REFRESH_TOKEN_EXPIRED"


def test_AUTH_TC_16_refresh_without_cookie(client: TestClient) -> None:
    assert client.post(REFRESH).status_code == 401


def test_AUTH_TC_17_refresh_deactivated_user(client: TestClient, db: Session) -> None:
    user = make_user(db)
    _login(client, user.email)
    with SessionLocal() as s:
        u = s.get(User, user.id)
        assert u is not None
        u.is_active = False
        s.commit()
    assert client.post(REFRESH).status_code == 401


def test_AUTH_TC_18_logout_revokes(client: TestClient, db: Session) -> None:
    user = make_user(db)
    _login(client, user.email)
    cookie = client.cookies.get("refresh_token")
    assert client.post(LOGOUT).status_code == 204
    res = client.post(REFRESH, cookies={"refresh_token": cookie})  # type: ignore[dict-item]
    assert res.status_code == 401


def test_AUTH_TC_19_me(client: TestClient, db: Session) -> None:
    user = make_user(db, email="me@x.com")
    res = client.get("/api/v1/auth/me", headers=auth(user))
    assert res.status_code == 200
    assert res.json()["email"] == "me@x.com"
    assert res.json()["role"] == "RESPONDER"


def test_AUTH_TC_20_login_rate_limit(client: TestClient, db: Session) -> None:
    user = make_user(db)
    codes = [_login(client, user.email, "WrongPass1").status_code for _ in range(11)]
    assert codes[:10] == [401] * 10
    assert codes[10] == 429
    assert _login(client, user.email).status_code == 429  # even correct creds are throttled


def test_logout_without_cookie_is_noop(client: TestClient) -> None:
    assert client.post(LOGOUT).status_code == 204
