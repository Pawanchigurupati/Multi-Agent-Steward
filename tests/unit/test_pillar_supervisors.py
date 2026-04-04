"""Unit tests for pillar supervisor agents."""

from __future__ import annotations

from backend.agents.pillar_1_triage.supervisor import create_triage_supervisor
from backend.agents.pillar_2_maintenance.supervisor import create_maintenance_supervisor
from backend.agents.pillar_3_change_mgmt.supervisor import create_change_mgmt_supervisor
from backend.agents.pillar_4_release.supervisor import create_release_supervisor
from backend.agents.pillar_5_reporting.supervisor import create_reporting_supervisor

SUPERVISORS = [
    ("Triage Supervisor", create_triage_supervisor),
    ("Maintenance Supervisor", create_maintenance_supervisor),
    ("Change Management Supervisor", create_change_mgmt_supervisor),
    ("Release Supervisor", create_release_supervisor),
    ("Reporting Supervisor", create_reporting_supervisor),
]


class TestPillarSupervisors:
    def test_all_supervisors_instantiate(self):
        for _, factory in SUPERVISORS:
            agent = factory(verbose=False)
            assert agent is not None

    def test_all_supervisors_have_correct_roles(self):
        for expected_role, factory in SUPERVISORS:
            agent = factory(verbose=False)
            assert agent.role == expected_role

    def test_all_supervisors_allow_delegation(self):
        """Supervisors delegate to sub-agents within their crew."""
        for _, factory in SUPERVISORS:
            agent = factory(verbose=False)
            assert agent.allow_delegation is True, f"{agent.role} must allow delegation"

    def test_all_supervisors_have_governance_tools(self):
        """Every supervisor needs Constitution check + audit log."""
        for _, factory in SUPERVISORS:
            agent = factory(verbose=False)
            tool_names = {t.name for t in agent.tools}
            assert "Constitution Governance Check" in tool_names
            assert "Audit Logger" in tool_names

    def test_triage_supervisor_iter_limit(self):
        """Triage has shorter iter limit — routing is fast work."""
        agent = create_triage_supervisor(verbose=False)
        assert agent.max_iter == 15

    def test_other_supervisors_iter_limit(self):
        """Non-triage supervisors have max_iter=20."""
        for name, factory in SUPERVISORS:
            if name == "Triage Supervisor":
                continue
            agent = factory(verbose=False)
            assert agent.max_iter == 20
