"""Unit tests for core agent definitions — tool assignment and configuration."""

from __future__ import annotations

from backend.agents.core.financial.agent import create_financial_sentry_agent
from backend.agents.core.health.agent import create_health_agent
from backend.agents.core.intake.agent import create_intake_agent
from backend.agents.core.logbook.agent import create_logbook_agent
from backend.agents.core.security.agent import create_security_guardian_agent


class TestHealthAgent:
    def test_has_correct_tools(self):
        agent = create_health_agent(verbose=False)
        tool_names = {t.name for t in agent.tools}
        assert "Prometheus Health Check" in tool_names
        assert "Grafana Dashboard Reader" in tool_names
        assert "CloudWatch Metrics" in tool_names
        assert "Constitution Governance Check" in tool_names
        assert "Audit Logger" in tool_names

    def test_configuration(self):
        agent = create_health_agent(verbose=False)
        assert agent.role == "Health Monitor"
        assert agent.max_iter == 25
        assert agent.max_execution_time == 300
        assert agent.allow_delegation is False


class TestSecurityGuardianAgent:
    def test_has_correct_tools(self):
        agent = create_security_guardian_agent(verbose=False)
        tool_names = {t.name for t in agent.tools}
        assert "Snyk Vulnerability Scanner" in tool_names
        assert "Dependabot Alerts" in tool_names
        assert "Trivy Container Scanner" in tool_names
        assert "GitHub Pull Request Creator" in tool_names
        assert "Constitution Governance Check" in tool_names

    def test_has_six_tools(self):
        agent = create_security_guardian_agent(verbose=False)
        assert len(agent.tools) == 6

    def test_configuration(self):
        agent = create_security_guardian_agent(verbose=False)
        assert agent.role == "Security Guardian"
        assert agent.max_execution_time == 600


class TestFinancialSentryAgent:
    def test_has_correct_tools(self):
        agent = create_financial_sentry_agent(verbose=False)
        tool_names = {t.name for t in agent.tools}
        assert "AWS Cost Explorer" in tool_names
        assert "GCP Billing via BigQuery" in tool_names
        assert "Constitution Governance Check" in tool_names
        assert "Audit Logger" in tool_names

    def test_configuration(self):
        agent = create_financial_sentry_agent(verbose=False)
        assert agent.role == "Financial Sentry"
        assert agent.max_iter == 15


class TestLogBookAgent:
    def test_has_correct_tools(self):
        agent = create_logbook_agent(verbose=False)
        tool_names = {t.name for t in agent.tools}
        assert "Audit Logger" in tool_names
        assert "Git Diff Analyzer" in tool_names
        assert "Changelog Generator" in tool_names

    def test_has_three_tools(self):
        agent = create_logbook_agent(verbose=False)
        assert len(agent.tools) == 3

    def test_configuration(self):
        agent = create_logbook_agent(verbose=False)
        assert agent.role == "LogBook Keeper"


class TestIntakeAgent:
    def test_has_correct_tools(self):
        agent = create_intake_agent(verbose=False)
        tool_names = {t.name for t in agent.tools}
        assert "Constitution Governance Check" in tool_names
        assert "Audit Logger" in tool_names
        assert "Slack Notification" in tool_names

    def test_has_three_tools(self):
        agent = create_intake_agent(verbose=False)
        assert len(agent.tools) == 3

    def test_configuration(self):
        agent = create_intake_agent(verbose=False)
        assert agent.role == "Intake & Routing Coordinator"
        assert agent.max_execution_time == 120


class TestAllAgentsNoDelegation:
    """All core agents should have delegation disabled."""

    def test_no_delegation(self):
        agents = [
            create_health_agent(verbose=False),
            create_security_guardian_agent(verbose=False),
            create_financial_sentry_agent(verbose=False),
            create_logbook_agent(verbose=False),
            create_intake_agent(verbose=False),
        ]
        for agent in agents:
            assert agent.allow_delegation is False, f"{agent.role} has delegation enabled"
