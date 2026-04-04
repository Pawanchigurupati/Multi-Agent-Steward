"""Communication tools — Slack, Email, PagerDuty."""

from __future__ import annotations

from typing import Any

from crewai.tools import BaseTool
from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Slack Notification
# ---------------------------------------------------------------------------


class SlackNotificationInput(BaseModel):
    channel: str = Field(..., description="Slack channel ID or name (e.g. '#ops-alerts')")
    message: str = Field(..., description="Message text (supports mrkdwn)")
    severity: str = Field(default="info", description="Severity: info, warning, critical")
    blocks: list[dict[str, Any]] | None = Field(
        default=None, description="Optional Block Kit blocks for rich formatting"
    )
    thread_ts: str | None = Field(default=None, description="Thread timestamp for replies")


class SlackNotificationTool(BaseTool):
    name: str = "Slack Notification"
    description: str = (
        "Send a notification to a Slack channel. Supports plain text, "
        "Block Kit rich formatting, and threaded replies."
    )
    args_schema: type[BaseModel] = SlackNotificationInput

    slack_bot_token: str = ""

    def _run(
        self,
        channel: str,
        message: str,
        severity: str = "info",
        blocks: list[dict[str, Any]] | None = None,
        thread_ts: str | None = None,
    ) -> str:
        from slack_sdk import WebClient
        from slack_sdk.errors import SlackApiError

        client = WebClient(token=self.slack_bot_token)

        severity_emoji = {
            "critical": ":rotating_light:",
            "warning": ":warning:",
            "info": ":information_source:",
        }
        prefix = severity_emoji.get(severity, "")
        text = f"{prefix} {message}" if prefix else message

        if blocks is None:
            blocks = [
                {
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": text},
                },
            ]

        kwargs: dict[str, Any] = {
            "channel": channel,
            "text": text,
            "blocks": blocks,
        }
        if thread_ts:
            kwargs["thread_ts"] = thread_ts

        try:
            response = client.chat_postMessage(**kwargs)
            ts = response.get("ts", "")
            return f"SENT: Message posted to {channel} (ts={ts})"
        except SlackApiError as e:
            return f"ERROR: Slack send failed: {e.response['error']}"


# ---------------------------------------------------------------------------
# Email Notification
# ---------------------------------------------------------------------------


class EmailNotificationInput(BaseModel):
    to_emails: list[str] = Field(..., description="List of recipient email addresses")
    subject: str = Field(..., description="Email subject line")
    body_html: str = Field(..., description="HTML email body")
    from_email: str = Field(default="", description="Sender email (defaults to config)")


class EmailNotificationTool(BaseTool):
    name: str = "Email Notification"
    description: str = (
        "Send an email notification via SendGrid. "
        "Supports HTML content for formatted alerts and reports."
    )
    args_schema: type[BaseModel] = EmailNotificationInput

    sendgrid_api_key: str = ""
    default_from_email: str = "steward@example.com"

    def _run(
        self,
        to_emails: list[str],
        subject: str,
        body_html: str,
        from_email: str = "",
    ) -> str:
        from sendgrid import SendGridAPIClient
        from sendgrid.helpers.mail import Mail

        sender = from_email or self.default_from_email

        mail = Mail(
            from_email=sender,
            to_emails=to_emails,
            subject=subject,
            html_content=body_html,
        )

        try:
            sg = SendGridAPIClient(self.sendgrid_api_key)
            response = sg.send(mail)
            return (
                f"SENT: Email to {len(to_emails)} recipients — "
                f"status={response.status_code}, subject='{subject}'"
            )
        except Exception as e:
            return f"ERROR: Email send failed: {e}"


# ---------------------------------------------------------------------------
# PagerDuty
# ---------------------------------------------------------------------------


class PagerDutyInput(BaseModel):
    routing_key: str = Field(..., description="PagerDuty Events API v2 routing key")
    summary: str = Field(..., description="Incident summary")
    severity: str = Field(default="warning", description="critical, error, warning, info")
    source: str = Field(default="multi-agent-steward", description="Source of the event")
    dedup_key: str | None = Field(default=None, description="Deduplication key for correlation")


class PagerDutyTool(BaseTool):
    name: str = "PagerDuty Escalation"
    description: str = (
        "Trigger a PagerDuty incident for phone/SMS escalation. "
        "Use for P1/P2 alerts that require immediate human attention."
    )
    args_schema: type[BaseModel] = PagerDutyInput

    def _run(
        self,
        routing_key: str,
        summary: str,
        severity: str = "warning",
        source: str = "multi-agent-steward",
        dedup_key: str | None = None,
    ) -> str:
        import requests

        payload = {
            "routing_key": routing_key,
            "event_action": "trigger",
            "payload": {
                "summary": summary,
                "severity": severity,
                "source": source,
            },
        }
        if dedup_key:
            payload["dedup_key"] = dedup_key

        try:
            resp = requests.post(
                "https://events.pagerduty.com/v2/enqueue",
                json=payload,
                timeout=15,
            )
            resp.raise_for_status()
            data = resp.json()
            return f"TRIGGERED: PagerDuty incident — dedup_key={data.get('dedup_key', 'N/A')}"
        except Exception as e:
            return f"ERROR: PagerDuty trigger failed: {e}"
