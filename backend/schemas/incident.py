"""Pydantic schemas for incidents and tickets."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class IncidentCreate(BaseModel):
    title: str = Field(min_length=1, max_length=500)
    description: str | None = None
    source: str = Field(max_length=100)
    priority: str = Field(pattern=r"^P[1-4]$")


class IncidentUpdate(BaseModel):
    status: str | None = Field(default=None, pattern=r"^(open|investigating|resolved)$")
    assigned_agent: str | None = None
    resolution_notes: str | None = None


class IncidentResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    title: str
    description: str | None
    source: str
    priority: str
    status: str
    assigned_agent: str | None
    tenant_id: str
    resolved_at: datetime | None
    created_at: datetime
    updated_at: datetime


class TicketCreate(BaseModel):
    title: str = Field(min_length=1, max_length=500)
    description: str | None = None
    issue_type: str = Field(pattern=r"^(bug|request|enhancement|security|maintenance)$")
    priority: str = Field(pattern=r"^P[1-4]$")
    incident_id: str | None = None


class TicketUpdate(BaseModel):
    status: str | None = Field(default=None, pattern=r"^(open|in_progress|resolved|closed)$")
    assigned_pillar: str | None = None
    effort_estimate: int | None = None


class TicketResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    title: str
    description: str | None
    issue_type: str
    priority: str
    status: str
    assigned_pillar: str | None
    incident_id: str | None
    tenant_id: str
    created_at: datetime
    updated_at: datetime
