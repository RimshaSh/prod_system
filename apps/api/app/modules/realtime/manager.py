"""WebSocket connection manager and broadcaster (realtime spec).

Rooms live in-process, so v1 supports a single API instance (RT-R7). Broadcasts come from
sync request threads after commit and are handed to the event loop with
``run_coroutine_threadsafe``. They never block or raise into the request (RT-R4).
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any

from fastapi import WebSocket

log = logging.getLogger(__name__)


@dataclass(eq=False)
class Conn:
    ws: WebSocket
    is_viewer: bool


@dataclass
class ConnectionManager:
    rooms: dict[int, set[Conn]] = field(default_factory=dict)
    global_conns: set[Conn] = field(default_factory=set)
    loop: asyncio.AbstractEventLoop | None = None

    def bind_loop(self) -> None:
        self.loop = asyncio.get_running_loop()

    def join(self, incident_id: int, conn: Conn) -> None:
        self.rooms.setdefault(incident_id, set()).add(conn)

    def leave(self, incident_id: int, conn: Conn) -> None:
        room = self.rooms.get(incident_id)
        if room:
            room.discard(conn)
            if not room:
                self.rooms.pop(incident_id, None)

    async def _send_all(self, conns: set[Conn], message: dict[str, Any], public: bool) -> None:
        for conn in list(conns):
            if conn.is_viewer and not public:
                continue  # RT-R2: viewers get public events only
            try:
                await conn.ws.send_json(message)
            except Exception:  # RT-R4: drop the dead socket, keep going
                conns.discard(conn)

    async def broadcast(self, incident_id: int, entry: dict[str, Any], public: bool) -> None:
        await self._send_all(
            self.rooms.get(incident_id, set()), {"kind": "timeline", **entry}, public
        )
        await self._send_all(
            self.global_conns,
            {"kind": "incident_changed", "incident_id": incident_id, "type": entry.get("type")},
            public,
        )

    def publish_threadsafe(self, incident_id: int, entry: dict[str, Any], public: bool) -> None:
        if self.loop is None or self.loop.is_closed():
            return
        try:
            asyncio.run_coroutine_threadsafe(self.broadcast(incident_id, entry, public), self.loop)
        except Exception:
            log.exception("realtime broadcast scheduling failed")


manager = ConnectionManager()
