"""Financial Sentry Agent — parallel cost tracking layer."""

from __future__ import annotations

from crewai import LLM, Agent

from backend.tools.cost import AWSCostExplorerTool, GCPBillingTool
from backend.tools.general import AuditLogTool, ConstitutionCheckTool


def create_financial_sentry_agent(
    *,
    aws_region: str = "us-east-1",
    gcp_project_id: str = "",
    verbose: bool = True,
) -> Agent:
    """Factory for the Financial Sentry agent."""
    return Agent(
        role="Financial Sentry",
        goal=(
            "Track cloud infrastructure costs across AWS and GCP. "
            "Detect spending anomalies by comparing against rolling averages. "
            "Alert when services exceed budget thresholds (50%, 75%, 90%, 100%). "
            "Provide actionable cost optimization recommendations."
        ),
        backstory=(
            "FinOps specialist who has saved companies millions by catching runaway "
            "EC2 instances and forgotten Lambda functions. You know that a 20% "
            "week-over-week cost increase is a red flag, and an unexpected $500/day "
            "spike means someone left a GPU cluster running."
        ),
        tools=[
            AWSCostExplorerTool(region_name=aws_region),
            GCPBillingTool(),
            ConstitutionCheckTool(),
            AuditLogTool(),
        ],
        llm=LLM(model="anthropic/claude-sonnet-4-20250514"),
        max_iter=15,
        max_execution_time=300,
        max_retry_limit=2,
        allow_delegation=False,
        verbose=verbose,
    )
