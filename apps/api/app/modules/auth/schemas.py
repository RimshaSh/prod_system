from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, EmailStr, StringConstraints, field_validator

from app.modules.users.schemas import Name, UserOut

Email = Annotated[EmailStr, StringConstraints(strip_whitespace=True, to_lower=True)]


class RegisterIn(BaseModel):
    email: Email
    name: Name
    password: str

    @field_validator("email", mode="before")
    @classmethod
    def _norm_email(cls, v: object) -> object:
        return v.strip().lower() if isinstance(v, str) else v

    @field_validator("password")
    @classmethod
    def _password_policy(cls, v: str) -> str:
        if not 8 <= len(v) <= 128:
            raise ValueError("Password must be 8-128 characters")
        if not any(c.isalpha() for c in v) or not any(c.isdigit() for c in v):
            raise ValueError("Password must contain at least one letter and one digit")
        return v


class LoginIn(BaseModel):
    email: str
    password: str

    @field_validator("email")
    @classmethod
    def _norm_email(cls, v: str) -> str:
        return v.strip().lower()


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut
