"""Unit tests for communication tools (Slack, Email, PagerDuty)."""

from __future__ import annotations

from unittest.mock import MagicMock

from backend.tools.comms import (
    EmailNotificationTool,
    PagerDutyTool,
    SlackNotificationTool,
)

# ---------------------------------------------------------------------------
# Slack
# ---------------------------------------------------------------------------


class TestSlackNotificationTool:
    def setup_method(self):
        self.tool = SlackNotificationTool(slack_bot_token="xoxb-test")

    def test_send_message(self, mock_slack):
        mock_client = MagicMock()
        mock_client.chat_postMessage.return_value = {"ts": "1234567890.123456"}
        mock_slack.WebClient.return_value = mock_client

        result = self.tool._run(channel="#ops-alerts", message="Server down")
        assert "SENT" in result
        assert "#ops-alerts" in result

    def test_critical_severity_prefix(self, mock_slack):
        mock_client = MagicMock()
        mock_client.chat_postMessage.return_value = {"ts": "123"}
        mock_slack.WebClient.return_value = mock_client

        self.tool._run(channel="#alerts", message="P1 incident", severity="critical")
        call_kwargs = mock_client.chat_postMessage.call_args[1]
        assert ":rotating_light:" in call_kwargs["text"]

    def test_threaded_reply(self, mock_slack):
        mock_client = MagicMock()
        mock_client.chat_postMessage.return_value = {"ts": "123"}
        mock_slack.WebClient.return_value = mock_client

        self.tool._run(
            channel="#ops",
            message="Update",
            thread_ts="1234567890.000001",
        )
        call_kwargs = mock_client.chat_postMessage.call_args[1]
        assert call_kwargs["thread_ts"] == "1234567890.000001"

    def test_slack_api_error(self, mock_slack):
        import sys

        SlackApiError = sys.modules["slack_sdk.errors"].SlackApiError

        mock_client = MagicMock()
        mock_client.chat_postMessage.side_effect = SlackApiError(
            message="channel_not_found",
            response={"error": "channel_not_found"},
        )
        mock_slack.WebClient.return_value = mock_client

        result = self.tool._run(channel="#nonexistent", message="test")
        assert "ERROR" in result
        assert "channel_not_found" in result


# ---------------------------------------------------------------------------
# Email
# ---------------------------------------------------------------------------


class TestEmailNotificationTool:
    def setup_method(self):
        self.tool = EmailNotificationTool(
            sendgrid_api_key="SG.test",
            default_from_email="bot@example.com",
        )

    def test_send_email(self, mock_sendgrid):
        mock_sg = MagicMock()
        mock_sg.send.return_value = MagicMock(status_code=202)
        mock_sendgrid.SendGridAPIClient.return_value = mock_sg

        result = self.tool._run(
            to_emails=["user@example.com"],
            subject="Alert: P2 incident",
            body_html="<h1>Incident</h1>",
        )
        assert "SENT" in result
        assert "status=202" in result

    def test_send_failure(self, mock_sendgrid):
        mock_sendgrid.SendGridAPIClient.side_effect = Exception("Invalid API key")

        result = self.tool._run(
            to_emails=["user@example.com"],
            subject="Test",
            body_html="<p>Test</p>",
        )
        assert "ERROR" in result


# ---------------------------------------------------------------------------
# PagerDuty
# ---------------------------------------------------------------------------


class TestPagerDutyTool:
    def setup_method(self):
        self.tool = PagerDutyTool()

    def test_trigger_incident(self, mock_requests):
        mock_resp = MagicMock()
        mock_resp.json.return_value = {"dedup_key": "svc-abc-123"}
        mock_resp.raise_for_status = MagicMock()
        mock_requests.post.return_value = mock_resp

        result = self.tool._run(
            routing_key="R0xxx",
            summary="Database connection pool exhausted",
            severity="critical",
        )
        assert "TRIGGERED" in result
        assert "svc-abc-123" in result

    def test_dedup_key_passed(self, mock_requests):
        mock_resp = MagicMock()
        mock_resp.json.return_value = {"dedup_key": "my-key"}
        mock_resp.raise_for_status = MagicMock()
        mock_requests.post.return_value = mock_resp

        self.tool._run(
            routing_key="R0xxx",
            summary="Test",
            dedup_key="my-key",
        )
        payload = mock_requests.post.call_args[1]["json"]
        assert payload["dedup_key"] == "my-key"

    def test_api_error(self, mock_requests):
        mock_requests.post.side_effect = Exception("Timeout")

        result = self.tool._run(routing_key="R0xxx", summary="Test")
        assert "ERROR" in result
