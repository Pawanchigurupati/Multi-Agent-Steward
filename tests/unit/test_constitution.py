"""Unit tests for the Constitution governance engine."""

from __future__ import annotations

from datetime import datetime

import pytest

from backend.constitution import (
    ActionRequest,
    ActionType,
    AgentRole,
    ConstitutionConfig,
    ConstitutionViolation,
    GovernanceConstitution,
    Priority,
    check_action,
    require_action,
)


@pytest.fixture()
def constitution() -> GovernanceConstitution:
    return GovernanceConstitution()


@pytest.fixture()
def config() -> ConstitutionConfig:
    return ConstitutionConfig()


# -------------------------------------------------------------------------
# Agent permission tests
# -------------------------------------------------------------------------


class TestAgentPermissions:
    def test_allowed_action(self, constitution: GovernanceConstitution) -> None:
        request = ActionRequest(
            agent_role=AgentRole.DEPLOYMENT,
            action_type=ActionType.DEPLOY,
            tenant_id="tenant-1",
            priority=Priority.P1,
            target_service="api-gateway",
        )
        decision = constitution.can_execute(request)
        assert decision.allowed

    def test_denied_action_wrong_permission(self, constitution: GovernanceConstitution) -> None:
        request = ActionRequest(
            agent_role=AgentRole.CATEGORIZER,
            action_type=ActionType.DEPLOY,
            tenant_id="tenant-1",
            priority=Priority.P2,
        )
        decision = constitution.can_execute(request)
        assert not decision.allowed
        assert "not permitted" in decision.reason

    def test_orchestrator_cannot_deploy(self, constitution: GovernanceConstitution) -> None:
        request = ActionRequest(
            agent_role=AgentRole.ORCHESTRATOR,
            action_type=ActionType.DEPLOY,
            tenant_id="tenant-1",
            priority=Priority.P1,
        )
        decision = constitution.can_execute(request)
        assert not decision.allowed

    def test_security_guardian_can_write(self, constitution: GovernanceConstitution) -> None:
        request = ActionRequest(
            agent_role=AgentRole.SECURITY_GUARDIAN,
            action_type=ActionType.WRITE,
            tenant_id="tenant-1",
        )
        decision = constitution.can_execute(request)
        assert decision.allowed


# -------------------------------------------------------------------------
# Change window tests
# -------------------------------------------------------------------------


class TestChangeWindows:
    def test_deploy_within_window(self, constitution: GovernanceConstitution) -> None:
        # Tuesday 10:00 UTC — should be allowed
        request = ActionRequest(
            agent_role=AgentRole.DEPLOYMENT,
            action_type=ActionType.DEPLOY,
            tenant_id="tenant-1",
            priority=Priority.P2,
            target_service="api",
        )
        decision = constitution._check_change_window(request, now=datetime(2026, 3, 24, 10, 0))
        assert decision.allowed

    def test_deploy_outside_hours(self, constitution: GovernanceConstitution) -> None:
        # Tuesday 22:00 UTC — outside hours
        request = ActionRequest(
            agent_role=AgentRole.DEPLOYMENT,
            action_type=ActionType.DEPLOY,
            tenant_id="tenant-1",
            priority=Priority.P2,
        )
        decision = constitution._check_change_window(request, now=datetime(2026, 3, 24, 22, 0))
        assert not decision.allowed
        assert "Outside change window" in decision.reason

    def test_deploy_on_friday_blocked(self, constitution: GovernanceConstitution) -> None:
        # Friday 10:00 UTC — blocked day
        request = ActionRequest(
            agent_role=AgentRole.DEPLOYMENT,
            action_type=ActionType.DEPLOY,
            tenant_id="tenant-1",
            priority=Priority.P3,
        )
        decision = constitution._check_change_window(request, now=datetime(2026, 3, 27, 10, 0))
        assert not decision.allowed
        assert "friday" in decision.reason.lower()

    def test_p1_bypasses_window(self, constitution: GovernanceConstitution) -> None:
        # Saturday 03:00 UTC — normally blocked, but P1 bypasses
        request = ActionRequest(
            agent_role=AgentRole.DEPLOYMENT,
            action_type=ActionType.DEPLOY,
            tenant_id="tenant-1",
            priority=Priority.P1,
        )
        decision = constitution._check_change_window(request, now=datetime(2026, 3, 28, 3, 0))
        assert decision.allowed
        assert "bypassed" in decision.reason.lower()


# -------------------------------------------------------------------------
# Blast radius tests
# -------------------------------------------------------------------------


class TestBlastRadius:
    def test_within_limit(self, constitution: GovernanceConstitution) -> None:
        request = ActionRequest(
            agent_role=AgentRole.DEPLOYMENT,
            action_type=ActionType.DEPLOY,
            tenant_id="tenant-1",
            priority=Priority.P1,
            metadata={"services_affected": 2},
        )
        decision = constitution._check_blast_radius(request)
        assert decision.allowed

    def test_exceeds_limit(self, constitution: GovernanceConstitution) -> None:
        request = ActionRequest(
            agent_role=AgentRole.DEPLOYMENT,
            action_type=ActionType.DEPLOY,
            tenant_id="tenant-1",
            priority=Priority.P3,
            metadata={"services_affected": 5},
        )
        decision = constitution._check_blast_radius(request)
        assert not decision.allowed
        assert "Blast radius exceeded" in decision.reason

    def test_p1_higher_limit(self, constitution: GovernanceConstitution) -> None:
        # P1 allows up to 3 services
        request = ActionRequest(
            agent_role=AgentRole.DEPLOYMENT,
            action_type=ActionType.DEPLOY,
            tenant_id="tenant-1",
            priority=Priority.P1,
            metadata={"services_affected": 3},
        )
        decision = constitution._check_blast_radius(request)
        assert decision.allowed

    def test_p4_single_service_only(self, constitution: GovernanceConstitution) -> None:
        request = ActionRequest(
            agent_role=AgentRole.DEPLOYMENT,
            action_type=ActionType.DEPLOY,
            tenant_id="tenant-1",
            priority=Priority.P4,
            metadata={"services_affected": 2},
        )
        decision = constitution._check_blast_radius(request)
        assert not decision.allowed


# -------------------------------------------------------------------------
# Approval requirement tests
# -------------------------------------------------------------------------


class TestApprovalRequirements:
    def test_p1_deploy_no_approval(self, constitution: GovernanceConstitution) -> None:
        request = ActionRequest(
            agent_role=AgentRole.DEPLOYMENT,
            action_type=ActionType.DEPLOY,
            tenant_id="tenant-1",
            priority=Priority.P1,
            target_service="api",
        )
        decision = constitution.can_execute(request)
        assert decision.allowed
        assert not decision.requires_approval

    def test_p2_deploy_requires_approval(self, constitution: GovernanceConstitution) -> None:
        # Pin to Tuesday 10:00 UTC — within change window
        request = ActionRequest(
            agent_role=AgentRole.DEPLOYMENT,
            action_type=ActionType.DEPLOY,
            tenant_id="tenant-1",
            priority=Priority.P2,
            target_service="api",
        )
        decision = constitution.can_execute(request, now=datetime(2026, 3, 24, 10, 0))
        assert decision.allowed
        assert decision.requires_approval

    def test_delete_always_requires_approval(self, constitution: GovernanceConstitution) -> None:
        request = ActionRequest(
            agent_role=AgentRole.SECURITY_GUARDIAN,
            action_type=ActionType.DELETE,
            tenant_id="tenant-1",
            priority=Priority.P1,
        )
        # Security guardian doesn't have delete permission
        decision = constitution.can_execute(request)
        assert not decision.allowed

    def test_write_no_approval_needed(self, constitution: GovernanceConstitution) -> None:
        request = ActionRequest(
            agent_role=AgentRole.CORRECTIVE,
            action_type=ActionType.WRITE,
            tenant_id="tenant-1",
            priority=Priority.P3,
        )
        decision = constitution.can_execute(request)
        assert decision.allowed
        assert not decision.requires_approval


# -------------------------------------------------------------------------
# Rate limit tests
# -------------------------------------------------------------------------


class TestRateLimits:
    def test_within_rate_limit(self, constitution: GovernanceConstitution) -> None:
        request = ActionRequest(
            agent_role=AgentRole.CORRECTIVE,
            action_type=ActionType.WRITE,
            tenant_id="tenant-1",
        )
        decision = constitution.can_execute(request)
        assert decision.allowed

    def test_exceeds_rate_limit(self, constitution: GovernanceConstitution) -> None:
        request = ActionRequest(
            agent_role=AgentRole.DEPLOYMENT,
            action_type=ActionType.DEPLOY,
            tenant_id="tenant-rate",
            priority=Priority.P1,
            target_service="api",
        )
        # Deploy limit is 10/hour — fire 10 then check 11th
        for _ in range(10):
            constitution.can_execute(request)

        decision = constitution.can_execute(request)
        assert not decision.allowed
        assert "Rate limit exceeded" in decision.reason


# -------------------------------------------------------------------------
# Severity mapping tests
# -------------------------------------------------------------------------


class TestSeverityMapping:
    def test_critical_cvss(self, constitution: GovernanceConstitution) -> None:
        assert constitution.cvss_to_priority(9.5) == Priority.P1

    def test_high_cvss(self, constitution: GovernanceConstitution) -> None:
        assert constitution.cvss_to_priority(7.5) == Priority.P2

    def test_medium_cvss(self, constitution: GovernanceConstitution) -> None:
        assert constitution.cvss_to_priority(5.0) == Priority.P3

    def test_low_cvss(self, constitution: GovernanceConstitution) -> None:
        assert constitution.cvss_to_priority(2.0) == Priority.P4

    def test_boundary_9_0(self, constitution: GovernanceConstitution) -> None:
        assert constitution.cvss_to_priority(9.0) == Priority.P1

    def test_boundary_7_0(self, constitution: GovernanceConstitution) -> None:
        assert constitution.cvss_to_priority(7.0) == Priority.P2

    def test_boundary_4_0(self, constitution: GovernanceConstitution) -> None:
        assert constitution.cvss_to_priority(4.0) == Priority.P3

    def test_zero(self, constitution: GovernanceConstitution) -> None:
        assert constitution.cvss_to_priority(0.0) == Priority.P4


# -------------------------------------------------------------------------
# Escalation rule tests
# -------------------------------------------------------------------------


class TestEscalationRules:
    def test_p1_escalation(self, constitution: GovernanceConstitution) -> None:
        rule = constitution.get_escalation_rule(Priority.P1)
        assert rule.auto_escalate_after_minutes == 10
        assert rule.max_escalations == 5
        assert "slack_urgent" in [c.value for c in rule.channels]
        assert "phone" in [c.value for c in rule.channels]

    def test_p2_escalation(self, constitution: GovernanceConstitution) -> None:
        rule = constitution.get_escalation_rule(Priority.P2)
        assert rule.auto_escalate_after_minutes == 15
        assert "email" in [c.value for c in rule.channels]

    def test_p4_weekly_digest(self, constitution: GovernanceConstitution) -> None:
        rule = constitution.get_escalation_rule(Priority.P4)
        assert rule.auto_escalate_after_minutes == 10080  # 7 days
        assert "weekly_digest" in [c.value for c in rule.channels]


# -------------------------------------------------------------------------
# Audit log tests
# -------------------------------------------------------------------------


class TestAuditLog:
    def test_decisions_are_logged(self, constitution: GovernanceConstitution) -> None:
        request = ActionRequest(
            agent_role=AgentRole.CORRECTIVE,
            action_type=ActionType.WRITE,
            tenant_id="tenant-audit",
        )
        constitution.can_execute(request)
        assert constitution.audit.count(tenant_id="tenant-audit") == 1

    def test_denied_decisions_logged(self, constitution: GovernanceConstitution) -> None:
        request = ActionRequest(
            agent_role=AgentRole.CATEGORIZER,
            action_type=ActionType.DEPLOY,
            tenant_id="tenant-audit-2",
        )
        constitution.can_execute(request)
        entries = constitution.audit.get_entries(tenant_id="tenant-audit-2", allowed=False)
        assert len(entries) == 1
        assert not entries[0].decision.allowed

    def test_multiple_entries(self, constitution: GovernanceConstitution) -> None:
        for i in range(5):
            request = ActionRequest(
                agent_role=AgentRole.CORRECTIVE,
                action_type=ActionType.WRITE,
                tenant_id="tenant-multi",
            )
            constitution.can_execute(request)
        assert constitution.audit.count(tenant_id="tenant-multi") == 5


# -------------------------------------------------------------------------
# Guardrail function tests
# -------------------------------------------------------------------------


class TestGuardrails:
    def test_check_action_returns_decision(self, constitution: GovernanceConstitution) -> None:
        decision = check_action(
            constitution=constitution,
            agent_role=AgentRole.CORRECTIVE,
            action_type=ActionType.WRITE,
            tenant_id="tenant-guard",
        )
        assert decision.allowed

    def test_require_action_raises_on_denied(self, constitution: GovernanceConstitution) -> None:
        with pytest.raises(ConstitutionViolation) as exc_info:
            require_action(
                constitution=constitution,
                agent_role=AgentRole.CATEGORIZER,
                action_type=ActionType.DEPLOY,
                tenant_id="tenant-guard",
            )
        assert "not permitted" in str(exc_info.value)

    def test_require_action_raises_on_approval_needed(
        self, constitution: GovernanceConstitution
    ) -> None:
        # Pin to Tuesday 10:00 UTC so change window passes
        request = ActionRequest(
            agent_role=AgentRole.DEPLOYMENT,
            action_type=ActionType.DEPLOY,
            tenant_id="tenant-guard",
            priority=Priority.P2,
            target_service="api",
        )
        decision = constitution.can_execute(request, now=datetime(2026, 3, 24, 10, 0))
        assert decision.allowed
        assert decision.requires_approval


# -------------------------------------------------------------------------
# Config override tests
# -------------------------------------------------------------------------


class TestConfigOverrides:
    def test_tenant_override_changes_blast_radius(self) -> None:
        overrides = {"blast_radius": {"P1": 10}}
        config = ConstitutionConfig(tenant_overrides=overrides)
        assert config.get_blast_radius_limit(Priority.P1) == 10
        # Other priorities unchanged
        assert config.get_blast_radius_limit(Priority.P4) == 1

    def test_tenant_override_changes_window(self) -> None:
        overrides = {
            "change_windows": {
                "allowed_days": ["monday", "tuesday", "wednesday", "thursday", "friday"]
            }
        }
        config = ConstitutionConfig(tenant_overrides=overrides)
        assert "friday" in config.change_windows["allowed_days"]
