"""Tenant context middleware — sets PostgreSQL session variable for RLS."""

from __future__ import annotations

from collections.abc import AsyncGenerator

from fastapi import Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.database import get_session
from backend.core.security import TokenPayload, get_current_user


async def get_tenant_session(
    token: TokenPayload = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> AsyncGenerator[AsyncSession, None]:
    """Dependency that provides a tenant-scoped database session.

    Sets app.current_tenant_id on the PostgreSQL session so that
    Row-Level Security policies filter rows to this tenant only.
    """
    await session.execute(
        text("SELECT set_config('app.current_tenant_id', :tenant_id, true)"),
        {"tenant_id": token.tenant_id},
    )
    yield session
