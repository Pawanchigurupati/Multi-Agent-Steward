"""User model with RBAC roles."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import JSON, Boolean, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.models.base import Base, TenantMixin, TimestampMixin, generate_uuid

if TYPE_CHECKING:
    from backend.models.tenant import Tenant


class User(Base, TimestampMixin, TenantMixin):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(50), nullable=False, default="viewer")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    permissions: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    # Foreign keys — override TenantMixin's tenant_id to add FK constraint
    tenant_id: Mapped[str] = mapped_column(  # type: ignore[assignment]
        String(64), ForeignKey("tenants.id"), nullable=False, index=True
    )

    # Relationships
    tenant: Mapped[Tenant] = relationship("Tenant", back_populates="users")
