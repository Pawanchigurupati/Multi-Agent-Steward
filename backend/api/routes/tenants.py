"""Tenant management endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.database import get_session
from backend.core.rbac import Permission, require_permission
from backend.core.security import TokenPayload
from backend.models.tenant import Tenant
from backend.schemas.tenant import TenantCreate, TenantResponse, TenantUpdate

router = APIRouter()


@router.get("/{tenant_id}", response_model=TenantResponse)
async def get_tenant(
    tenant_id: str,
    _: TokenPayload = Depends(require_permission(Permission.VIEW_REPORTS)),
    session: AsyncSession = Depends(get_session),
) -> Tenant:
    result = await session.execute(select(Tenant).where(Tenant.id == tenant_id))
    tenant = result.scalar_one_or_none()
    if not tenant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not found")
    return tenant


@router.post("", response_model=TenantResponse, status_code=status.HTTP_201_CREATED)
async def create_tenant(
    body: TenantCreate,
    _: TokenPayload = Depends(require_permission(Permission.MANAGE_TENANTS)),
    session: AsyncSession = Depends(get_session),
) -> Tenant:
    tenant = Tenant(
        name=body.name,
        slug=body.slug,
        description=body.description,
        config_override=body.config_override,
    )
    session.add(tenant)
    await session.commit()
    await session.refresh(tenant)
    return tenant


@router.patch("/{tenant_id}", response_model=TenantResponse)
async def update_tenant(
    tenant_id: str,
    body: TenantUpdate,
    _: TokenPayload = Depends(require_permission(Permission.MANAGE_TENANTS)),
    session: AsyncSession = Depends(get_session),
) -> Tenant:
    result = await session.execute(select(Tenant).where(Tenant.id == tenant_id))
    tenant = result.scalar_one_or_none()
    if not tenant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not found")

    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(tenant, field, value)

    await session.commit()
    await session.refresh(tenant)
    return tenant
