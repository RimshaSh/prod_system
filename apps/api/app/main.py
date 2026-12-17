"""FastAPI application factory."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import models as _models  # noqa: F401  (register all models)
from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.modules.action_items.router import router as action_items_router
from app.modules.auth.router import router as auth_router
from app.modules.incidents.router import router as incidents_router
from app.modules.participants.router import router as participants_router
from app.modules.realtime.router import router as realtime_router
from app.modules.services.router import router as services_router
from app.modules.status_updates.router import router as status_updates_router
from app.modules.timeline.router import router as timeline_router
from app.modules.users.router import router as users_router
from app.wiring import register_all


def create_app() -> FastAPI:
    settings = get_settings()
    register_all()
    app = FastAPI(
        title="Incident Management API",
        version="0.1.0",
        docs_url="/docs",
        openapi_url="/openapi.json",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_exception_handlers(app)

    @app.get("/api/v1/health", tags=["health"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    for r in (
        auth_router,
        users_router,
        services_router,
        incidents_router,
        participants_router,
        timeline_router,
        status_updates_router,
        action_items_router,
        realtime_router,
    ):
        app.include_router(r)

    return app


app = create_app()
