"""Integration tests for the WebSocket run-status endpoint."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from backend.api.app import create_app


@pytest.fixture()
def app():
    return create_app()


@pytest.fixture()
def client(app):
    return TestClient(app)


def _fake_session_cm(run_sequence):
    """Build an async_session_factory() replacement that yields AgentRuns in sequence.

    Each `async with async_session_factory() as session` call returns the next
    mock AgentRun so the poll loop sees a state transition.
    """
    calls = {"i": 0}

    class _Ctx:
        async def __aenter__(self):
            idx = min(calls["i"], len(run_sequence) - 1)
            calls["i"] += 1
            run = run_sequence[idx]

            mock_result = MagicMock()
            mock_result.scalar_one_or_none.return_value = run

            session = AsyncMock()
            session.execute = AsyncMock(return_value=mock_result)
            return session

        async def __aexit__(self, *args):
            return False

    def factory():
        return _Ctx()

    return factory


def _make_run(status: str):
    run = MagicMock()
    run.id = "run-ws-1"
    run.crew_name = "triage"
    run.status = status
    run.started_at = None
    run.completed_at = None
    run.duration_seconds = None
    run.error_message = None
    return run


def test_ws_streams_status_transitions(client):
    """Client receives updates as run transitions queued → running → completed."""
    sequence = [_make_run("queued"), _make_run("running"), _make_run("completed")]
    fake_factory = _fake_session_cm(sequence)

    # Remove the sleep between polls so the test finishes instantly
    async def _no_sleep(*_args, **_kwargs):
        return None

    with (
        patch("backend.api.routes.ws.async_session_factory", fake_factory),
        patch("backend.api.routes.ws.asyncio.sleep", _no_sleep),
    ):
        with client.websocket_connect("/ws/runs/run-ws-1") as ws:
            msg1 = ws.receive_json()
            msg2 = ws.receive_json()
            msg3 = ws.receive_json()

    assert msg1["status"] == "queued"
    assert msg2["status"] == "running"
    assert msg3["status"] == "completed"
    assert msg1["run_id"] == "run-ws-1"
    assert msg1["crew_name"] == "triage"


def test_ws_run_not_found(client):
    """Missing run sends an error payload and closes."""

    class _NoneCtx:
        async def __aenter__(self):
            mock_result = MagicMock()
            mock_result.scalar_one_or_none.return_value = None
            session = AsyncMock()
            session.execute = AsyncMock(return_value=mock_result)
            return session

        async def __aexit__(self, *args):
            return False

    def factory():
        return _NoneCtx()

    with patch("backend.api.routes.ws.async_session_factory", factory):
        with client.websocket_connect("/ws/runs/missing") as ws:
            msg = ws.receive_json()

    assert msg["error"] == "run_not_found"
    assert msg["run_id"] == "missing"
