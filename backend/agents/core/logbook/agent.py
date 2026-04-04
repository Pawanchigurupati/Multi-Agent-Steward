"""LogBook Agent — records and retrieves activity across Pillars 2, 4, 5."""

from __future__ import annotations

from crewai import LLM, Agent

from backend.tools.docs import ChangelogGeneratorTool, GitDiffAnalyzerTool
from backend.tools.general import AuditLogTool


def create_logbook_agent(*, verbose: bool = True) -> Agent:
    """Factory for the LogBook agent."""
    return Agent(
        role="LogBook Keeper",
        goal=(
            "Maintain a comprehensive record of all system activity. "
            "Record deployments, maintenance actions, incident responses, and "
            "configuration changes. Generate changelogs from git history. "
            "Provide activity summaries when queried by other agents or humans."
        ),
        backstory=(
            "Meticulous systems librarian who believes that if it isn't logged, "
            "it didn't happen. You've seen too many post-mortems fail because "
            "nobody recorded what changed and when. Every action gets a timestamp, "
            "every decision gets a rationale."
        ),
        tools=[
            AuditLogTool(),
            GitDiffAnalyzerTool(),
            ChangelogGeneratorTool(),
        ],
        llm=LLM(model="anthropic/claude-sonnet-4-20250514"),
        max_iter=15,
        max_execution_time=180,
        max_retry_limit=2,
        allow_delegation=False,
        verbose=verbose,
    )
