"""Health monitoring tools — Prometheus, Grafana, CloudWatch."""

from __future__ import annotations

from crewai.tools import BaseTool
from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Prometheus
# ---------------------------------------------------------------------------


class PrometheusHealthInput(BaseModel):
    query: str = Field(..., description="PromQL query to execute")
    service_name: str = Field(default="", description="Service name for context")


class PrometheusHealthTool(BaseTool):
    name: str = "Prometheus Health Check"
    description: str = (
        "Execute a PromQL query against Prometheus and interpret the results. "
        "Use this to check error rates, latency, CPU usage, and other metrics."
    )
    args_schema: type[BaseModel] = PrometheusHealthInput

    prometheus_url: str = "http://prometheus:9090"

    def _run(self, query: str, service_name: str = "") -> str:
        from prometheus_api_client import PrometheusConnect

        prom = PrometheusConnect(url=self.prometheus_url, disable_ssl=True)
        try:
            result = prom.custom_query(query=query)
        except Exception as e:
            return f"ERROR: Prometheus query failed: {e}"

        if not result:
            label = f" for {service_name}" if service_name else ""
            return f"NO_DATA: Query returned no results{label}. Query: {query}"

        values = []
        for r in result:
            try:
                values.append(float(r["value"][1]))
            except (KeyError, IndexError, ValueError):
                continue

        if not values:
            return f"NO_NUMERIC_DATA: Results exist but no numeric values. Raw: {result[:3]}"

        avg = sum(values) / len(values)
        max_val = max(values)
        min_val = min(values)

        label = service_name or "target"
        if avg > 0.95:
            severity = "CRITICAL"
        elif avg > 0.80:
            severity = "WARNING"
        elif avg > 0.50:
            severity = "ELEVATED"
        else:
            severity = "HEALTHY"

        return (
            f"{severity}: {label} — avg={avg:.4f}, min={min_val:.4f}, max={max_val:.4f}, "
            f"samples={len(values)}"
        )


# ---------------------------------------------------------------------------
# Grafana
# ---------------------------------------------------------------------------


class GrafanaDashboardInput(BaseModel):
    dashboard_uid: str = Field(..., description="Grafana dashboard UID")
    panel_id: int | None = Field(default=None, description="Specific panel ID to query")


class GrafanaDashboardTool(BaseTool):
    name: str = "Grafana Dashboard Reader"
    description: str = (
        "Fetch dashboard data and panel configurations from Grafana. "
        "Use this to understand current dashboard layouts, alerts, and thresholds."
    )
    args_schema: type[BaseModel] = GrafanaDashboardInput

    grafana_url: str = "http://grafana:3000"
    grafana_api_key: str = ""

    def _run(self, dashboard_uid: str, panel_id: int | None = None) -> str:
        from grafana_client import GrafanaApi

        grafana = GrafanaApi.from_url(
            url=self.grafana_url,
            credential=self.grafana_api_key,
        )
        try:
            dashboard = grafana.dashboard.get_dashboard(dashboard_uid)
        except Exception as e:
            return f"ERROR: Failed to fetch dashboard '{dashboard_uid}': {e}"

        dash_data = dashboard.get("dashboard", {})
        title = dash_data.get("title", "Unknown")
        panels = dash_data.get("panels", [])

        if panel_id is not None:
            panels = [p for p in panels if p.get("id") == panel_id]
            if not panels:
                return f"NO_PANEL: Panel {panel_id} not found in dashboard '{title}'"

        panel_summaries = []
        for p in panels[:20]:
            targets = p.get("targets", [])
            queries = [t.get("expr", t.get("rawSql", "")) for t in targets]
            panel_summaries.append(
                f"  Panel '{p.get('title', 'untitled')}' (id={p.get('id')}): "
                f"type={p.get('type', 'unknown')}, queries={queries}"
            )

        return f"Dashboard: {title} (uid={dashboard_uid})\nPanels ({len(panels)}):\n" + "\n".join(
            panel_summaries
        )


# ---------------------------------------------------------------------------
# CloudWatch
# ---------------------------------------------------------------------------


class CloudWatchMetricsInput(BaseModel):
    namespace: str = Field(..., description="CloudWatch namespace (e.g. AWS/EC2, AWS/ELB)")
    metric_name: str = Field(..., description="Metric name (e.g. CPUUtilization)")
    dimensions: list[dict[str, str]] = Field(
        default_factory=list,
        description="Dimensions as [{Name: ..., Value: ...}]",
    )
    period_minutes: int = Field(default=60, description="Lookback period in minutes")
    stat: str = Field(default="Average", description="Statistic: Average, Sum, Maximum, etc.")


class CloudWatchMetricsTool(BaseTool):
    name: str = "CloudWatch Metrics"
    description: str = (
        "Fetch AWS CloudWatch metrics for a given namespace and metric. "
        "Use this for EC2, ELB, RDS, Lambda, and other AWS service metrics."
    )
    args_schema: type[BaseModel] = CloudWatchMetricsInput

    region_name: str = "us-east-1"

    def _run(
        self,
        namespace: str,
        metric_name: str,
        dimensions: list[dict[str, str]] | None = None,
        period_minutes: int = 60,
        stat: str = "Average",
    ) -> str:
        from datetime import UTC, datetime, timedelta

        import boto3

        client = boto3.client("cloudwatch", region_name=self.region_name)
        end = datetime.now(UTC)
        start = end - timedelta(minutes=period_minutes)

        try:
            response = client.get_metric_statistics(
                Namespace=namespace,
                MetricName=metric_name,
                Dimensions=dimensions or [],
                StartTime=start,
                EndTime=end,
                Period=300,
                Statistics=[stat],
            )
        except Exception as e:
            return f"ERROR: CloudWatch query failed: {e}"

        datapoints = response.get("Datapoints", [])
        if not datapoints:
            return f"NO_DATA: No datapoints for {namespace}/{metric_name} in last {period_minutes}m"

        datapoints.sort(key=lambda d: d["Timestamp"])
        values = [dp[stat] for dp in datapoints]
        avg = sum(values) / len(values)
        latest = values[-1]

        return (
            f"METRIC: {namespace}/{metric_name} — "
            f"latest={latest:.2f}, avg={avg:.2f}, "
            f"min={min(values):.2f}, max={max(values):.2f}, "
            f"datapoints={len(values)}, period={period_minutes}m"
        )
