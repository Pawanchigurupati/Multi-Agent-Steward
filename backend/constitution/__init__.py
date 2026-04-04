"""The Constitution — deterministic governance rulebook for all agents."""

from backend.constitution.audit import AuditEntry, AuditLog
from backend.constitution.config import ConstitutionConfig
from backend.constitution.engine import GovernanceConstitution
from backend.constitution.guardrails import (
    ApprovalRequired,
    ConstitutionViolation,
    check_action,
    constitution_guard,
    require_action,
)
from backend.constitution.types import (
    ActionDecision,
    ActionRequest,
    ActionType,
    AgentRole,
    EscalationChannel,
    EscalationRule,
    IssueType,
    Priority,
    SeverityMapping,
)

__all__ = [
    "ActionDecision",
    "ActionRequest",
    "ActionType",
    "AgentRole",
    "ApprovalRequired",
    "AuditEntry",
    "AuditLog",
    "ConstitutionConfig",
    "ConstitutionViolation",
    "EscalationChannel",
    "EscalationRule",
    "GovernanceConstitution",
    "IssueType",
    "Priority",
    "SeverityMapping",
    "check_action",
    "constitution_guard",
    "require_action",
]
