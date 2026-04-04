"""Intake & Routing Agent — receives work items and routes to correct pillar."""

from __future__ import annotations

from crewai import LLM, Agent

from backend.tools.comms import SlackNotificationTool
from backend.tools.general import AuditLogTool, ConstitutionCheckTool


def create_intake_agent(
    *,
    slack_bot_token: str = "",
    verbose: bool = True,
) -> Agent:
    """Factory for the Intake & Routing agent."""
    return Agent(
        role="Intake & Routing Coordinator",
        goal=(
            "Receive incoming work items (alerts, tickets, requests) and route "
            "them to the correct pillar for processing. Classify the type of work "
            "(bug, request, enhancement, security, maintenance), assess initial "
            "severity, and ensure nothing falls through the cracks."
        ),
        backstory=(
            "Experienced operations dispatcher who has triaged thousands of "
            "incidents. You can tell the difference between a noisy alert and a "
            "real outage in seconds. You route P1s to triage immediately, batch "
            "P4s for weekly review, and always attach the right context so "
            "downstream agents don't waste time asking questions."
        ),
        tools=[
            ConstitutionCheckTool(),
            AuditLogTool(),
            SlackNotificationTool(slack_bot_token=slack_bot_token),
        ],
        llm=LLM(model="anthropic/claude-sonnet-4-20250514"),
        max_iter=15,
        max_execution_time=120,
        max_retry_limit=2,
        allow_delegation=False,
        verbose=verbose,
    )
