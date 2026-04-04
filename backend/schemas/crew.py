"""Pydantic schemas for crew dispatch and agent run tracking."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class CrewDispatchRequest(BaseModel):
    crew_name: str = Field(
        min_length=1,
        max_length=100,
        description="Name of the crew to dispatch (e.g. 'triage', 'maintenance')",
    )
    input_data: dict[str, Any] = Field(default_factory=dict)
    priority: str = Field(default="P3", pattern=r"^P[1-4]$")


class CrewDispatchResponse(BaseModel):
    run_id: str
    crew_name: str
    status: str
    message: str


class AgentRunResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    crew_name: str
    agent_role: str
    status: str
    input_data: dict[str, Any] | None
    output_data: dict[str, Any] | None
    error_message: str | None
    started_at: datetime | None
    completed_at: datetime | None
    duration_seconds: float | None
    token_usage: int | None
    cost_usd: float | None
    tenant_id: str
    created_at: datetime
    updated_at: datetime
