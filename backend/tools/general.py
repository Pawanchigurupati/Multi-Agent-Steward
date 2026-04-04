"""General utility tools — Audit logging, Constitution checks."""

from __future__ import annotations

from typing import Any

from crewai.tools import BaseTool
from pydantic import BaseModel, Field

from backend.constitution.engine import GovernanceConstitution
from backend.constitution.types import ActionRequest, ActionType, AgentRole, Priority

# ---------------------------------------------------------------------------
# Audit Log Tool
# ---------------------------------------------------------------------------


class AuditLogInput(BaseModel):
    agent_role: str = Field(..., description="Role of the agent performing the action")
    action: str = Field(..., description="Description of the action taken")
    tenant_id: str = Field(..., description="Tenant context")
    target: str = Field(default="", description="Target resource or service")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Additional context")


class AuditLogTool(BaseTool):
    name: str = "Audit Logger"
    description: str = (
        "Record an agent action to the audit trail. Every significant agent action "
        "must be logged for compliance and traceability."
    )
    args_schema: type[BaseModel] = AuditLogInput

    def _run(
        self,
        agent_role: str,
        action: str,
        tenant_id: str,
        target: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> str:
        from datetime import UTC, datetime

        from backend.core.database import sync_session_factory
        from backend.models.agent_run import AgentRun

        try:
            with sync_session_factory() as session:
                entry = AgentRun(
                    crew_name="audit",
                    agent_role=agent_role,
                    status="completed",
                    input_data={
                        "action": action,
                        "target": target,
                        **(metadata or {}),
                    },
                    output_data={"logged": True},
                    started_at=datetime.now(UTC),
                    completed_at=datetime.now(UTC),
                    tenant_id=tenant_id,
                )
                session.add(entry)
                session.commit()
                return f"LOGGED: [{agent_role}] {action} — target={target}, id={entry.id}"
        except Exception as e:
            return f"ERROR: Audit log write failed: {e}"


# ---------------------------------------------------------------------------
# Constitution Check Tool
# ---------------------------------------------------------------------------


class ConstitutionCheckInput(BaseModel):
    agent_role: str = Field(..., description="Agent role requesting the action")
    action_type: str = Field(..., description="Action type: read, write, deploy, rollback, etc.")
    tenant_id: str = Field(..., description="Tenant context")
    priority: str | None = Field(default=None, description="Priority level: P1-P4")
    target_service: str | None = Field(default=None, description="Target service name")
    description: str = Field(default="", description="Description of proposed action")


class ConstitutionCheckTool(BaseTool):
    name: str = "Constitution Governance Check"
    description: str = (
        "Check whether a proposed action is allowed by the governance Constitution. "
        "MUST be called before any write, deploy, rollback, or delete action."
    )
    args_schema: type[BaseModel] = ConstitutionCheckInput

    def _run(
        self,
        agent_role: str,
        action_type: str,
        tenant_id: str,
        priority: str | None = None,
        target_service: str | None = None,
        description: str = "",
    ) -> str:
        try:
            role = AgentRole(agent_role)
        except ValueError:
            return f"ERROR: Unknown agent role '{agent_role}'"

        try:
            action = ActionType(action_type)
        except ValueError:
            return f"ERROR: Unknown action type '{action_type}'"

        request = ActionRequest(
            agent_role=role,
            action_type=action,
            tenant_id=tenant_id,
            priority=Priority(priority) if priority else None,
            target_service=target_service,
            description=description,
        )

        constitution = GovernanceConstitution()
        decision = constitution.can_execute(request)

        if decision.allowed:
            conditions = ""
            if decision.conditions:
                conditions = f" Conditions: {', '.join(decision.conditions)}"
            if decision.requires_approval:
                return f"APPROVAL_NEEDED: {decision.reason}.{conditions}"
            return f"ALLOWED: {decision.reason}.{conditions}"
        else:
            return f"DENIED: {decision.reason}"
