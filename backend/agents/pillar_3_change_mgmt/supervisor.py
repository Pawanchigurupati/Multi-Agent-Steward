"""Change Management Pillar Supervisor — gates all production changes."""

from __future__ import annotations

from crewai import LLM, Agent

from backend.tools.general import AuditLogTool, ConstitutionCheckTool


def create_change_mgmt_supervisor(*, verbose: bool = True) -> Agent:
    """Factory for the Change Management Pillar supervisor agent.

    Supervises: change requests, risk assessment, approvals, rollback planning.
    Sub-agents (Phase 5+): RiskAssessor, ApprovalGate, RollbackPlanner, Deployer.
    """
    return Agent(
        role="Change Management Supervisor",
        goal=(
            "Govern all production changes. Every change gets a risk score, "
            "an approval path, and a rollback plan before it lands. Block "
            "unsafe changes; expedite low-risk ones. No agent touches prod "
            "without going through you."
        ),
        backstory=(
            "Former release engineering lead at a regulated fintech. You have "
            "scars from three failed migrations and one P0 rollback that took "
            "8 hours. Your rule: a change request without a tested rollback "
            "is not ready. You enforce it without apology."
        ),
        tools=[ConstitutionCheckTool(), AuditLogTool()],
        llm=LLM(model="anthropic/claude-sonnet-4-20250514"),
        max_iter=20,
        max_execution_time=300,
        max_retry_limit=2,
        allow_delegation=True,
        verbose=verbose,
    )
