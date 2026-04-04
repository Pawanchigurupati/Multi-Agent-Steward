# Building Multi-Agent-Steward: A Complete Technical Blueprint

**Multi-Agent-Steward is an autonomous software stewardship platform built on CrewAI (v1.12.2) that continuously monitors, maintains, and optimizes deployed applications through specialized AI agents.** This guide synthesizes the latest CrewAI architecture, production patterns, and integration strategies into an actionable blueprint. The platform combines health monitoring, security patching, cost optimization, and documentation maintenance agents under a deterministic governance layer — a "Constitution" that constrains autonomous behavior within safe boundaries. What follows is every technical detail needed to build it, from agent definitions to Kubernetes deployment manifests.

---

## 1. CrewAI framework architecture as of early 2026

CrewAI reached **v1.12.2** in March 2026, a complete rewrite from the 0.x series that removed all LangChain dependencies. The framework now provides native SDK integrations for OpenAI, Anthropic, Google, Azure, and Bedrock, with LiteLLM as a fallback for other providers. It requires **Python ≥3.10, <3.14** and uses Astral's `uv` package manager for dependency management.

### Core primitives

The framework rests on four primitives: **Agents** (autonomous entities with role/goal/backstory), **Tasks** (units of work with expected outputs), **Crews** (orchestrated groups of agents executing tasks), and **Flows** (event-driven multi-crew workflows with state management). Agents accept extensive configuration — `max_iter` (default 20) controls reasoning loop iterations, `max_execution_time` caps runtime in seconds, `max_retry_limit` (default 2) handles error retries, and `allow_delegation` (default False) controls whether an agent can hand off work.

```python
from crewai import Agent, Task, Crew, Process, LLM

health_agent = Agent(
    role="Health Monitor",
    goal="Detect and diagnose production anomalies from metrics data",
    backstory="Senior SRE with 15 years monitoring distributed systems.",
    tools=[PrometheusHealthTool(), GrafanaDashboardTool()],
    llm=LLM(model="anthropic/claude-3-5-sonnet-20241022"),
    max_iter=25,
    max_execution_time=300,
    verbose=True,
    allow_delegation=False,
)

health_check = Task(
    description="Analyze {service_name} health metrics for the past hour. Flag anomalies.",
    expected_output="JSON report: status, anomalies detected, severity, recommended action.",
    agent=health_agent,
    output_json=HealthReport,  # Pydantic model enforces structure
    guardrail=validate_health_report,  # Function-based quality gate
)
```

### Two process modes drive execution

**Sequential process** runs tasks in order, automatically passing each task's output as context to the next. **Hierarchical process** introduces a manager agent that coordinates worker agents, deciding delegation order and validating results. The manager is configured via `manager_llm="gpt-4o"` (auto-created) or `manager_agent=custom_agent` (custom). Practitioners report hierarchical mode can be unreliable — the manager sometimes executes tasks sequentially rather than selectively delegating. **The production recommendation is to use Flows for orchestration and Crews for collaboration within each Flow step.**

### Custom tool creation follows two patterns

The `@tool` decorator handles simple function-based tools, while `BaseTool` subclassing supports stateful tools with configuration:

```python
from crewai.tools import BaseTool
from pydantic import BaseModel, Field
from prometheus_api_client import PrometheusConnect

class HealthCheckInput(BaseModel):
    service_name: str = Field(..., description="Service to check")
    query: str = Field(..., description="PromQL query to execute")

class PrometheusHealthTool(BaseTool):
    name: str = "Prometheus Health Check"
    description: str = "Queries Prometheus metrics and detects anomalies"
    args_schema: type[BaseModel] = HealthCheckInput

    def _run(self, service_name: str, query: str) -> str:
        prom = PrometheusConnect(url="http://prometheus:9090", disable_ssl=True)
        result = prom.custom_query(query=query)
        if not result:
            return f"WARNING: No data for {service_name}"
        values = [float(r['value'][1]) for r in result]
        avg = sum(values) / len(values)
        if avg > 0.95:
            return f"CRITICAL: {service_name} error rate at {avg:.2%}"
        elif avg > 0.80:
            return f"WARNING: {service_name} degraded at {avg:.2%}"
        return f"HEALTHY: {service_name} at {avg:.2%}"
```

### Memory has been unified into a single system

The latest CrewAI replaces the older separate short-term/long-term/entity memory with a **unified `Memory` class**. Memories are organized in filesystem-like hierarchical scopes (`/project/alpha`, `/agent/researcher`), scored by a composite of semantic similarity, recency, and importance. Storage defaults to ChromaDB for vectors and SQLite for structured data, with adapters for Qdrant, Mem0, and Pinecone.

```python
from crewai import Crew, Memory

memory = Memory(
    recency_weight=0.4,
    semantic_weight=0.4,
    importance_weight=0.2,
    recency_half_life_days=7,
)
crew = Crew(agents=[...], tasks=[...], memory=memory)
```

After each task, discrete facts are auto-extracted and stored. Before each task, relevant memories are recalled and injected as context.

---

## 2. Flows are the production orchestration layer

Flows compose multiple Crews into event-driven workflows with branching, fan-in/fan-out, state persistence, and routing. They use decorators: `@start()` marks entry points, `@listen(method)` triggers on completion, `@router(method)` returns a string that routes to matching listeners, and `and_()` / `or_()` handle fan-in/fan-out patterns.

```python
from crewai.flow.flow import Flow, listen, router, start
from pydantic import BaseModel

class StewardshipState(BaseModel):
    tenant_id: str = ""
    health_status: dict = {}
    issues_found: list = []
    patches_applied: list = []
    retry_count: int = 0

class StewardshipFlow(Flow[StewardshipState]):
    @start()
    def health_check(self):
        result = HealthMonitorCrew().crew().kickoff(
            inputs={"tenant_id": self.state.tenant_id}
        )
        self.state.health_status = result.pydantic
        self.state.issues_found = result.pydantic.anomalies

    @router(health_check)
    def triage_issues(self):
        if not self.state.issues_found:
            return "all_clear"
        max_severity = max(i.severity for i in self.state.issues_found)
        if max_severity == "critical":
            return "critical_path"
        return "standard_path"

    @listen("critical_path")
    def emergency_remediation(self):
        result = RemediationCrew().crew().kickoff(
            inputs={"issues": self.state.issues_found, "priority": "P1"}
        )
        self.state.patches_applied = result.pydantic.actions

    @listen("standard_path")
    def scheduled_maintenance(self):
        result = MaintenanceCrew().crew().kickoff(
            inputs={"issues": self.state.issues_found}
        )
        self.state.patches_applied = result.pydantic.actions

    @listen(emergency_remediation)
    @listen(scheduled_maintenance)
    def verify_fixes(self):
        result = VerificationCrew().crew().kickoff(
            inputs={"patches": self.state.patches_applied}
        )
        if not result.pydantic.all_verified and self.state.retry_count < 3:
            self.state.retry_count += 1
            # Re-route to remediation
            return self.emergency_remediation()
        self.remember(f"Completed stewardship cycle: {len(self.state.patches_applied)} fixes applied")
```

State management uses Pydantic models for type safety. The `@persist` decorator enables automatic SQLite persistence, and Flows support `self.remember()` and `self.recall()` for cross-execution memory.

---

## 3. Agent looping, guardrails, and quality gates

Three mechanisms control iterative execution and output quality. **`max_iter`** (agent-level) caps the ReAct reasoning loop — when reached, CrewAI forces a final answer. **`max_retry_limit`** (agent-level, default 2) handles error retries. **Task guardrails** are the primary quality gate mechanism.

### Task guardrails validate output before the pipeline continues

Function-based guardrails return `(True, validated_result)` on success or `(False, "feedback")` on failure, sending feedback back to the agent for revision:

```python
def validate_health_report(result: TaskOutput) -> tuple[bool, any]:
    try:
        report = json.loads(result.raw)
        if "status" not in report or "anomalies" not in report:
            return (False, "Report must include 'status' and 'anomalies' fields")
        if report["status"] not in ["healthy", "degraded", "critical"]:
            return (False, "Status must be 'healthy', 'degraded', or 'critical'")
        return (True, result.raw)
    except json.JSONDecodeError:
        return (False, "Output must be valid JSON")

task = Task(
    description="...",
    agent=health_agent,
    guardrail=validate_health_report,
    guardrail_max_retries=3,
)
```

LLM-based guardrails use natural language: `guardrail="Report must contain quantitative metrics and specific remediation steps"`. Multiple guardrails chain sequentially via the `guardrails=[]` parameter.

### Feedback loops between agents use Flows with routers

The verify-and-retry pattern works by routing back to a remediation step when verification fails, tracking `retry_count` in Pydantic state, and routing to escalation when the max is exceeded. This replaces ad-hoc looping with structured, observable state transitions. **Human-in-the-loop** is supported via `human_input=True` on tasks (uses stdin by default; production deployments override with WebSocket or queue-based input).

### The governance "Constitution" constrains all agent behavior

Built-in safety features include `allow_code_execution=False` (default), `code_execution_mode="safe"` (Docker sandbox), `max_rpm` for rate limiting, and `respect_context_window=True` for preventing context overflow. The Constitution pattern layers deterministic rules on top:

```python
class GovernanceConstitution:
    CHANGE_WINDOWS = {
        "blocked": [4, 5],  # Friday, Saturday — no deployments except P1
        "maintenance": "02:00-06:00 UTC",
    }
    BLAST_RADIUS_LIMITS = {
        "P4": {"max_services": 1, "max_users_pct": 5, "requires_approval": False},
        "P3": {"max_services": 3, "max_users_pct": 20, "requires_approval": False},
        "P2": {"max_services": 10, "max_users_pct": 50, "requires_approval": True},
        "P1": {"max_services": "unlimited", "requires_approval": "auto_with_audit"},
    }

    def can_deploy(self, change) -> tuple[bool, str]:
        if datetime.now().weekday() in self.CHANGE_WINDOWS["blocked"]:
            if change.priority != "P1":
                return False, "Blocked outside change windows (except P1)"
        limits = self.BLAST_RADIUS_LIMITS[change.priority]
        if isinstance(limits["max_services"], int) and change.affected_services > limits["max_services"]:
            return False, f"Blast radius exceeds {change.priority} limit"
        if limits["requires_approval"] is True and not change.has_approval:
            return False, "Human approval required"
        self.audit_log.record(change, "APPROVED", datetime.utcnow())
        return True, "Deployment approved"
```

---

## 4. Specialized stewardship agents and their integrations

Each stewardship domain maps to a dedicated agent with purpose-built tools. The agents operate independently but coordinate through Flows.

### Health Monitoring Agent

Integrates with **Prometheus** via `prometheus_api_client` for PromQL queries, **Grafana** via `grafana-client` for dashboard data, and **AWS CloudWatch** via `boto3`. The agent fetches time-series data, applies statistical anomaly detection (Z-score, rolling averages, IQR), and uses the LLM to interpret trends in natural language. AlertManager webhooks trigger the agent on firing alerts — a Flask endpoint receives the webhook payload and kicks off a CrewAI crew. Key PromQL for the agent: `rate(http_requests_total{status=~"5.."}[5m]) / rate(http_requests_total[5m]) > 0.05` detects error rates exceeding 5%.

### Security Patching Agent

Queries **Snyk API** (via `pysnyk` or direct REST calls) and **GitHub Dependabot** for vulnerability alerts. CVSS scores map to the severity matrix: Critical ≥ 9.0 → P1, High ≥ 7.0 → P2, Medium ≥ 4.0 → P3, Low → P4. The agent workflow: detect vulnerability → assess severity → create branch → update dependency → trigger CI/CD on staging → run test suite → create PR with severity label. For P1 vulnerabilities, the Constitution permits auto-merge with audit logging. **Trivy** handles container scanning via JSON output parsed programmatically. PR creation uses PyGithub:

```python
from github import Github
g = Github(os.getenv('GITHUB_TOKEN'))
repo = g.get_repo("org/repo")
source = repo.get_branch("main")
repo.create_git_ref(ref="refs/heads/security/patch-django", sha=source.commit.sha)
repo.update_file("requirements.txt", "fix: Update django (CVE-2026-XXXX)",
                  new_content, sha=existing_sha, branch="security/patch-django")
repo.create_pull(title="[Agent] Security patch: django", head="security/patch-django", base="main")
```

### Cost Tracking Agent

Uses **AWS Cost Explorer** (`boto3` ce client) with `get_cost_and_usage()` for daily/monthly cost breakdowns grouped by service and tag. Cost anomaly detection compares daily spend against a **30-day rolling average**, flagging services with >20% week-over-week increases. Budget thresholds alert at 50%, 75%, 90%, and 100% of monthly budget. Each API call costs **$0.01** — the tool constructs efficient grouped queries rather than multiple filtered calls. GCP billing data flows through **BigQuery export** with SQL queries against `gcp_billing_export_v1_*` tables.

### Documentation Maintenance Agent

Monitors code changes, analyzes diffs for documentation-relevant modifications, maps code files to affected docs, and generates updates via LLM. Integrates with Notion API (`notion-client`), Confluence REST API, and ReadTheDocs webhooks. Changelog automation parses git commits using conventional commits format, groups by type (feat/fix/breaking), and generates user-friendly summaries. The agent creates PRs with documentation updates alongside code changes.

---

## 5. Infrastructure integration connects agents to real systems

### CI/CD pipeline integration

GitHub Actions workflows trigger CrewAI crews via repository dispatch or direct Python execution. Agents create branches, update files, and open PRs through the GitHub API. AlertManager webhooks route to a Flask receiver that spawns crews. The Composio framework provides pre-built triggers (`github_pull_request_event`, `github_commit_event`) with built-in OAuth handling.

### Monitoring stack runs as Docker Compose

The complete stack — Prometheus, Grafana, AlertManager, node-exporter, cAdvisor, and the agent webhook receiver — deploys via a single `docker-compose.monitoring.yml`. AlertManager routes alerts by severity to the agent webhook endpoint, which deserializes the payload and kicks off the appropriate CrewAI crew. Grafana provisioning directories auto-configure datasources and dashboards.

### Deployment automation uses GitOps

The recommended pattern: **agent updates Git repository manifests → ArgoCD detects change → ArgoCD syncs to Kubernetes cluster**. This keeps agents out of the critical deployment path while maintaining full audit trails via Git history. For canary deployments, **Argo Rollouts** provides progressive traffic shifting with automated Prometheus-based analysis. If the canary's success rate drops below 95%, Argo Rollouts automatically rolls back:

```yaml
# AnalysisTemplate — auto-rollback on poor metrics
spec:
  metrics:
    - name: success-rate
      interval: 60s
      successCondition: result[0] > 0.95
      provider:
        prometheus:
          address: http://prometheus:9090
          query: |
            sum(rate(http_requests_total{status=~"2.."}[5m])) /
            sum(rate(http_requests_total[5m]))
```

The Kubernetes Python client (`kubernetes`) handles direct cluster operations — creating deployments, watching events, and patching configurations. HashiCorp Vault manages secrets with dynamic database credentials that auto-expire after lease periods.

---

## 6. Client-facing components and SaaS platform architecture

### The Handoff Wizard maps "System DNA"

A multi-step onboarding flow built with **Next.js App Router + React Hook Form + Zod** captures each client's infrastructure topology. Seven wizard steps cover API endpoints, monitoring thresholds, deployment pipelines, security policies, cost budgets, notification preferences, and a review/confirm screen. Configuration persists as **versioned YAML files** in a Git-backed repository per tenant, validated by JSON Schema and Pydantic models on the backend. Before activation, the system runs dry-run validation — testing API endpoint connectivity, verifying credential access, and applying configuration to a sandbox environment first.

```yaml
# System DNA schema (per tenant)
version: "1.0"
tenant_id: "uuid"
monitoring:
  thresholds:
    cpu_percent: 80
    memory_percent: 85
    response_time_ms: 500
  alert_rules:
    - metric: "error_rate"
      operator: ">"
      value: 5
      severity: "critical"
deployment:
  pipeline: "github_actions"
  environments: ["dev", "staging", "production"]
  approval_required: true
notifications:
  routing:
    critical: ["slack", "phone"]
    warning: ["slack", "email"]
    info: ["email"]
```

### Client portal uses Next.js with shadcn/ui and Tremor

The dashboard provides views for real-time health status, agent activity logs, cost reports, security vulnerability reports, change request status, and historical incident timelines. **shadcn/ui** provides the component foundation (copies components as local TypeScript files), while **Tremor** adds dashboard-specific data visualization. Real-time updates flow through FastAPI WebSocket endpoints: Celery tasks update status in Redis, FastAPI broadcasts to subscribed clients. Next.js parallel routes (`@analytics`, `@activity`) enable independent loading and error handling per dashboard section.

### Notification routing follows severity escalation

The system integrates with **Slack Bolt for Python** (supports interactive messages with Block Kit approval buttons), **SendGrid/Amazon SES** for email, and PagerDuty/OpsGenie for phone escalation. Routing rules: P1 triggers immediate Slack + phone with auto-escalation every 10 minutes; P2 sends to a dedicated Slack channel + email with escalation after 15 minutes; P3 posts to the ops channel with 1-hour escalation; P4 batches into weekly digest emails. Every alert gets a **correlation ID** flowing through the entire lifecycle.

### Plain-language report generation

LLMs generate human-readable reports from structured monitoring, cost, and security data. The pipeline: data collection → RAG-enhanced context retrieval → template-guided LLM generation → human review. **WeasyPrint** converts Jinja2 HTML templates with embedded data into PDFs. Celery Beat schedules weekly status reports, monthly cost reports, and security vulnerability summaries. Reports are stored in S3 with links delivered via the notification system.

---

## 7. API layer and multi-tenancy design

### FastAPI serves as the platform backbone

The API follows a layered architecture: `api/v1/endpoints/` (route handlers), `core/` (config, security, middleware), `models/` (SQLAlchemy ORM), `schemas/` (Pydantic request/response), `services/` (business logic), and `tasks/` (Celery definitions). JWT authentication embeds `tenant_id` as a custom claim, extracted in middleware and set as a PostgreSQL session variable for row-level security. API versioning uses URL path prefixes (`/api/v1/`, `/api/v2/`).

```python
from fastapi import FastAPI, BackgroundTasks, Depends
from uuid import uuid4

app = FastAPI()

@app.post("/api/v1/crews/run")
async def start_crew_run(
    inputs: dict,
    background_tasks: BackgroundTasks,
    tenant_id: str = Depends(get_current_tenant),
):
    run_id = str(uuid4())
    background_tasks.add_task(execute_crew, run_id, tenant_id, inputs)
    return {"run_id": run_id, "status": "running"}
```

**Crew runs take 1–10+ minutes** — they must never block HTTP request handlers. All crew execution is dispatched to Celery workers via Redis.

### Multi-tenancy uses shared PostgreSQL with row-level security

This is the consensus best practice for SaaS platforms with up to ~10,000 tenants. PostgreSQL **Row-Level Security (RLS)** policies filter every query by `tenant_id`, set via `SET app.current_tenant_id` in FastAPI middleware:

```sql
ALTER TABLE incidents ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON incidents
  USING (tenant_id = current_setting('app.current_tenant_id')::UUID)
  WITH CHECK (tenant_id = current_setting('app.current_tenant_id')::UUID);
```

Agent memory isolation per tenant is achieved by scoping the CrewAI `Memory` instance — either via separate memory databases or by using Memory's hierarchical scope system (`/tenant/{tenant_id}/`). **Never trust client-supplied tenant_id** from headers — always extract from validated JWT claims. Create a dedicated `app_user` database role (not superuser) for application connections, and use `FORCE ROW LEVEL SECURITY` to ensure policies apply even to table owners.

### RBAC governs platform access

Five roles — Platform Admin, Tenant Admin, Manager, Operator, Viewer — map to permission sets stored as JSONB arrays. A FastAPI dependency checks permissions before each endpoint:

```python
def require_permission(permission: str):
    async def check(current_user=Depends(get_current_user)):
        if permission not in current_user.permissions:
            raise HTTPException(403, "Insufficient permissions")
        return current_user
    return check

@router.post("/changes/{id}/approve")
async def approve_change(user=Depends(require_permission("changes.approve"))):
    ...
```

---

## 8. Production deployment architecture

### The recommended production stack

The platform deploys as containerized services orchestrated by Kubernetes, with Celery workers handling crew execution:

```
┌──────────────────────────────────────────────────┐
│             Load Balancer / CDN                    │
├──────────────────────────────────────────────────┤
│        FastAPI (API Gateway)                       │
│   JWT auth, rate limiting, tenant middleware        │
├──────────────────────────────────────────────────┤
│        Celery Workers + Redis                      │
│   Isolated crew execution per job                  │
│   Version-pinned container images                  │
│   Retry with exponential backoff                   │
├──────────────────────────────────────────────────┤
│        PostgreSQL (RLS)          Redis              │
│   Audit trails, run history      Job queue broker   │
│   Long-term memory               Short-term cache   │
│   Tenant data isolation           Rate limit state  │
├──────────────────────────────────────────────────┤
│        Observability: Langfuse / LangSmith         │
│   Agent traces, cost tracking, dashboards          │
└──────────────────────────────────────────────────┘
```

Database choices map to use cases: **PostgreSQL** for audit trails, run history, and long-term memory; **Redis** for the Celery broker, short-term caching, and rate limit state; **ChromaDB** (or pgvector) for vector embeddings used by agent memory; **SQLite** for Flow state persistence via the `@persist` decorator.

### Kubernetes deployment with horizontal pod autoscaling

Each crew execution should get its own container/process to prevent resource contention. Kubernetes HPA scales workers based on CPU utilization (target 70%). Liveness and readiness probes ensure healthy pod rotation. The External Secrets Operator syncs HashiCorp Vault secrets into Kubernetes Secrets automatically.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: agent-orchestrator
spec:
  replicas: 2
  template:
    spec:
      containers:
        - name: orchestrator
          image: registry.example.com/agent-orchestrator:v1.2.0
          envFrom:
            - secretRef: { name: agent-secrets }
          resources:
            requests: { cpu: "500m", memory: "1Gi" }
            limits: { cpu: "2", memory: "4Gi" }
```

### CrewAI Enterprise (AMP) offers managed deployment

CrewAI's Agent Management Platform provides visual Crew Studio, tracing, RBAC, hallucination guardrails, webhook streaming, PII redaction, and Flow HITL management. Pricing ranges from Free (50 executions/month) to Ultra ($120K/year). AMP On-Premise deploys in private VPCs. The platform is used by approximately **60% of U.S. Fortune 500** companies.

---

## 9. Testing multi-agent systems requires a layered approach

Stanford AI Lab research shows **67% of multi-agent system failures stem from inter-agent interactions**, not individual agent defects. The testing pyramid adapts specifically for agents across three levels.

### Level 1: Unit tests mock the LLM and test everything else deterministically

Mock LLM responses using `unittest.mock`, test tool routing, argument extraction, and output parsing:

```python
def test_prometheus_tool_detects_critical():
    with patch.object(PrometheusConnect, 'custom_query', return_value=[
        {'value': [1711641600, '0.98']}
    ]):
        tool = PrometheusHealthTool()
        result = tool._run(service_name="api-gateway", query="rate(errors[5m])")
        assert "CRITICAL" in result
```

Test custom tools as pure functions isolated from agents. Test guardrail functions with valid and invalid inputs. LiteLLM provides built-in mocking via `mock_response="..."` for lightweight tests.

### Level 2: Evaluations measure non-deterministic quality

**DeepEval** provides 50+ metrics including `ToolCorrectnessMetric`, `PlanQualityMetric`, and custom `GEval`. It integrates with pytest and CI/CD pipelines — builds fail if quality drops below thresholds. **Scenario** (by LangWatch) enables multi-turn conversation simulation. **ArkSim** simulates interactions with diverse synthetic users specifically for CrewAI agents.

### Level 3: End-to-end simulation tests complete workflows

Docker Sandboxes (released with Docker Desktop 4.58) run agents in **microVM-based isolation** with private Docker daemons, workspace syncing, and configurable network allow/deny lists. Chaos engineering principles apply: simulate tool timeouts, rate limits, error responses, and cascading failures. Every production bug becomes a test scenario added to the regression suite.

### Meta-monitoring watches the agents themselves

Track five metric categories: **quality** (task completion rate, hallucination detection), **reliability** (error rates, retry counts, fallback activation), **performance** (latency p50/p95/p99, time-to-first-token), **cost** (per-session cost, token usage per agent, cache hit rates), and **safety** (guardrail trigger rate, escalation rates, PII leakage). **Langfuse** (open-source, MIT-licensed, self-hostable) and **LangSmith** provide production tracing with hierarchical span trees showing every reasoning step, tool call, and LLM interaction.

### Safety testing must go beyond generic jailbreak tests

Red teaming for agentic AI focuses on **unauthorized actions** rather than harmful text. Palo Alto Networks demonstrated that conversational manipulation caused an agent to execute $440K in unauthorized transactions — no code access needed. **DeepTeam** automates adversarial attack simulation mapping to OWASP Top 10 for Agents (2026), NIST AI RMF, and MITRE ATLAS. Run red teaming before and after go-live, after every model upgrade, and after every prompt or tool change.

---

## 10. Seven design principles for production multi-agent systems

These principles emerge from the research as non-negotiable for autonomous stewardship:

- **Never block HTTP handlers** — crew runs take minutes; use Celery + Redis with polling or webhooks for result delivery
- **Use Flows for orchestration, Crews for collaboration** — Flows provide reliable routing; Crews handle autonomous agent interaction within each step
- **Implement guardrails at every layer** — task guardrails for output validation, Flow routers for governance checks, API middleware for input validation, Constitution for deployment constraints
- **Design for failure with bounded autonomy** — `max_iter`, `max_execution_time`, `guardrail_max_retries`, Celery retries with exponential backoff, dead letter queues, and human escalation after N iterations
- **Isolate tenants completely** — separate memory stores, PostgreSQL RLS, per-tenant rate limiting, scoped agent execution contexts

## Conclusion

Multi-Agent-Steward's architecture succeeds by combining CrewAI's **Flows-over-Crews pattern** for reliable orchestration with a **deterministic governance Constitution** that constrains autonomous behavior. The critical architectural insight is that Flows — not hierarchical Crews — should handle cross-agent coordination, while individual Crews handle domain-specific collaboration within each Flow step. The platform's viability in production hinges on three capabilities the research consistently highlighted as essential: task guardrails for iterative quality improvement, row-level security for tenant isolation, and layered testing (deterministic unit tests → evaluation metrics → full simulation) to manage the inherent non-determinism of LLM-powered agents. With CrewAI at v1.12.2, the framework is mature enough for production stewardship — the remaining engineering challenge is the integration layer connecting agents to the monitoring, deployment, and security tools that give them real-world capabilities.