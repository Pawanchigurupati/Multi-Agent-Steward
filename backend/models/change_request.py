"""Change request and deployment models."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.models.base import Base, TenantMixin, TimestampMixin, generate_uuid


class ChangeRequest(Base, TimestampMixin, TenantMixin):
    __tablename__ = "change_requests"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    ticket_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("tickets.id"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    priority: Mapped[str] = mapped_column(String(10), nullable=False)
    status: Mapped[str] = mapped_column(
        String(50), default="pending"
    )  # pending, approved, rejected, deployed, rolled_back
    impact_analysis: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    services_affected: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    requires_approval: Mapped[bool] = mapped_column(Boolean, default=True)
    approved_by: Mapped[str | None] = mapped_column(String(255), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rollback_plan: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class Deployment(Base, TimestampMixin, TenantMixin):
    __tablename__ = "deployments"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    change_request_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("change_requests.id"), nullable=True
    )
    environment: Mapped[str] = mapped_column(String(50), nullable=False)  # staging, production
    version: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(
        String(50), default="pending"
    )  # pending, deploying, success, failed, rolled_back
    deployed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rolled_back_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    changelog: Mapped[str | None] = mapped_column(Text, nullable=True)
    deploy_metadata: Mapped[dict | None] = mapped_column(JSON, nullable=True)
