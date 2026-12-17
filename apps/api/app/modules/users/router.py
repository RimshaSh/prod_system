from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user, require_admin
from app.core.pagination import Page, PageParams, page_params
from app.modules.users import service
from app.modules.users.models import Team, User, UserRole
from app.modules.users.schemas import RoleChange, TeamIn, TeamOut, UserOut

router = APIRouter(prefix="/api/v1", tags=["users"])


@router.get("/users", response_model=Page[UserOut])
def list_users(
    q: str | None = Query(None, max_length=100),
    role: UserRole | None = None,
    is_active: bool | None = None,
    params: PageParams = Depends(page_params),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Page[UserOut]:
    items, total = service.list_users(db, params, q, role, is_active)
    return Page[UserOut](
        items=[UserOut.model_validate(u) for u in items],
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


@router.get("/users/{user_id}", response_model=UserOut)
def get_user(
    user_id: int, _: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> User:
    return service.get_user(db, user_id)


@router.patch("/users/{user_id}/role", response_model=UserOut)
def change_role(
    user_id: int,
    body: RoleChange,
    actor: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> User:
    user = service.change_role(db, actor, user_id, body.role)
    db.commit()
    return user


@router.post("/users/{user_id}/deactivate", response_model=UserOut)
def deactivate(
    user_id: int, actor: User = Depends(require_admin), db: Session = Depends(get_db)
) -> User:
    user = service.deactivate(db, actor, user_id)
    db.commit()
    return user


@router.post("/users/{user_id}/activate", response_model=UserOut)
def activate(user_id: int, _: User = Depends(require_admin), db: Session = Depends(get_db)) -> User:
    user = service.activate(db, user_id)
    db.commit()
    return user


@router.get("/teams", response_model=list[TeamOut])
def list_teams(_: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[Team]:
    return service.list_teams(db)


@router.post("/teams", response_model=TeamOut, status_code=status.HTTP_201_CREATED)
def create_team(
    body: TeamIn, _: User = Depends(require_admin), db: Session = Depends(get_db)
) -> Team:
    team = service.create_team(db, body.name)
    db.commit()
    return team
