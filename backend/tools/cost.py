"""Cost tracking tools — AWS Cost Explorer, GCP Billing."""

from __future__ import annotations

from crewai.tools import BaseTool
from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# AWS Cost Explorer
# ---------------------------------------------------------------------------


class AWSCostExplorerInput(BaseModel):
    days: int = Field(default=30, description="Number of days to look back")
    granularity: str = Field(default="DAILY", description="DAILY or MONTHLY")
    group_by: str = Field(default="SERVICE", description="Group by: SERVICE, LINKED_ACCOUNT, TAG")


class AWSCostExplorerTool(BaseTool):
    name: str = "AWS Cost Explorer"
    description: str = (
        "Fetch AWS cost and usage data grouped by service, account, or tag. "
        "Use this to track spending trends, detect anomalies, and monitor budgets."
    )
    args_schema: type[BaseModel] = AWSCostExplorerInput

    region_name: str = "us-east-1"

    def _run(
        self,
        days: int = 30,
        granularity: str = "DAILY",
        group_by: str = "SERVICE",
    ) -> str:
        from datetime import UTC, datetime, timedelta

        import boto3

        client = boto3.client("ce", region_name=self.region_name)
        end = datetime.now(UTC).date()
        start = end - timedelta(days=days)

        group_def = [{"Type": "DIMENSION", "Key": group_by}]

        try:
            response = client.get_cost_and_usage(
                TimePeriod={"Start": str(start), "End": str(end)},
                Granularity=granularity,
                Metrics=["UnblendedCost"],
                GroupBy=group_def,
            )
        except Exception as e:
            return f"ERROR: AWS Cost Explorer query failed: {e}"

        results = response.get("ResultsByTime", [])
        if not results:
            return f"NO_DATA: No cost data for the past {days} days."

        service_totals: dict[str, float] = {}
        total_cost = 0.0

        for period in results:
            for group in period.get("Groups", []):
                key = group["Keys"][0]
                amount = float(group["Metrics"]["UnblendedCost"]["Amount"])
                service_totals[key] = service_totals.get(key, 0.0) + amount
                total_cost += amount

        sorted_services = sorted(service_totals.items(), key=lambda x: x[1], reverse=True)
        lines = [f"  ${cost:>10.2f}  {svc}" for svc, cost in sorted_services[:15]]

        daily_avg = total_cost / max(days, 1)

        return (
            f"AWS COSTS ({days}d, {granularity}):\n"
            f"Total: ${total_cost:,.2f} | Daily avg: ${daily_avg:,.2f}\n"
            f"Top services:\n" + "\n".join(lines)
        )


# ---------------------------------------------------------------------------
# GCP Billing (BigQuery)
# ---------------------------------------------------------------------------


class GCPBillingInput(BaseModel):
    project_id: str = Field(..., description="GCP project ID")
    dataset: str = Field(
        default="billing_export", description="BigQuery dataset containing billing data"
    )
    days: int = Field(default=30, description="Number of days to look back")


class GCPBillingTool(BaseTool):
    name: str = "GCP Billing via BigQuery"
    description: str = (
        "Query GCP billing export data from BigQuery. "
        "Use this for GCP cost analysis, trends, and budget monitoring."
    )
    args_schema: type[BaseModel] = GCPBillingInput

    def _run(
        self,
        project_id: str,
        dataset: str = "billing_export",
        days: int = 30,
    ) -> str:
        from google.cloud import bigquery

        client = bigquery.Client(project=project_id)

        query = f"""
            SELECT
                service.description AS service,
                SUM(cost) AS total_cost,
                SUM(IFNULL(credits.amount, 0)) AS total_credits
            FROM `{project_id}.{dataset}.gcp_billing_export_v1_*`
            LEFT JOIN UNNEST(credits) AS credits
            WHERE DATE(usage_start_time) >= DATE_SUB(CURRENT_DATE(), INTERVAL {days} DAY)
            GROUP BY service
            ORDER BY total_cost DESC
            LIMIT 15
        """

        try:
            result = client.query(query).result()
        except Exception as e:
            return f"ERROR: BigQuery billing query failed: {e}"

        rows = list(result)
        if not rows:
            return f"NO_DATA: No GCP billing data for the past {days} days."

        total = sum(row.total_cost for row in rows)
        lines = [
            f"  ${row.total_cost:>10.2f}  {row.service} (credits: ${row.total_credits:.2f})"
            for row in rows
        ]

        return f"GCP COSTS ({days}d):\nTotal: ${total:,.2f}\nTop services:\n" + "\n".join(lines)
