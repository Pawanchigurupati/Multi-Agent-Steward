"""Crew dispatch and agent run tracking endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.middleware.tenant import get_tenant_session
from backend.core.rbac import Permission, require_permission
from backend.core.security import TokenPayload
from backend.models.agent_run import AgentRun
from backend.schemas.crew import AgentRunResponse, CrewDispatchRequest, CrewDispatchResponse
from backend.tasks.crews import execute_crew

router = APIRouter()

VALID_CREWS = {
    "triage",
    "maintenance",
    "change_mgmt",
    "release",
    "reporting",
}


@router.post("/dispatch", response_model=CrewDispatchResponse, status_code=status.HTTP_202_ACCEPTED)
async def dispatch_crew(
    body: CrewDispatchRequest,
    user: TokenPayload = Depends(require_permission(Permission.TRIGGER_AGENTS)),
    session: AsyncSession = Depends(get_tenant_session),
) -> CrewDispatchResponse:
    if body.crew_name not in VALID_CREWS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown crew '{body.crew_name}'. Valid: {sorted(VALID_CREWS)}",
        )

    run = AgentRun(
        crew_name=body.crew_name,
        agent_role=f"{body.crew_name}_supervisor",
        status="queued",
        input_data=body.input_data,
        tenant_id=user.tenant_id,
    )
    session.add(run)
    await session.commit()
    await session.refresh(run)

    execute_crew.delay(run_id=run.id, tenant_id=user.tenant_id)

    return CrewDispatchResponse(
        run_id=run.id,
        crew_name=body.crew_name,
        status="queued",
        message=f"Crew '{body.crew_name}' dispatched. Track via GET /runs/{run.id}",
    )


@router.get("/runs", response_model=list[AgentRunResponse])
async def list_runs(
    _: TokenPayload = Depends(require_permission(Permission.VIEW_AGENT_RUNS)),
    session: AsyncSession = Depends(get_tenant_session),
) -> list[AgentRun]:
    result = await session.execute(select(AgentRun).order_by(AgentRun.created_at.desc()))
    return list(result.scalars().all())


@router.get("/runs/{run_id}", response_model=AgentRunResponse)
async def get_run(
    run_id: str,
    _: TokenPayload = Depends(require_permission(Permission.VIEW_AGENT_RUNS)),
    session: AsyncSession = Depends(get_tenant_session),
) -> AgentRun:
    result = await session.execute(select(AgentRun).where(AgentRun.id == run_id))
    run = result.scalar_one_or_none()
    if not run:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent run not found")
    return run
