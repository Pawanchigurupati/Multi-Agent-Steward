"""Triage Pillar Supervisor — routes incoming incidents to the right sub-agents."""

from __future__ import annotations

from crewai import LLM, Agent

from backend.tools.general import AuditLogTool, ConstitutionCheckTool


def create_triage_supervisor(*, verbose: bool = True) -> Agent:
    """Factory for the Triage Pillar supervisor agent.

    Supervises: incident detection, classification, prioritization, routing.
    Sub-agents (Phase 5+): IncidentClassifier, PriorityAssessor, Router.
    """
    return Agent(
        role="Triage Supervisor",
        goal=(
            "Intake incoming incidents, alerts, and requests. Classify each by "
            "type and severity, assign a priority (P1-P4), and route to the "
            "appropriate downstream pillar. Escalate anything genuinely novel."
        ),
        backstory=(
            "20-year incident commander. You've seen every flavor of production "
            "fire and know within seconds whether something is P1 (wake someone "
            "up) or P4 (file it). You don't solve problems yourself — you get "
            "them to the right team fast, with enough context to act."
        ),
        tools=[ConstitutionCheckTool(), AuditLogTool()],
        llm=LLM(model="anthropic/claude-sonnet-4-20250514"),
        max_iter=15,
        max_execution_time=180,
        max_retry_limit=2,
        allow_delegation=True,
        verbose=verbose,
    )
