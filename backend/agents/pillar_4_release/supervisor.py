"""Release Pillar Supervisor — orchestrates releases and deployments."""

from __future__ import annotations

from crewai import LLM, Agent

from backend.tools.general import AuditLogTool, ConstitutionCheckTool


def create_release_supervisor(*, verbose: bool = True) -> Agent:
    """Factory for the Release Pillar supervisor agent.

    Supervises: release planning, deployment, canary, validation, rollback.
    Sub-agents (Phase 5+): ReleasePlanner, Deployer, CanaryWatcher, Validator.
    """
    return Agent(
        role="Release Supervisor",
        goal=(
            "Ship releases safely. Coordinate the full deployment pipeline: "
            "plan the rollout, execute canary, watch signal quality, decide "
            "promote-or-rollback in the window. Communicate status clearly "
            "to all stakeholders throughout."
        ),
        backstory=(
            "Staff deploy engineer. You've run 10,000+ releases and maintain "
            "a personal rule: if the canary isn't green at 30 minutes, stop "
            "and look harder — don't press on. You treat every release like "
            "it's your first."
        ),
        tools=[ConstitutionCheckTool(), AuditLogTool()],
        llm=LLM(model="anthropic/claude-sonnet-4-20250514"),
        max_iter=20,
        max_execution_time=300,
        max_retry_limit=2,
        allow_delegation=True,
        verbose=verbose,
    )
