"""WebSocket endpoint for real-time agent run status updates."""

from __future__ import annotations

import asyncio
from collections import defaultdict

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import select

from backend.core.database import async_session_factory
from backend.models.agent_run import AgentRun

router = APIRouter()


class RunStatusManager:
    """Manages WebSocket connections grouped by run_id."""

    def __init__(self) -> None:
        self._connections: dict[str, list[WebSocket]] = defaultdict(list)

    async def connect(self, run_id: str, ws: WebSocket) -> None:
        await ws.accept()
        self._connections[run_id].append(ws)

    def disconnect(self, run_id: str, ws: WebSocket) -> None:
        self._connections[run_id].remove(ws)
        if not self._connections[run_id]:
            del self._connections[run_id]

    async def broadcast(self, run_id: str, data: dict) -> None:
        for ws in self._connections.get(run_id, []):
            await ws.send_json(data)


manager = RunStatusManager()


async def _poll_run_status(run_id: str, ws: WebSocket) -> None:
    """Poll the DB for status changes and push updates over the WebSocket."""
    last_status: str | None = None

    while True:
        async with async_session_factory() as session:
            result = await session.execute(select(AgentRun).where(AgentRun.id == run_id))
            run = result.scalar_one_or_none()

        if not run:
            await ws.send_json({"error": "run_not_found", "run_id": run_id})
            break

        if run.status != last_status:
            last_status = run.status
            payload = {
                "run_id": run.id,
                "crew_name": run.crew_name,
                "status": run.status,
                "started_at": run.started_at.isoformat() if run.started_at else None,
                "completed_at": run.completed_at.isoformat() if run.completed_at else None,
                "duration_seconds": run.duration_seconds,
                "error_message": run.error_message,
            }
            await ws.send_json(payload)

        if run.status in ("completed", "failed"):
            break

        await asyncio.sleep(2)


@router.websocket("/ws/runs/{run_id}")
async def run_status_ws(websocket: WebSocket, run_id: str) -> None:
    await manager.connect(run_id, websocket)
    try:
        await _poll_run_status(run_id, websocket)
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(run_id, websocket)
