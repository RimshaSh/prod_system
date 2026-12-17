from __future__ import annotations

import asyncio
import contextlib

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from app.core.db import SessionLocal
from app.core.deps import user_from_token
from app.core.errors import Unauthorized
from app.core.events import Phase, bus
from app.modules.incidents.models import Incident
from app.modules.realtime.manager import Conn, manager
from app.modules.timeline.events import TimelineEntryRecorded
from app.modules.users.models import UserRole

router = APIRouter(tags=["realtime"])

PING_SECONDS = 25


def _authenticate(token: str | None, incident_id: int | None) -> tuple[bool, int]:
    """Returns (is_viewer, close_code). close_code is 0 when the connection is allowed."""
    if not token:
        return False, 4401
    with SessionLocal() as s:
        try:
            user = user_from_token(s, token)
        except Unauthorized:
            return False, 4401
        if incident_id is not None and s.get(Incident, incident_id) is None:
            return False, 4404
        return user.role == UserRole.VIEWER, 0


async def _serve(ws: WebSocket, conn: Conn) -> None:
    async def pinger() -> None:
        while True:
            await asyncio.sleep(PING_SECONDS)
            await ws.send_json({"kind": "ping"})

    task = asyncio.create_task(pinger())
    try:
        while True:
            await ws.receive_text()  # pong or anything else keeps the connection alive
    except WebSocketDisconnect:
        pass
    finally:
        task.cancel()
        with contextlib.suppress(BaseException):
            await task


@router.websocket("/ws/incidents/{incident_id}")
async def incident_socket(ws: WebSocket, incident_id: int, token: str | None = None) -> None:
    manager.bind_loop()
    await ws.accept()
    is_viewer, code = await asyncio.to_thread(_authenticate, token, incident_id)
    if code:
        await ws.close(code=code)
        return
    conn = Conn(ws=ws, is_viewer=is_viewer)
    manager.join(incident_id, conn)
    try:
        await _serve(ws, conn)
    finally:
        manager.leave(incident_id, conn)


@router.websocket("/ws/global")
async def global_socket(ws: WebSocket, token: str | None = None) -> None:
    manager.bind_loop()
    await ws.accept()
    is_viewer, code = await asyncio.to_thread(_authenticate, token, None)
    if code:
        await ws.close(code=code)
        return
    conn = Conn(ws=ws, is_viewer=is_viewer)
    manager.global_conns.add(conn)
    try:
        await _serve(ws, conn)
    finally:
        manager.global_conns.discard(conn)


def _on_entry(session: Session, event: TimelineEntryRecorded) -> None:
    if event.incident_id is not None:
        manager.publish_threadsafe(event.incident_id, event.entry, event.is_public)


_registered = False


def register_subscribers() -> None:
    global _registered
    if not _registered:
        bus.subscribe(TimelineEntryRecorded, _on_entry, Phase.AFTER_COMMIT)
        _registered = True
