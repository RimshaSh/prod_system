from __future__ import annotations

from fastapi import APIRouter, Cookie, Depends, Response, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.deps import get_current_user
from app.core.ratelimit import login_limiter
from app.modules.auth import service
from app.modules.auth.schemas import LoginIn, RegisterIn, TokenOut
from app.modules.users.models import User
from app.modules.users.schemas import UserOut

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

COOKIE_NAME = "refresh_token"
COOKIE_PATH = "/api/v1/auth"


def _set_refresh_cookie(response: Response, raw: str) -> None:
    s = get_settings()
    response.set_cookie(
        COOKIE_NAME,
        raw,
        max_age=s.JWT_REFRESH_TTL_DAYS * 86400,
        httponly=True,
        samesite="lax",
        secure=s.ENV == "prod",
        path=COOKIE_PATH,
    )


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(data: RegisterIn, db: Session = Depends(get_db)) -> User:
    user = service.register(db, data)
    db.commit()
    return user


@router.post("/login", response_model=TokenOut, dependencies=[Depends(login_limiter)])
def login(data: LoginIn, response: Response, db: Session = Depends(get_db)) -> TokenOut:
    user = service.authenticate(db, data.email, data.password)
    access, raw = service.issue_tokens(db, user)
    db.commit()
    _set_refresh_cookie(response, raw)
    return TokenOut(access_token=access, user=UserOut.model_validate(user))


@router.post("/refresh", response_model=TokenOut)
def refresh(
    response: Response,
    refresh_token: str | None = Cookie(default=None),
    db: Session = Depends(get_db),
) -> TokenOut:
    user, access, raw = service.rotate_refresh(db, refresh_token)
    db.commit()
    _set_refresh_cookie(response, raw)
    return TokenOut(access_token=access, user=UserOut.model_validate(user))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    response: Response,
    refresh_token: str | None = Cookie(default=None),
    db: Session = Depends(get_db),
) -> Response:
    service.revoke(db, refresh_token)
    db.commit()
    response.status_code = status.HTTP_204_NO_CONTENT
    response.delete_cookie(COOKIE_NAME, path=COOKIE_PATH)
    return response


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> User:
    return user
