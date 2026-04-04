"""Pydantic schemas for change requests and deployments."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class ChangeRequestCreate(BaseModel):
    title: str = Field(min_length=1, max_length=500)
    description: str | None = None
    priority: str = Field(pattern=r"^P[1-4]$")
    ticket_id: str | None = None
    services_affected: list[str] = Field(default_factory=list)
    rollback_plan: dict[str, Any] | None = None


class ChangeRequestUpdate(BaseModel):
    status: str | None = Field(
        default=None, pattern=r"^(pending|approved|rejected|deployed|rolled_back)$"
    )
    impact_analysis: dict[str, Any] | None = None
    approved_by: str | None = None


class ChangeRequestResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    title: str
    description: str | None
    priority: str
    status: str
    requires_approval: bool
    approved_by: str | None
    approved_at: datetime | None
    tenant_id: str
    created_at: datetime
    updated_at: datetime


class DeploymentCreate(BaseModel):
    change_request_id: str | None = None
    environment: str = Field(pattern=r"^(staging|production)$")
    version: str = Field(min_length=1, max_length=100)


class DeploymentResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    change_request_id: str | None
    environment: str
    version: str
    status: str
    deployed_at: datetime | None
    rolled_back_at: datetime | None
    changelog: str | None
    tenant_id: str
    created_at: datetime
    updated_at: datetime
