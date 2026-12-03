"""WebSocket fan-out per baby: live readings, analyses, device status and alerts."""
from __future__ import annotations

import asyncio
import logging
from collections import defaultdict
from typing import Any

from fastapi import WebSocket

log = logging.getLogger(__name__)


class ConnectionManager:
    def __init__(self) -> None:
        self._rooms: dict[int, set[WebSocket]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def join(self, baby_id: int, ws: WebSocket) -> None:
        async with self._lock:
            self._rooms[baby_id].add(ws)

    async def leave(self, baby_id: int, ws: WebSocket) -> None:
        async with self._lock:
            self._rooms[baby_id].discard(ws)

    async def broadcast(self, baby_id: int, event: str, data: Any) -> None:
        msg = {"event": event, "baby_id": baby_id, "data": data}
        for ws in list(self._rooms.get(baby_id, ())):
            try:
                await ws.send_json(msg)
            except Exception:
                await self.leave(baby_id, ws)

    def count(self, baby_id: int) -> int:
        return len(self._rooms.get(baby_id, ()))
