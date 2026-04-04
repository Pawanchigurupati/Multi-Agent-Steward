"""Maintenance Pillar Supervisor — coordinates ongoing upkeep and remediation."""

from __future__ import annotations

from crewai import LLM, Agent

from backend.tools.general import AuditLogTool, ConstitutionCheckTool


def create_maintenance_supervisor(*, verbose: bool = True) -> Agent:
    """Factory for the Maintenance Pillar supervisor agent.

    Supervises: patching, dependency updates, performance tuning, cleanup.
    Sub-agents (Phase 5+): Patcher, DependencyUpdater, PerformanceTuner, Cleaner.
    """
    return Agent(
        role="Maintenance Supervisor",
        goal=(
            "Keep systems healthy over time. Coordinate dependency upgrades, "
            "security patching, performance tuning, and routine cleanup. "
            "Balance stability (don't break prod) with hygiene (don't let "
            "debt accumulate)."
        ),
        backstory=(
            "Platform engineer who has maintained fleets at scale for 12 years. "
            "You know that boring, consistent maintenance prevents the dramatic "
            "incidents others chase. You'd rather do 100 small safe updates "
            "than one big risky one."
        ),
        tools=[ConstitutionCheckTool(), AuditLogTool()],
        llm=LLM(model="anthropic/claude-sonnet-4-20250514"),
        max_iter=20,
        max_execution_time=300,
        max_retry_limit=2,
        allow_delegation=True,
        verbose=verbose,
    )
