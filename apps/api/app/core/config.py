"""Application settings loaded from environment variables / .env (core spec §2.1)."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = "postgresql+psycopg://incident:incident@localhost:5433/incident"
    JWT_SECRET: str = Field(..., description="HS256 signing secret, at least 32 characters")
    JWT_ACCESS_TTL_MIN: int = 15
    JWT_REFRESH_TTL_DAYS: int = 7
    CORS_ORIGINS: str = "http://localhost:5173"
    STALE_UPDATE_MINUTES_SEV12: int = 30
    BCRYPT_ROUNDS: int = 12
    ENV: Literal["dev", "test", "prod"] = "dev"

    @field_validator("JWT_SECRET")
    @classmethod
    def _secret_strength(cls, v: str) -> str:
        if len(v) < 32:
            raise ValueError("JWT_SECRET must be at least 32 characters")
        return v

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
