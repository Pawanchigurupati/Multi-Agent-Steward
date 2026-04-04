"""Incident and ticket endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.middleware.tenant import get_tenant_session
from backend.core.rbac import Permission, require_permission
from backend.core.security import TokenPayload
from backend.models.incident import Incident, Ticket
from backend.schemas.incident import (
    IncidentCreate,
    IncidentResponse,
    IncidentUpdate,
    TicketCreate,
    TicketResponse,
    TicketUpdate,
)

router = APIRouter()


# --- Incidents ---


@router.get("/incidents", response_model=list[IncidentResponse])
async def list_incidents(
    _: TokenPayload = Depends(require_permission(Permission.VIEW_INCIDENTS)),
    session: AsyncSession = Depends(get_tenant_session),
) -> list[Incident]:
    result = await session.execute(select(Incident).order_by(Incident.created_at.desc()))
    return list(result.scalars().all())


@router.post("/incidents", response_model=IncidentResponse, status_code=status.HTTP_201_CREATED)
async def create_incident(
    body: IncidentCreate,
    user: TokenPayload = Depends(require_permission(Permission.CREATE_INCIDENTS)),
    session: AsyncSession = Depends(get_tenant_session),
) -> Incident:
    incident = Incident(
        title=body.title,
        description=body.description,
        source=body.source,
        priority=body.priority,
        tenant_id=user.tenant_id,
    )
    session.add(incident)
    await session.commit()
    await session.refresh(incident)
    return incident


@router.patch("/incidents/{incident_id}", response_model=IncidentResponse)
async def update_incident(
    incident_id: str,
    body: IncidentUpdate,
    _: TokenPayload = Depends(require_permission(Permission.UPDATE_INCIDENTS)),
    session: AsyncSession = Depends(get_tenant_session),
) -> Incident:
    result = await session.execute(select(Incident).where(Incident.id == incident_id))
    incident = result.scalar_one_or_none()
    if not incident:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")

    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(incident, field, value)

    await session.commit()
    await session.refresh(incident)
    return incident


# --- Tickets ---


@router.get("/tickets", response_model=list[TicketResponse])
async def list_tickets(
    _: TokenPayload = Depends(require_permission(Permission.VIEW_TICKETS)),
    session: AsyncSession = Depends(get_tenant_session),
) -> list[Ticket]:
    result = await session.execute(select(Ticket).order_by(Ticket.created_at.desc()))
    return list(result.scalars().all())


@router.post("/tickets", response_model=TicketResponse, status_code=status.HTTP_201_CREATED)
async def create_ticket(
    body: TicketCreate,
    user: TokenPayload = Depends(require_permission(Permission.CREATE_TICKETS)),
    session: AsyncSession = Depends(get_tenant_session),
) -> Ticket:
    ticket = Ticket(
        title=body.title,
        description=body.description,
        issue_type=body.issue_type,
        priority=body.priority,
        incident_id=body.incident_id,
        tenant_id=user.tenant_id,
    )
    session.add(ticket)
    await session.commit()
    await session.refresh(ticket)
    return ticket


@router.patch("/tickets/{ticket_id}", response_model=TicketResponse)
async def update_ticket(
    ticket_id: str,
    body: TicketUpdate,
    _: TokenPayload = Depends(require_permission(Permission.UPDATE_TICKETS)),
    session: AsyncSession = Depends(get_tenant_session),
) -> Ticket:
    result = await session.execute(select(Ticket).where(Ticket.id == ticket_id))
    ticket = result.scalar_one_or_none()
    if not ticket:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")

    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(ticket, field, value)

    await session.commit()
    await session.refresh(ticket)
    return ticket
