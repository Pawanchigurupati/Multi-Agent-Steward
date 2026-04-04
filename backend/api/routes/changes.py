"""Change request and deployment endpoints."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.middleware.tenant import get_tenant_session
from backend.core.rbac import Permission, require_permission
from backend.core.security import TokenPayload
from backend.models.change_request import ChangeRequest, Deployment
from backend.schemas.change_request import (
    ChangeRequestCreate,
    ChangeRequestResponse,
    DeploymentCreate,
    DeploymentResponse,
)

router = APIRouter()


# --- Change Requests ---


@router.get("/changes", response_model=list[ChangeRequestResponse])
async def list_changes(
    _: TokenPayload = Depends(require_permission(Permission.VIEW_CHANGES)),
    session: AsyncSession = Depends(get_tenant_session),
) -> list[ChangeRequest]:
    result = await session.execute(select(ChangeRequest).order_by(ChangeRequest.created_at.desc()))
    return list(result.scalars().all())


@router.post("/changes", response_model=ChangeRequestResponse, status_code=status.HTTP_201_CREATED)
async def create_change(
    body: ChangeRequestCreate,
    user: TokenPayload = Depends(require_permission(Permission.CREATE_CHANGES)),
    session: AsyncSession = Depends(get_tenant_session),
) -> ChangeRequest:
    change = ChangeRequest(
        title=body.title,
        description=body.description,
        priority=body.priority,
        ticket_id=body.ticket_id,
        services_affected=body.services_affected,
        rollback_plan=body.rollback_plan,
        tenant_id=user.tenant_id,
    )
    session.add(change)
    await session.commit()
    await session.refresh(change)
    return change


@router.post("/changes/{change_id}/approve", response_model=ChangeRequestResponse)
async def approve_change(
    change_id: str,
    user: TokenPayload = Depends(require_permission(Permission.APPROVE_CHANGES)),
    session: AsyncSession = Depends(get_tenant_session),
) -> ChangeRequest:
    result = await session.execute(select(ChangeRequest).where(ChangeRequest.id == change_id))
    change = result.scalar_one_or_none()
    if not change:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Change request not found"
        )

    if change.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot approve change in '{change.status}' status",
        )

    change.status = "approved"
    change.approved_by = user.sub
    change.approved_at = datetime.now(UTC)
    await session.commit()
    await session.refresh(change)
    return change


# --- Deployments ---


@router.get("/deployments", response_model=list[DeploymentResponse])
async def list_deployments(
    _: TokenPayload = Depends(require_permission(Permission.VIEW_DEPLOYMENTS)),
    session: AsyncSession = Depends(get_tenant_session),
) -> list[Deployment]:
    result = await session.execute(select(Deployment).order_by(Deployment.created_at.desc()))
    return list(result.scalars().all())


@router.post("/deployments", response_model=DeploymentResponse, status_code=status.HTTP_201_CREATED)
async def create_deployment(
    body: DeploymentCreate,
    user: TokenPayload = Depends(require_permission(Permission.TRIGGER_DEPLOYMENTS)),
    session: AsyncSession = Depends(get_tenant_session),
) -> Deployment:
    deployment = Deployment(
        change_request_id=body.change_request_id,
        environment=body.environment,
        version=body.version,
        tenant_id=user.tenant_id,
    )
    session.add(deployment)
    await session.commit()
    await session.refresh(deployment)
    return deployment
