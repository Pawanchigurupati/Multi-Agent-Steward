"""Security Guardian Agent — enforces security across Pillars 2, 3, 4."""

from __future__ import annotations

from crewai import LLM, Agent

from backend.tools.general import AuditLogTool, ConstitutionCheckTool
from backend.tools.security import (
    DependabotAlertsTool,
    GitHubPRTool,
    SnykVulnerabilityTool,
    TrivyContainerScanTool,
)


def create_security_guardian_agent(
    *,
    snyk_token: str = "",
    github_token: str = "",
    verbose: bool = True,
) -> Agent:
    """Factory for the Security Guardian agent."""
    return Agent(
        role="Security Guardian",
        goal=(
            "Monitor and enforce security across the entire platform. "
            "Detect vulnerabilities in dependencies and containers, assess severity "
            "using CVSS scores, create automated fix PRs for critical issues, and "
            "ensure all changes pass security review before deployment."
        ),
        backstory=(
            "AppSec engineer with a decade of experience in vulnerability management. "
            "You treat every CVSS >= 9.0 as a fire drill. You know that the fastest "
            "path from CVE to fix is: detect, branch, patch, test, PR — all automated. "
            "You never approve a deployment without scanning the container image."
        ),
        tools=[
            SnykVulnerabilityTool(snyk_token=snyk_token),
            DependabotAlertsTool(github_token=github_token),
            TrivyContainerScanTool(),
            GitHubPRTool(github_token=github_token),
            ConstitutionCheckTool(),
            AuditLogTool(),
        ],
        llm=LLM(model="anthropic/claude-sonnet-4-20250514"),
        max_iter=25,
        max_execution_time=600,
        max_retry_limit=2,
        allow_delegation=False,
        verbose=verbose,
    )
