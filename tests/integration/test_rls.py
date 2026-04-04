"""Integration tests for Row-Level Security isolation.

These tests verify that tenant A cannot see tenant B's data.
Requires a running PostgreSQL instance (docker compose up).
"""

from __future__ import annotations

import socket
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.core.config import settings

# app_user URL — this role does NOT have BYPASSRLS, so RLS is enforced
APP_USER_URL = (
    f"postgresql+asyncpg://app_user:app_user_password"
    f"@{settings.POSTGRES_HOST}:{settings.POSTGRES_PORT}/{settings.POSTGRES_DB}"
)


def _postgres_reachable() -> bool:
    """Quick TCP probe — True if a server is accepting connections on the DB port."""
    try:
        with socket.create_connection(
            (settings.POSTGRES_HOST, settings.POSTGRES_PORT), timeout=0.5
        ):
            return True
    except OSError:
        return False


pytestmark = pytest.mark.skipif(
    not _postgres_reachable(),
    reason="requires a running PostgreSQL (run `docker compose up -d db`)",
)


@pytest.fixture()
async def admin_engine():
    """Superuser engine for seeding/cleanup (bypasses RLS)."""
    eng = create_async_engine(settings.database_url, echo=False)
    yield eng
    await eng.dispose()


@pytest.fixture()
async def rls_engine():
    """app_user engine where RLS is enforced."""
    eng = create_async_engine(APP_USER_URL, echo=False)
    yield eng
    await eng.dispose()


@pytest.fixture()
async def admin_session_factory(admin_engine):
    return async_sessionmaker(admin_engine, class_=AsyncSession, expire_on_commit=False)


@pytest.fixture()
async def rls_session_factory(rls_engine):
    return async_sessionmaker(rls_engine, class_=AsyncSession, expire_on_commit=False)


async def _set_tenant(session: AsyncSession, tenant_id: str) -> None:
    await session.execute(
        text("SELECT set_config('app.current_tenant_id', :tid, true)"), {"tid": tenant_id}
    )


@pytest.fixture()
async def seed_data(admin_session_factory):
    """Seed two tenants with incidents using admin (bypasses RLS), then clean up."""
    tenant_a = f"tenant-a-{uuid.uuid4().hex[:8]}"
    tenant_b = f"tenant-b-{uuid.uuid4().hex[:8]}"

    async with admin_session_factory() as session, session.begin():
        await session.execute(
            text(
                "INSERT INTO incidents (id, tenant_id, title, source, priority, status) "
                "VALUES (:id, :tid, :title, :source, :priority, :status)"
            ),
            {
                "id": str(uuid.uuid4()),
                "tid": tenant_a,
                "title": "Tenant A incident",
                "source": "test",
                "priority": "P2",
                "status": "open",
            },
        )
        await session.execute(
            text(
                "INSERT INTO incidents (id, tenant_id, title, source, priority, status) "
                "VALUES (:id, :tid, :title, :source, :priority, :status)"
            ),
            {
                "id": str(uuid.uuid4()),
                "tid": tenant_b,
                "title": "Tenant B incident",
                "source": "test",
                "priority": "P3",
                "status": "open",
            },
        )

    yield tenant_a, tenant_b

    # Cleanup with admin
    async with admin_session_factory() as session, session.begin():
        await session.execute(
            text("DELETE FROM incidents WHERE tenant_id IN (:a, :b)"),
            {"a": tenant_a, "b": tenant_b},
        )


class TestRLSIsolation:
    @pytest.mark.asyncio
    async def test_tenant_a_sees_only_own_data(self, rls_session_factory, seed_data) -> None:
        tenant_a, _ = seed_data
        async with rls_session_factory() as session, session.begin():
            await _set_tenant(session, tenant_a)
            result = await session.execute(text("SELECT title FROM incidents"))
            rows = result.fetchall()
            titles = [r[0] for r in rows]
            assert "Tenant A incident" in titles
            assert "Tenant B incident" not in titles

    @pytest.mark.asyncio
    async def test_tenant_b_sees_only_own_data(self, rls_session_factory, seed_data) -> None:
        _, tenant_b = seed_data
        async with rls_session_factory() as session, session.begin():
            await _set_tenant(session, tenant_b)
            result = await session.execute(text("SELECT title FROM incidents"))
            rows = result.fetchall()
            titles = [r[0] for r in rows]
            assert "Tenant B incident" in titles
            assert "Tenant A incident" not in titles

    @pytest.mark.asyncio
    async def test_no_tenant_set_sees_nothing(self, rls_session_factory, seed_data) -> None:
        async with rls_session_factory() as session, session.begin():
            await _set_tenant(session, "nonexistent-tenant")
            result = await session.execute(text("SELECT title FROM incidents"))
            rows = result.fetchall()
            assert len(rows) == 0

    @pytest.mark.asyncio
    async def test_tenant_cannot_insert_for_other_tenant(
        self, rls_session_factory, seed_data
    ) -> None:
        tenant_a, tenant_b = seed_data
        async with rls_session_factory() as session, session.begin():
            await _set_tenant(session, tenant_a)
            # Try to insert a row with tenant_b's tenant_id — RLS WITH CHECK should block
            with pytest.raises(Exception):
                await session.execute(
                    text(
                        "INSERT INTO incidents (id, tenant_id, title, source, priority, status) "
                        "VALUES (:id, :tid, :title, :source, :priority, :status)"
                    ),
                    {
                        "id": str(uuid.uuid4()),
                        "tid": tenant_b,  # Wrong tenant!
                        "title": "Sneaky cross-tenant insert",
                        "source": "test",
                        "priority": "P1",
                        "status": "open",
                    },
                )
