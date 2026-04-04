"""Security tools — Snyk, Dependabot, Trivy, GitHub PR."""

from __future__ import annotations

import json
import subprocess

from crewai.tools import BaseTool
from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Snyk Vulnerability Scanner
# ---------------------------------------------------------------------------


class SnykVulnerabilityInput(BaseModel):
    org_id: str = Field(..., description="Snyk organization ID")
    project_id: str | None = Field(default=None, description="Specific project ID to scan")
    severity_threshold: str = Field(
        default="medium", description="Minimum severity: low, medium, high, critical"
    )


class SnykVulnerabilityTool(BaseTool):
    name: str = "Snyk Vulnerability Scanner"
    description: str = (
        "Query Snyk for known vulnerabilities in project dependencies. "
        "Returns CVE IDs, CVSS scores, affected packages, and fix recommendations."
    )
    args_schema: type[BaseModel] = SnykVulnerabilityInput

    snyk_token: str = ""

    def _run(
        self,
        org_id: str,
        project_id: str | None = None,
        severity_threshold: str = "medium",
    ) -> str:
        import requests

        headers = {"Authorization": f"token {self.snyk_token}"}
        base = "https://api.snyk.io/rest"

        if project_id:
            url = f"{base}/orgs/{org_id}/projects/{project_id}/issues"
        else:
            url = f"{base}/orgs/{org_id}/issues"

        params = {"version": "2024-10-15", "severity": severity_threshold}

        try:
            resp = requests.get(url, headers=headers, params=params, timeout=30)
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:
            return f"ERROR: Snyk API request failed: {e}"

        issues = data.get("data", [])
        if not issues:
            return f"CLEAN: No vulnerabilities found above '{severity_threshold}' threshold."

        summaries = []
        for issue in issues[:20]:
            attrs = issue.get("attributes", {})
            summaries.append(
                f"  - {attrs.get('title', 'Unknown')} "
                f"[{attrs.get('severity', '?')}] "
                f"CVSS: {attrs.get('cvss_score', 'N/A')} "
                f"Package: {attrs.get('package', 'unknown')}"
            )

        return f"FOUND {len(issues)} vulnerabilities:\n" + "\n".join(summaries)


# ---------------------------------------------------------------------------
# Dependabot Alerts
# ---------------------------------------------------------------------------


class DependabotAlertsInput(BaseModel):
    owner: str = Field(..., description="GitHub repository owner")
    repo: str = Field(..., description="GitHub repository name")
    state: str = Field(default="open", description="Alert state: open, fixed, dismissed")


class DependabotAlertsTool(BaseTool):
    name: str = "Dependabot Alerts"
    description: str = (
        "Fetch GitHub Dependabot security alerts for a repository. "
        "Returns vulnerability details, severity, and affected packages."
    )
    args_schema: type[BaseModel] = DependabotAlertsInput

    github_token: str = ""

    def _run(self, owner: str, repo: str, state: str = "open") -> str:
        import requests

        headers = {
            "Authorization": f"Bearer {self.github_token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        url = f"https://api.github.com/repos/{owner}/{repo}/dependabot/alerts"
        params = {"state": state, "per_page": 30}

        try:
            resp = requests.get(url, headers=headers, params=params, timeout=30)
            resp.raise_for_status()
            alerts = resp.json()
        except Exception as e:
            return f"ERROR: GitHub Dependabot API failed: {e}"

        if not alerts:
            return f"CLEAN: No {state} Dependabot alerts for {owner}/{repo}."

        summaries = []
        for alert in alerts[:20]:
            vuln = alert.get("security_vulnerability", {})
            advisory = alert.get("security_advisory", {})
            summaries.append(
                f"  - [{advisory.get('severity', '?').upper()}] "
                f"{advisory.get('summary', 'Unknown')} "
                f"Package: {vuln.get('package', {}).get('name', 'unknown')} "
                f"GHSA: {advisory.get('ghsa_id', 'N/A')}"
            )

        return f"FOUND {len(alerts)} {state} alerts for {owner}/{repo}:\n" + "\n".join(summaries)


# ---------------------------------------------------------------------------
# Trivy Container Scanner
# ---------------------------------------------------------------------------


class TrivyContainerScanInput(BaseModel):
    image: str = Field(..., description="Container image to scan (e.g. 'nginx:latest')")
    severity: str = Field(default="HIGH,CRITICAL", description="Comma-separated severity filter")


class TrivyContainerScanTool(BaseTool):
    name: str = "Trivy Container Scanner"
    description: str = (
        "Scan a container image for vulnerabilities using Trivy. "
        "Returns CVEs, severity levels, and affected packages."
    )
    args_schema: type[BaseModel] = TrivyContainerScanInput

    def _run(self, image: str, severity: str = "HIGH,CRITICAL") -> str:
        try:
            result = subprocess.run(
                [
                    "trivy",
                    "image",
                    "--format",
                    "json",
                    "--severity",
                    severity,
                    "--quiet",
                    image,
                ],
                capture_output=True,
                text=True,
                timeout=300,
            )
        except FileNotFoundError:
            return "ERROR: Trivy binary not found. Install via: apt install trivy"
        except subprocess.TimeoutExpired:
            return f"TIMEOUT: Trivy scan of '{image}' exceeded 5 minute limit."

        if result.returncode != 0 and not result.stdout:
            return f"ERROR: Trivy scan failed: {result.stderr[:500]}"

        try:
            report = json.loads(result.stdout)
        except json.JSONDecodeError:
            return f"ERROR: Failed to parse Trivy output: {result.stdout[:500]}"

        results = report.get("Results", [])
        total_vulns = 0
        summaries = []

        for target in results:
            vulns = target.get("Vulnerabilities") or []
            total_vulns += len(vulns)
            for v in vulns[:10]:
                summaries.append(
                    f"  - [{v.get('Severity', '?')}] {v.get('VulnerabilityID', 'unknown')} "
                    f"Package: {v.get('PkgName', '?')} "
                    f"Fixed: {v.get('FixedVersion', 'N/A')}"
                )

        if total_vulns == 0:
            return f"CLEAN: No {severity} vulnerabilities found in '{image}'."

        return f"FOUND {total_vulns} vulnerabilities in '{image}':\n" + "\n".join(summaries[:20])


# ---------------------------------------------------------------------------
# GitHub PR Tool
# ---------------------------------------------------------------------------


class GitHubPRInput(BaseModel):
    owner: str = Field(..., description="Repository owner")
    repo: str = Field(..., description="Repository name")
    branch_name: str = Field(..., description="New branch name for the PR")
    base_branch: str = Field(default="main", description="Base branch to create PR against")
    title: str = Field(..., description="PR title")
    body: str = Field(default="", description="PR body/description")
    file_updates: list[dict[str, str]] = Field(
        default_factory=list,
        description="List of {path, content, message} dicts for files to update",
    )


class GitHubPRTool(BaseTool):
    name: str = "GitHub Pull Request Creator"
    description: str = (
        "Create a branch, update files, and open a pull request on GitHub. "
        "Use this for automated security patches, dependency updates, and code fixes."
    )
    args_schema: type[BaseModel] = GitHubPRInput

    github_token: str = ""

    def _run(
        self,
        owner: str,
        repo: str,
        branch_name: str,
        base_branch: str = "main",
        title: str = "",
        body: str = "",
        file_updates: list[dict[str, str]] | None = None,
    ) -> str:
        from github import Github

        g = Github(self.github_token)

        try:
            repository = g.get_repo(f"{owner}/{repo}")
        except Exception as e:
            return f"ERROR: Cannot access {owner}/{repo}: {e}"

        try:
            source = repository.get_branch(base_branch)
            repository.create_git_ref(ref=f"refs/heads/{branch_name}", sha=source.commit.sha)
        except Exception as e:
            return f"ERROR: Failed to create branch '{branch_name}': {e}"

        for update in file_updates or []:
            path = update.get("path", "")
            content = update.get("content", "")
            message = update.get("message", f"Update {path}")

            try:
                existing = repository.get_contents(path, ref=branch_name)
                repository.update_file(path, message, content, existing.sha, branch=branch_name)
            except Exception:
                repository.create_file(path, message, content, branch=branch_name)

        try:
            pr = repository.create_pull(
                title=title,
                body=body,
                head=branch_name,
                base=base_branch,
            )
            return f"PR_CREATED: #{pr.number} — {pr.html_url}"
        except Exception as e:
            return f"ERROR: Failed to create PR: {e}"
