from __future__ import annotations

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect

from ..db.models import BabyCaregiver
from ..security import decode_token

router = APIRouter()


@router.websocket("/ws/babies/{baby_id}")
async def baby_ws(ws: WebSocket, baby_id: int, token: str = "") -> None:
    """Live stream for one baby. Auth: ?token=<JWT> (browsers/RN cannot set WS headers)."""
    try:
        user_id = decode_token(token)
    except HTTPException:
        await ws.close(code=4401)
        return
    with ws.app.state.db.session() as db:
        if db.get(BabyCaregiver, (baby_id, user_id)) is None:
            await ws.close(code=4404)
            return
    await ws.accept()
    mgr = ws.app.state.ws
    await mgr.join(baby_id, ws)
    try:
        await ws.send_json({"event": "hello", "baby_id": baby_id, "data": {}})
        while True:
            if (await ws.receive_text()) == "ping":
                await ws.send_json({"event": "pong", "baby_id": baby_id, "data": {}})
    except WebSocketDisconnect:
        pass
    finally:
        await mgr.leave(baby_id, ws)
