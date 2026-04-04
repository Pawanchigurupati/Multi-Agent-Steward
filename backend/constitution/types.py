"""Core types and enums for the Constitution governance system."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class Priority(StrEnum):
    """Incident priority levels."""

    P1 = "P1"  # Critical — immediate response
    P2 = "P2"  # High — urgent response
    P3 = "P3"  # Medium — scheduled response
    P4 = "P4"  # Low — batched in weekly digest


class IssueType(StrEnum):
    """Issue classification types."""

    BUG = "bug"
    REQUEST = "request"
    ENHANCEMENT = "enhancement"
    SECURITY = "security"
    MAINTENANCE = "maintenance"


class ActionType(StrEnum):
    """Types of actions agents can perform."""

    READ = "read"
    WRITE = "write"
    DEPLOY = "deploy"
    ROLLBACK = "rollback"
    NOTIFY = "notify"
    ESCALATE = "escalate"
    APPROVE = "approve"
    DELETE = "delete"


class AgentRole(StrEnum):
    """All agent roles in the system."""

    ORCHESTRATOR = "orchestrator"
    TICKET_LOGGER = "ticket_logger"
    CATEGORIZER = "categorizer"
    PRIORITY_ASSESSOR = "priority_assessor"
    CORRECTIVE = "corrective"
    ADAPTIVE = "adaptive"
    PERFECTIVE = "perfective"
    PREVENTIVE = "preventive"
    IMPACT_ANALYST = "impact_analyst"
    VERIFICATION = "verification"
    REGRESSION_TESTER = "regression_tester"
    ROLLBACK = "rollback"
    PATCH_BUNDLER = "patch_bundler"
    STAGING_TESTER = "staging_tester"
    DEPLOYMENT = "deployment"
    CHANGELOG_WRITER = "changelog_writer"
    SLA_TRACKER = "sla_tracker"
    RCA_COMPILER = "rca_compiler"
    BACKLOG_MANAGER = "backlog_manager"
    REPORT_GENERATOR = "report_generator"
    HEALTH = "health"
    SECURITY_GUARDIAN = "security_guardian"
    FINANCIAL_SENTRY = "financial_sentry"
    LOGBOOK = "logbook"
    INTAKE = "intake"


class EscalationChannel(StrEnum):
    """Notification/escalation channels."""

    SLACK_URGENT = "slack_urgent"
    SLACK_OPS = "slack_ops"
    EMAIL = "email"
    PHONE = "phone"
    WEEKLY_DIGEST = "weekly_digest"


class ActionRequest(BaseModel):
    """A request from an agent to perform an action."""

    agent_role: AgentRole
    action_type: ActionType
    tenant_id: str
    priority: Priority | None = None
    target_service: str | None = None
    description: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)


class ActionDecision(BaseModel):
    """The Constitution's decision on an action request."""

    allowed: bool
    reason: str
    conditions: list[str] = Field(default_factory=list)
    requires_approval: bool = False
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))


class EscalationRule(BaseModel):
    """Defines how and when to escalate for a given priority."""

    priority: Priority
    channels: list[EscalationChannel]
    initial_timeout_minutes: int
    auto_escalate_after_minutes: int
    max_escalations: int


class SeverityMapping(BaseModel):
    """Maps a CVSS score range to a priority level."""

    min_cvss: float
    max_cvss: float
    priority: Priority
    label: str
