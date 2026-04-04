"""Incident and ticket models."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.models.base import Base, TenantMixin, TimestampMixin, generate_uuid


class Incident(Base, TimestampMixin, TenantMixin):
    __tablename__ = "incidents"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(String(100), nullable=False)  # alertmanager, manual, etc.
    priority: Mapped[str] = mapped_column(String(10), nullable=False)  # P1-P4
    status: Mapped[str] = mapped_column(String(50), default="open")  # open, investigating, resolved
    assigned_agent: Mapped[str | None] = mapped_column(String(100), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class Ticket(Base, TimestampMixin, TenantMixin):
    __tablename__ = "tickets"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    incident_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("incidents.id"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    issue_type: Mapped[str] = mapped_column(String(50), nullable=False)  # bug, request, enhancement
    priority: Mapped[str] = mapped_column(String(10), nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="open")
    assigned_pillar: Mapped[str | None] = mapped_column(String(100), nullable=True)
    effort_estimate: Mapped[int | None] = mapped_column(Integer, nullable=True)
