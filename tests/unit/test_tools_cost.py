"""Unit tests for cost tracking tools (AWS Cost Explorer, GCP Billing)."""

from __future__ import annotations

from unittest.mock import MagicMock

from backend.tools.cost import AWSCostExplorerTool, GCPBillingTool

# ---------------------------------------------------------------------------
# AWS Cost Explorer
# ---------------------------------------------------------------------------


class TestAWSCostExplorerTool:
    def setup_method(self):
        self.tool = AWSCostExplorerTool(region_name="us-east-1")

    def test_returns_cost_breakdown(self, mock_boto3):
        mock_client = MagicMock()
        mock_client.get_cost_and_usage.return_value = {
            "ResultsByTime": [
                {
                    "Groups": [
                        {
                            "Keys": ["Amazon EC2"],
                            "Metrics": {"UnblendedCost": {"Amount": "150.00"}},
                        },
                        {"Keys": ["Amazon S3"], "Metrics": {"UnblendedCost": {"Amount": "25.50"}}},
                    ]
                },
                {
                    "Groups": [
                        {
                            "Keys": ["Amazon EC2"],
                            "Metrics": {"UnblendedCost": {"Amount": "160.00"}},
                        },
                        {"Keys": ["Amazon S3"], "Metrics": {"UnblendedCost": {"Amount": "28.00"}}},
                    ]
                },
            ]
        }
        mock_boto3.client.return_value = mock_client

        result = self.tool._run(days=7, granularity="DAILY")
        assert "AWS COSTS" in result
        assert "Amazon EC2" in result
        assert "Amazon S3" in result
        assert "Total:" in result

    def test_no_data(self, mock_boto3):
        mock_client = MagicMock()
        mock_client.get_cost_and_usage.return_value = {"ResultsByTime": []}
        mock_boto3.client.return_value = mock_client

        result = self.tool._run(days=7)
        assert "NO_DATA" in result

    def test_api_error(self, mock_boto3):
        mock_client = MagicMock()
        mock_client.get_cost_and_usage.side_effect = Exception("AccessDenied")
        mock_boto3.client.return_value = mock_client

        result = self.tool._run()
        assert "ERROR" in result


# ---------------------------------------------------------------------------
# GCP Billing
# ---------------------------------------------------------------------------


class TestGCPBillingTool:
    def setup_method(self):
        self.tool = GCPBillingTool()

    def test_returns_billing_data(self, mock_bigquery):
        mock_client = MagicMock()
        row1 = MagicMock()
        row1.service = "Compute Engine"
        row1.total_cost = 500.0
        row1.total_credits = -50.0
        row2 = MagicMock()
        row2.service = "Cloud Storage"
        row2.total_cost = 80.0
        row2.total_credits = -5.0

        mock_client.query.return_value.result.return_value = [row1, row2]
        mock_bigquery.Client.return_value = mock_client

        result = self.tool._run(project_id="my-project")
        assert "GCP COSTS" in result
        assert "Compute Engine" in result
        assert "Cloud Storage" in result

    def test_no_billing_data(self, mock_bigquery):
        mock_client = MagicMock()
        mock_client.query.return_value.result.return_value = []
        mock_bigquery.Client.return_value = mock_client

        result = self.tool._run(project_id="empty-project")
        assert "NO_DATA" in result

    def test_query_error(self, mock_bigquery):
        mock_client = MagicMock()
        mock_client.query.return_value.result.side_effect = Exception("Table not found")
        mock_bigquery.Client.return_value = mock_client

        result = self.tool._run(project_id="bad-project")
        assert "ERROR" in result
