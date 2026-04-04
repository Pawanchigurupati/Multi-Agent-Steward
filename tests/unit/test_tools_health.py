"""Unit tests for health monitoring tools (Prometheus, Grafana, CloudWatch)."""

from __future__ import annotations

from unittest.mock import MagicMock

from backend.tools.health import (
    CloudWatchMetricsTool,
    GrafanaDashboardTool,
    PrometheusHealthTool,
)

# ---------------------------------------------------------------------------
# Prometheus
# ---------------------------------------------------------------------------


class TestPrometheusHealthTool:
    def setup_method(self):
        self.tool = PrometheusHealthTool(prometheus_url="http://test:9090")

    def test_critical_error_rate(self, mock_prometheus):
        mock_prom = MagicMock()
        mock_prom.custom_query.return_value = [
            {"value": [1711641600, "0.98"]},
            {"value": [1711641660, "0.97"]},
        ]
        mock_prometheus.PrometheusConnect.return_value = mock_prom

        result = self.tool._run(
            query="rate(http_errors[5m])",
            service_name="api-gateway",
        )
        assert "CRITICAL" in result
        assert "api-gateway" in result

    def test_warning_threshold(self, mock_prometheus):
        mock_prom = MagicMock()
        mock_prom.custom_query.return_value = [{"value": [0, "0.85"]}]
        mock_prometheus.PrometheusConnect.return_value = mock_prom

        result = self.tool._run(query="rate(errors[5m])")
        assert "WARNING" in result

    def test_healthy_status(self, mock_prometheus):
        mock_prom = MagicMock()
        mock_prom.custom_query.return_value = [{"value": [0, "0.02"]}]
        mock_prometheus.PrometheusConnect.return_value = mock_prom

        result = self.tool._run(query="rate(errors[5m])", service_name="web")
        assert "HEALTHY" in result

    def test_no_data_returns_no_data(self, mock_prometheus):
        mock_prom = MagicMock()
        mock_prom.custom_query.return_value = []
        mock_prometheus.PrometheusConnect.return_value = mock_prom

        result = self.tool._run(query="up", service_name="dead-service")
        assert "NO_DATA" in result
        assert "dead-service" in result

    def test_connection_error(self, mock_prometheus):
        mock_prom = MagicMock()
        mock_prom.custom_query.side_effect = ConnectionError("refused")
        mock_prometheus.PrometheusConnect.return_value = mock_prom

        result = self.tool._run(query="up")
        assert "ERROR" in result

    def test_elevated_threshold(self, mock_prometheus):
        mock_prom = MagicMock()
        mock_prom.custom_query.return_value = [{"value": [0, "0.60"]}]
        mock_prometheus.PrometheusConnect.return_value = mock_prom

        result = self.tool._run(query="metric")
        assert "ELEVATED" in result


# ---------------------------------------------------------------------------
# Grafana
# ---------------------------------------------------------------------------


class TestGrafanaDashboardTool:
    def setup_method(self):
        self.tool = GrafanaDashboardTool(grafana_url="http://test:3000", grafana_api_key="test-key")

    def test_fetch_dashboard_panels(self, mock_grafana):
        mock_api = MagicMock()
        mock_api.dashboard.get_dashboard.return_value = {
            "dashboard": {
                "title": "API Health",
                "panels": [
                    {
                        "id": 1,
                        "title": "Error Rate",
                        "type": "graph",
                        "targets": [{"expr": "rate(errors[5m])"}],
                    },
                    {
                        "id": 2,
                        "title": "Latency",
                        "type": "graph",
                        "targets": [{"expr": "histogram_quantile(0.95, rate(http_duration[5m]))"}],
                    },
                ],
            }
        }
        mock_grafana.GrafanaApi.from_url.return_value = mock_api

        result = self.tool._run(dashboard_uid="api-health")
        assert "API Health" in result
        assert "Error Rate" in result
        assert "Latency" in result

    def test_specific_panel(self, mock_grafana):
        mock_api = MagicMock()
        mock_api.dashboard.get_dashboard.return_value = {
            "dashboard": {
                "title": "Overview",
                "panels": [
                    {"id": 1, "title": "Panel A", "type": "stat", "targets": []},
                    {"id": 2, "title": "Panel B", "type": "graph", "targets": []},
                ],
            }
        }
        mock_grafana.GrafanaApi.from_url.return_value = mock_api

        result = self.tool._run(dashboard_uid="overview", panel_id=2)
        assert "Panel B" in result
        assert "Panel A" not in result

    def test_dashboard_not_found(self, mock_grafana):
        mock_api = MagicMock()
        mock_api.dashboard.get_dashboard.side_effect = Exception("Not found")
        mock_grafana.GrafanaApi.from_url.return_value = mock_api

        result = self.tool._run(dashboard_uid="missing")
        assert "ERROR" in result


# ---------------------------------------------------------------------------
# CloudWatch
# ---------------------------------------------------------------------------


class TestCloudWatchMetricsTool:
    def setup_method(self):
        self.tool = CloudWatchMetricsTool(region_name="us-east-1")

    def test_returns_metric_stats(self, mock_boto3):
        from datetime import UTC, datetime

        mock_client = MagicMock()
        mock_client.get_metric_statistics.return_value = {
            "Datapoints": [
                {"Timestamp": datetime(2026, 1, 1, tzinfo=UTC), "Average": 45.0},
                {"Timestamp": datetime(2026, 1, 1, 0, 5, tzinfo=UTC), "Average": 52.0},
                {"Timestamp": datetime(2026, 1, 1, 0, 10, tzinfo=UTC), "Average": 48.0},
            ]
        }
        mock_boto3.client.return_value = mock_client

        result = self.tool._run(
            namespace="AWS/EC2",
            metric_name="CPUUtilization",
            dimensions=[{"Name": "InstanceId", "Value": "i-123"}],
        )
        assert "METRIC" in result
        assert "CPUUtilization" in result
        assert "48.00" in result

    def test_no_datapoints(self, mock_boto3):
        mock_client = MagicMock()
        mock_client.get_metric_statistics.return_value = {"Datapoints": []}
        mock_boto3.client.return_value = mock_client

        result = self.tool._run(namespace="AWS/EC2", metric_name="CPUUtilization")
        assert "NO_DATA" in result

    def test_api_error(self, mock_boto3):
        mock_client = MagicMock()
        mock_client.get_metric_statistics.side_effect = Exception("AccessDenied")
        mock_boto3.client.return_value = mock_client

        result = self.tool._run(namespace="AWS/EC2", metric_name="CPUUtilization")
        assert "ERROR" in result
