"""WebSocket used by Live Shield: one captured frame in, one verdict (and at most one protected frame) out."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from starlette.concurrency import run_in_threadpool

from app.core.errors import NotFound
from app.core.security import token_valid
from app.services.live.shield import LiveShield
from app.services.store import get_store

router = APIRouter()


@router.websocket("/api/v1/live")
async def live(ws: WebSocket) -> None:
    await ws.accept()
    try:
        hello = await asyncio.wait_for(ws.receive_json(), 5)
        if not isinstance(hello, dict) or not token_valid(str(hello.get("token"))):
            await ws.close(1008)
            return
        shield = LiveShield(get_store().policy(str(hello.get("policy_id", "default"))))
        await ws.send_json({"type": "ready"})
        while True:
            result = await run_in_threadpool(shield.process, await ws.receive_bytes())
            await ws.send_json({"type": "frame" if result.frame else "blocked", "reason": result.reason,
                                "masked": result.masked, "reused": result.reused, "analysis_ms": result.analysis_ms})
            if result.frame:
                await ws.send_bytes(result.frame)
    except WebSocketDisconnect:
        return
    except (TimeoutError, NotFound, KeyError, ValueError):
        await ws.close(1008)
