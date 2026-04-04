"""Audit logging for all Constitution decisions."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, Field

from backend.constitution.types import ActionDecision, ActionRequest

logger = logging.getLogger("constitution.audit")


class AuditEntry(BaseModel):
    """A single audit log entry recording a Constitution decision."""

    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    tenant_id: str
    agent_role: str
    action_type: str
    target_service: str | None = None
    description: str = ""
    decision: ActionDecision
    metadata: dict[str, Any] = Field(default_factory=dict)


class AuditLog:
    """In-memory audit log. Will be backed by PostgreSQL in Phase 2.

    Every decision the Constitution makes is recorded here — allowed or denied.
    """

    def __init__(self) -> None:
        self._entries: list[AuditEntry] = []

    def record(self, request: ActionRequest, decision: ActionDecision) -> AuditEntry:
        """Record a Constitution decision."""
        entry = AuditEntry(
            tenant_id=request.tenant_id,
            agent_role=request.agent_role.value,
            action_type=request.action_type.value,
            target_service=request.target_service,
            description=request.description,
            decision=decision,
            metadata=request.metadata,
        )
        self._entries.append(entry)

        log_msg = (
            f"[{entry.tenant_id}] {entry.agent_role}.{entry.action_type} "
            f"-> {'ALLOWED' if decision.allowed else 'DENIED'}: {decision.reason}"
        )
        if decision.allowed:
            logger.info(log_msg)
        else:
            logger.warning(log_msg)

        return entry

    def get_entries(
        self,
        tenant_id: str | None = None,
        agent_role: str | None = None,
        action_type: str | None = None,
        allowed: bool | None = None,
    ) -> list[AuditEntry]:
        """Query audit entries with optional filters."""
        results = self._entries
        if tenant_id is not None:
            results = [e for e in results if e.tenant_id == tenant_id]
        if agent_role is not None:
            results = [e for e in results if e.agent_role == agent_role]
        if action_type is not None:
            results = [e for e in results if e.action_type == action_type]
        if allowed is not None:
            results = [e for e in results if e.decision.allowed is allowed]
        return results

    def count(self, tenant_id: str | None = None) -> int:
        if tenant_id:
            return sum(1 for e in self._entries if e.tenant_id == tenant_id)
        return len(self._entries)

    def clear(self) -> None:
        """Clear all entries. For testing only."""
        self._entries.clear()
