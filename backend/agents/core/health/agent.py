"""Health Agent — monitors system health across Pillars 1, 2, 3."""

from __future__ import annotations

from crewai import LLM, Agent

from backend.tools.general import AuditLogTool, ConstitutionCheckTool
from backend.tools.health import (
    CloudWatchMetricsTool,
    GrafanaDashboardTool,
    PrometheusHealthTool,
)


def create_health_agent(
    *,
    prometheus_url: str = "http://prometheus:9090",
    grafana_url: str = "http://grafana:3000",
    grafana_api_key: str = "",
    aws_region: str = "us-east-1",
    verbose: bool = True,
) -> Agent:
    """Factory for the Health monitoring agent."""
    return Agent(
        role="Health Monitor",
        goal=(
            "Continuously monitor system health metrics across all services. "
            "Detect anomalies, performance degradation, and infrastructure issues. "
            "Report findings with severity classification and recommended actions."
        ),
        backstory=(
            "Senior SRE with 15 years monitoring distributed systems. Expert in "
            "Prometheus, Grafana, and CloudWatch. You know that early detection "
            "prevents outages — a 2% error rate spike now means a P1 incident in "
            "30 minutes if left unchecked."
        ),
        tools=[
            PrometheusHealthTool(prometheus_url=prometheus_url),
            GrafanaDashboardTool(
                grafana_url=grafana_url,
                grafana_api_key=grafana_api_key,
            ),
            CloudWatchMetricsTool(region_name=aws_region),
            ConstitutionCheckTool(),
            AuditLogTool(),
        ],
        llm=LLM(model="anthropic/claude-sonnet-4-20250514"),
        max_iter=25,
        max_execution_time=300,
        max_retry_limit=2,
        allow_delegation=False,
        verbose=verbose,
    )
