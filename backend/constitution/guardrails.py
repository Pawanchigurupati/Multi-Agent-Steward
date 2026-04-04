"""Guardrail functions that wrap Constitution checks for agent use.

These are the functions agents call before taking any action.
"""

from __future__ import annotations

from collections.abc import Callable
from functools import wraps
from typing import Any, TypeVar

from backend.constitution.engine import GovernanceConstitution
from backend.constitution.types import (
    ActionDecision,
    ActionRequest,
    ActionType,
    AgentRole,
    Priority,
)

F = TypeVar("F", bound=Callable[..., Any])


class ConstitutionViolation(Exception):
    """Raised when an action violates Constitution rules."""

    def __init__(self, decision: ActionDecision) -> None:
        self.decision = decision
        super().__init__(f"Constitution violation: {decision.reason}")


class ApprovalRequired(Exception):
    """Raised when an action requires human approval."""

    def __init__(self, decision: ActionDecision) -> None:
        self.decision = decision
        super().__init__(f"Approval required: {decision.reason}")


def check_action(
    constitution: GovernanceConstitution,
    agent_role: AgentRole,
    action_type: ActionType,
    tenant_id: str,
    priority: Priority | None = None,
    target_service: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> ActionDecision:
    """Check if an action is allowed. Returns the decision.

    Use this when you want to inspect the decision without raising exceptions.
    """
    request = ActionRequest(
        agent_role=agent_role,
        action_type=action_type,
        tenant_id=tenant_id,
        priority=priority,
        target_service=target_service,
        metadata=metadata or {},
    )
    return constitution.can_execute(request)


def require_action(
    constitution: GovernanceConstitution,
    agent_role: AgentRole,
    action_type: ActionType,
    tenant_id: str,
    priority: Priority | None = None,
    target_service: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> ActionDecision:
    """Check an action and raise if denied or requires approval.

    Use this as a gate before performing an action.

    Raises:
        ConstitutionViolation: If the action is denied.
        ApprovalRequired: If the action requires human approval.
    """
    decision = check_action(
        constitution=constitution,
        agent_role=agent_role,
        action_type=action_type,
        tenant_id=tenant_id,
        priority=priority,
        target_service=target_service,
        metadata=metadata,
    )

    if not decision.allowed:
        raise ConstitutionViolation(decision)

    if decision.requires_approval:
        raise ApprovalRequired(decision)

    return decision


def constitution_guard(
    constitution: GovernanceConstitution,
    agent_role: AgentRole,
    action_type: ActionType,
    priority: Priority | None = None,
) -> Callable[[F], F]:
    """Decorator that wraps a function with Constitution checks.

    The decorated function must accept `tenant_id` as a keyword argument.

    Example:
        @constitution_guard(constitution, AgentRole.DEPLOYMENT, ActionType.DEPLOY, Priority.P2)
        def deploy_service(tenant_id: str, service: str) -> dict:
            ...
    """

    def decorator(func: F) -> F:
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            tenant_id = kwargs.get("tenant_id")
            if tenant_id is None:
                raise ValueError("tenant_id is required for Constitution-guarded functions")

            target_service = kwargs.get("target_service") or kwargs.get("service")
            metadata = kwargs.get("metadata", {})

            require_action(
                constitution=constitution,
                agent_role=agent_role,
                action_type=action_type,
                tenant_id=tenant_id,
                priority=priority,
                target_service=target_service,
                metadata=metadata,
            )
            return func(*args, **kwargs)

        return wrapper  # type: ignore[return-value]

    return decorator
