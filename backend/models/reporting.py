"""Cost reports and SLA records."""

from __future__ import annotations

from datetime import date

from sqlalchemy import JSON, Boolean, Date, Float, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.models.base import Base, TenantMixin, TimestampMixin, generate_uuid


class CostReport(Base, TimestampMixin, TenantMixin):
    __tablename__ = "cost_reports"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    provider: Mapped[str] = mapped_column(String(50), nullable=False)  # aws, gcp, azure
    total_cost_usd: Mapped[float] = mapped_column(Float, nullable=False)
    breakdown: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    anomalies: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class SLARecord(Base, TimestampMixin, TenantMixin):
    __tablename__ = "sla_records"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    service: Mapped[str] = mapped_column(String(255), nullable=False)
    target_uptime_pct: Mapped[float] = mapped_column(Float, nullable=False)
    actual_uptime_pct: Mapped[float] = mapped_column(Float, nullable=False)
    breached: Mapped[bool] = mapped_column(Boolean, default=False)
    breach_minutes: Mapped[float | None] = mapped_column(Float, nullable=True)
    details: Mapped[str | None] = mapped_column(Text, nullable=True)
