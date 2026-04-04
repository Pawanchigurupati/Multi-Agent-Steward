"""Pydantic schemas for tenants."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class TenantCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    slug: str = Field(min_length=1, max_length=100, pattern=r"^[a-z0-9\-]+$")
    description: str | None = None
    config_override: dict[str, Any] | None = None


class TenantUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    is_active: bool | None = None
    config_override: dict[str, Any] | None = None


class TenantResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    name: str
    slug: str
    is_active: bool
    description: str | None
    created_at: datetime
    updated_at: datetime
