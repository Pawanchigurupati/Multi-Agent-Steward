"""The Constitution — deterministic governance engine.

Every agent action passes through here. No exceptions.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime
from typing import Any

from backend.constitution.audit import AuditLog
from backend.constitution.config import ConstitutionConfig
from backend.constitution.types import (
    ActionDecision,
    ActionRequest,
    ActionType,
    EscalationRule,
    Priority,
    SeverityMapping,
)


class GovernanceConstitution:
    """The central governance engine that controls all agent actions.

    Rules are deterministic — no LLM reasoning involved. Every decision
    is logged to the audit trail.
    """

    def __init__(self, config: ConstitutionConfig | None = None) -> None:
        self._config = config or ConstitutionConfig()
        self._audit = AuditLog()
        self._action_counts: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        self._rate_window_start: dict[str, datetime] = {}

    @property
    def audit(self) -> AuditLog:
        return self._audit

    @property
    def config(self) -> ConstitutionConfig:
        return self._config

    # -------------------------------------------------------------------------
    # Core decision engines
    # -------------------------------------------------------------------------

    def can_execute(self, request: ActionRequest, *, now: datetime | None = None) -> ActionDecision:
        """Evaluate whether an agent is allowed to perform an action.

        This is the primary entry point. All checks run in order:
        1. Agent permission check
        2. Rate limit check
        3. Change window check (for deploy/rollback)
        4. Blast radius check
        5. Approval requirement check

        Returns an ActionDecision and logs it to the audit trail.
        """
        # 1. Agent permission check
        allowed_actions = self._config.get_agent_allowed_actions(request.agent_role.value)
        if request.action_type.value not in allowed_actions:
            decision = ActionDecision(
                allowed=False,
                reason=(
                    f"Agent '{request.agent_role.value}' is not permitted to "
                    f"perform '{request.action_type.value}'. "
                    f"Allowed: {allowed_actions}"
                ),
            )
            self._audit.record(request, decision)
            return decision

        # 2. Rate limit check
        rate_decision = self._check_rate_limit(request)
        if not rate_decision.allowed:
            self._audit.record(request, rate_decision)
            return rate_decision

        # 3. Change window check (deploy and rollback only)
        if request.action_type in (ActionType.DEPLOY, ActionType.ROLLBACK):
            window_decision = self._check_change_window(request, now=now)
            if not window_decision.allowed:
                self._audit.record(request, window_decision)
                return window_decision

        # 4. Blast radius check
        if request.priority:
            blast_decision = self._check_blast_radius(request)
            if not blast_decision.allowed:
                self._audit.record(request, blast_decision)
                return blast_decision

        # 5. Approval requirement
        requires_approval = False
        conditions: list[str] = []
        if request.priority:
            requires_approval = self._config.requires_approval(
                request.action_type.value, request.priority
            )
            if requires_approval:
                conditions.append("Requires human approval before execution")

        # Track action for rate limiting
        self._increment_action_count(request)

        decision = ActionDecision(
            allowed=True,
            reason="All Constitution checks passed",
            requires_approval=requires_approval,
            conditions=conditions,
        )
        self._audit.record(request, decision)
        return decision

    def can_deploy(
        self,
        agent_role: str,
        tenant_id: str,
        priority: Priority,
        target_service: str,
        now: datetime | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> ActionDecision:
        """Convenience method for deployment checks."""
        from backend.constitution.types import AgentRole

        request = ActionRequest(
            agent_role=AgentRole(agent_role),
            action_type=ActionType.DEPLOY,
            tenant_id=tenant_id,
            priority=priority,
            target_service=target_service,
            description=f"Deploy to {target_service}",
            metadata=metadata or {},
        )
        return self.can_execute(request, now=now)

    # -------------------------------------------------------------------------
    # Severity & escalation lookups
    # -------------------------------------------------------------------------

    def cvss_to_priority(self, cvss_score: float) -> Priority:
        """Map a CVSS score to a priority level."""
        for mapping in self._config.get_severity_mappings():
            if mapping.min_cvss <= cvss_score <= mapping.max_cvss:
                return mapping.priority
        return Priority.P4

    def get_severity_mappings(self) -> list[SeverityMapping]:
        return self._config.get_severity_mappings()

    def get_escalation_rule(self, priority: Priority) -> EscalationRule:
        return self._config.get_escalation_rule(priority)

    # -------------------------------------------------------------------------
    # Internal checks
    # -------------------------------------------------------------------------

    def _check_change_window(
        self, request: ActionRequest, now: datetime | None = None
    ) -> ActionDecision:
        """Check if the current time is within allowed change windows."""
        now = now or datetime.now(UTC)
        windows = self._config.change_windows

        # P1 bypasses change windows if configured
        if request.priority == Priority.P1 and windows.get("p1_bypasses_window", False):
            return ActionDecision(
                allowed=True,
                reason="P1 critical fix — change window bypassed",
            )

        day_name = now.strftime("%A").lower()
        allowed_days = [d.lower() for d in windows["allowed_days"]]
        if day_name not in allowed_days:
            return ActionDecision(
                allowed=False,
                reason=(
                    f"Deployments not allowed on {day_name.title()}. "
                    f"Allowed days: {', '.join(d.title() for d in allowed_days)}"
                ),
            )

        hour = now.hour
        start = windows["allowed_hours_utc"]["start"]
        end = windows["allowed_hours_utc"]["end"]
        if not (start <= hour < end):
            return ActionDecision(
                allowed=False,
                reason=(
                    f"Outside change window. Current hour: {hour:02d}:00 UTC. "
                    f"Allowed: {start:02d}:00–{end:02d}:00 UTC"
                ),
            )

        return ActionDecision(allowed=True, reason="Within change window")

    def _check_blast_radius(self, request: ActionRequest) -> ActionDecision:
        """Check if the action stays within blast radius limits."""
        if not request.priority:
            return ActionDecision(allowed=True, reason="No priority set — blast radius N/A")

        limit = self._config.get_blast_radius_limit(request.priority)
        services_affected = request.metadata.get("services_affected", 1)

        if services_affected > limit:
            return ActionDecision(
                allowed=False,
                reason=(
                    f"Blast radius exceeded. {request.priority.value} allows "
                    f"{limit} service(s), but {services_affected} would be affected"
                ),
            )

        return ActionDecision(allowed=True, reason="Within blast radius limits")

    def _check_rate_limit(self, request: ActionRequest) -> ActionDecision:
        """Check if the tenant has exceeded rate limits for this action type."""
        now = datetime.now(UTC)
        tenant_key = request.tenant_id

        # Reset counts if we're in a new hour
        window_start = self._rate_window_start.get(tenant_key)
        if window_start is None or (now - window_start).total_seconds() >= 3600:
            self._action_counts[tenant_key] = defaultdict(int)
            self._rate_window_start[tenant_key] = now

        action_key = request.action_type.value
        current_count = self._action_counts[tenant_key][action_key]
        limit = self._config.get_rate_limit(action_key)

        if current_count >= limit:
            return ActionDecision(
                allowed=False,
                reason=(
                    f"Rate limit exceeded for '{action_key}'. "
                    f"Limit: {limit}/hour, current: {current_count}"
                ),
            )

        return ActionDecision(allowed=True, reason="Within rate limits")

    def _increment_action_count(self, request: ActionRequest) -> None:
        self._action_counts[request.tenant_id][request.action_type.value] += 1
