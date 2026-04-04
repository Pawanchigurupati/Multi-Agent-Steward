"""Integration tests for FastAPI API endpoints.

Uses httpx AsyncClient against the FastAPI app with overridden DB dependencies
to avoid requiring a live PostgreSQL instance during CI.
"""

from __future__ import annotations

from datetime import timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from backend.api.app import create_app
from backend.core.security import create_access_token

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

TENANT_A = "tenant-aaa"
USER_A = "user-001"


def _make_token(role: str = "operator", tenant_id: str = TENANT_A, user_id: str = USER_A) -> str:
    return create_access_token(user_id=user_id, tenant_id=tenant_id, role=role)


def _auth_header(role: str = "operator") -> dict[str, str]:
    return {"Authorization": f"Bearer {_make_token(role=role)}"}


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def app():
    """Create a fresh FastAPI app for each test."""
    return create_app()


@pytest.fixture()
async def client(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


# ---------------------------------------------------------------------------
# Health endpoints (no auth)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_health(client: AsyncClient) -> None:
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


# ---------------------------------------------------------------------------
# Auth: no token → 403
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_no_auth_returns_401(client: AsyncClient) -> None:
    resp = await client.get("/api/v1/incidents")
    assert resp.status_code == 401


# ---------------------------------------------------------------------------
# Auth: expired token → 401
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_expired_token_returns_401(client: AsyncClient) -> None:
    token = create_access_token(
        user_id=USER_A,
        tenant_id=TENANT_A,
        role="operator",
        expires_delta=timedelta(seconds=-1),
    )
    resp = await client.get(
        "/api/v1/incidents",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 401


# ---------------------------------------------------------------------------
# RBAC: viewer cannot create incidents
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_viewer_cannot_create_incident(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/incidents",
        json={
            "title": "Test incident",
            "description": "Testing",
            "source": "manual",
            "priority": "P3",
        },
        headers=_auth_header(role="viewer"),
    )
    assert resp.status_code == 403
    assert "Permission denied" in resp.json()["detail"]


# ---------------------------------------------------------------------------
# RBAC: viewer cannot trigger agents
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_viewer_cannot_dispatch_crew(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/crews/dispatch",
        json={"crew_name": "triage", "input_data": {}},
        headers=_auth_header(role="viewer"),
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# Crew dispatch: invalid crew name → 400
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_dispatch_invalid_crew(client: AsyncClient, app) -> None:
    mock_session = AsyncMock()

    async def fake_tenant_session():
        yield mock_session

    from backend.api.middleware.tenant import get_tenant_session

    app.dependency_overrides[get_tenant_session] = fake_tenant_session

    resp = await client.post(
        "/api/v1/crews/dispatch",
        json={"crew_name": "nonexistent"},
        headers=_auth_header(role="operator"),
    )
    assert resp.status_code == 400
    assert "Unknown crew" in resp.json()["detail"]

    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# Crew dispatch: valid crew → 202 (mock DB + Celery)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_dispatch_valid_crew(client: AsyncClient, app) -> None:
    """Valid dispatch returns 202 with a run_id."""
    mock_run = MagicMock()
    mock_run.id = "run-123"
    mock_run.crew_name = "triage"
    mock_run.status = "queued"

    mock_session = AsyncMock()
    mock_session.add = MagicMock()
    mock_session.commit = AsyncMock()
    mock_session.refresh = AsyncMock(side_effect=lambda r: setattr(r, "id", "run-123"))

    async def fake_tenant_session():
        yield mock_session

    from backend.api.middleware.tenant import get_tenant_session

    app.dependency_overrides[get_tenant_session] = fake_tenant_session

    with patch("backend.api.routes.crews.execute_crew") as mock_task:
        mock_task.delay = MagicMock()
        resp = await client.post(
            "/api/v1/crews/dispatch",
            json={"crew_name": "triage", "input_data": {"incident_id": "inc-1"}},
            headers=_auth_header(role="operator"),
        )

    assert resp.status_code == 202
    data = resp.json()
    assert data["crew_name"] == "triage"
    assert data["status"] == "queued"
    assert "run_id" in data

    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# Change request: approve flow validation
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Crew dispatch: end-to-end with Celery eager mode
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_dispatch_runs_crew_eagerly(client: AsyncClient, app) -> None:
    """With task_always_eager=True, dispatch runs the Celery task synchronously
    and updates the AgentRun to 'completed'."""
    from backend.tasks.celery_app import celery

    # Shared fake "DB" state between async and sync sessions
    run_state: dict[str, MagicMock] = {}
    run_id = "run-eager-1"

    # Async session used by the dispatch endpoint
    def _create_run_on_refresh(r):
        r.id = run_id
        r.status = "queued"
        r.started_at = None
        r.completed_at = None
        r.duration_seconds = None
        run_state[run_id] = r

    mock_async_session = AsyncMock()
    mock_async_session.add = MagicMock(side_effect=lambda r: None)
    mock_async_session.commit = AsyncMock()
    mock_async_session.refresh = AsyncMock(side_effect=_create_run_on_refresh)

    async def fake_tenant_session():
        yield mock_async_session

    from backend.api.middleware.tenant import get_tenant_session

    app.dependency_overrides[get_tenant_session] = fake_tenant_session

    # Sync session used inside the Celery task
    class _FakeSyncSession:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def get(self, model, rid):
            return run_state.get(rid)

        def commit(self):
            pass

    # Enable eager mode + patch sync session factory
    celery.conf.task_always_eager = True
    celery.conf.task_eager_propagates = True
    try:
        with patch("backend.tasks.crews.sync_session_factory", _FakeSyncSession):
            resp = await client.post(
                "/api/v1/crews/dispatch",
                json={"crew_name": "triage", "input_data": {"incident_id": "inc-7"}},
                headers=_auth_header(role="operator"),
            )
    finally:
        celery.conf.task_always_eager = False
        celery.conf.task_eager_propagates = False

    assert resp.status_code == 202
    # After eager execution, the run should have transitioned to completed
    final_run = run_state[run_id]
    assert final_run.status == "completed"
    assert final_run.output_data["status"] == "completed"
    assert final_run.started_at is not None
    assert final_run.completed_at is not None
    assert final_run.duration_seconds is not None

    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_approve_nonexistent_change_returns_404(client: AsyncClient, app) -> None:
    mock_session = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_session.execute = AsyncMock(return_value=mock_result)

    async def fake_tenant_session():
        yield mock_session

    from backend.api.middleware.tenant import get_tenant_session

    app.dependency_overrides[get_tenant_session] = fake_tenant_session

    resp = await client.post(
        "/api/v1/changes/change-999/approve",
        headers=_auth_header(role="manager"),
    )
    assert resp.status_code == 404

    app.dependency_overrides.clear()
