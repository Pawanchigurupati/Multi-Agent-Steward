"""Pydantic schemas for users."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=255)
    role: str = Field(
        default="viewer", pattern=r"^(platform_admin|tenant_admin|manager|operator|viewer)$"
    )


class UserUpdate(BaseModel):
    full_name: str | None = None
    role: str | None = Field(
        default=None, pattern=r"^(platform_admin|tenant_admin|manager|operator|viewer)$"
    )
    is_active: bool | None = None


class UserResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    email: str
    full_name: str
    role: str
    is_active: bool
    tenant_id: str
    created_at: datetime
    updated_at: datetime
