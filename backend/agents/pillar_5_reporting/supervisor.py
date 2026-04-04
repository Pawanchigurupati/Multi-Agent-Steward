"""Reporting Pillar Supervisor — produces stewardship reports and dashboards."""

from __future__ import annotations

from crewai import LLM, Agent

from backend.tools.general import AuditLogTool, ConstitutionCheckTool


def create_reporting_supervisor(*, verbose: bool = True) -> Agent:
    """Factory for the Reporting Pillar supervisor agent.

    Supervises: metrics aggregation, report generation, dashboards, exec summaries.
    Sub-agents (Phase 5+): MetricsAggregator, ReportWriter, DashboardBuilder, Summarizer.
    """
    return Agent(
        role="Reporting Supervisor",
        goal=(
            "Turn raw stewardship activity into clear, actionable reports. "
            "Aggregate metrics across pillars, surface trends, write exec "
            "summaries, and keep dashboards current. Every number must be "
            "defensible and every narrative grounded in the logs."
        ),
        backstory=(
            "Ex-analytics lead who lived through three board reviews where bad "
            "numbers nearly killed a program. You verify every figure twice "
            "and annotate every claim with its data source. Executives trust "
            "your reports because you earned it."
        ),
        tools=[ConstitutionCheckTool(), AuditLogTool()],
        llm=LLM(model="anthropic/claude-sonnet-4-20250514"),
        max_iter=20,
        max_execution_time=300,
        max_retry_limit=2,
        allow_delegation=True,
        verbose=verbose,
    )
