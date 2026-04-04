"""Unit tests for security tools (Snyk, Dependabot, Trivy, GitHub PR)."""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

from backend.tools.security import (
    DependabotAlertsTool,
    GitHubPRTool,
    SnykVulnerabilityTool,
    TrivyContainerScanTool,
)

# ---------------------------------------------------------------------------
# Snyk
# ---------------------------------------------------------------------------


class TestSnykVulnerabilityTool:
    def setup_method(self):
        self.tool = SnykVulnerabilityTool(snyk_token="test-token")

    def test_vulnerabilities_found(self, mock_requests):
        mock_resp = MagicMock()
        mock_resp.json.return_value = {
            "data": [
                {
                    "attributes": {
                        "title": "SQL Injection in django",
                        "severity": "critical",
                        "cvss_score": 9.8,
                        "package": "django",
                    }
                },
                {
                    "attributes": {
                        "title": "XSS in jinja2",
                        "severity": "high",
                        "cvss_score": 7.5,
                        "package": "jinja2",
                    }
                },
            ]
        }
        mock_resp.raise_for_status = MagicMock()
        mock_requests.get.return_value = mock_resp

        result = self.tool._run(org_id="org-1")
        assert "FOUND 2 vulnerabilities" in result
        assert "SQL Injection" in result
        assert "django" in result

    def test_no_vulnerabilities(self, mock_requests):
        mock_resp = MagicMock()
        mock_resp.json.return_value = {"data": []}
        mock_resp.raise_for_status = MagicMock()
        mock_requests.get.return_value = mock_resp

        result = self.tool._run(org_id="org-1", severity_threshold="critical")
        assert "CLEAN" in result

    def test_api_error(self, mock_requests):
        mock_requests.get.side_effect = Exception("Connection timeout")

        result = self.tool._run(org_id="org-1")
        assert "ERROR" in result


# ---------------------------------------------------------------------------
# Dependabot
# ---------------------------------------------------------------------------


class TestDependabotAlertsTool:
    def setup_method(self):
        self.tool = DependabotAlertsTool(github_token="ghp_test")

    def test_alerts_found(self, mock_requests):
        mock_resp = MagicMock()
        mock_resp.json.return_value = [
            {
                "security_vulnerability": {"package": {"name": "lodash"}},
                "security_advisory": {
                    "severity": "high",
                    "summary": "Prototype Pollution",
                    "ghsa_id": "GHSA-xxxx",
                },
            }
        ]
        mock_resp.raise_for_status = MagicMock()
        mock_requests.get.return_value = mock_resp

        result = self.tool._run(owner="org", repo="app")
        assert "FOUND 1" in result
        assert "Prototype Pollution" in result

    def test_no_alerts(self, mock_requests):
        mock_resp = MagicMock()
        mock_resp.json.return_value = []
        mock_resp.raise_for_status = MagicMock()
        mock_requests.get.return_value = mock_resp

        result = self.tool._run(owner="org", repo="app")
        assert "CLEAN" in result


# ---------------------------------------------------------------------------
# Trivy
# ---------------------------------------------------------------------------


class TestTrivyContainerScanTool:
    def setup_method(self):
        self.tool = TrivyContainerScanTool()

    @patch("backend.tools.security.subprocess")
    def test_vulnerabilities_found(self, mock_subprocess):
        trivy_output = {
            "Results": [
                {
                    "Vulnerabilities": [
                        {
                            "VulnerabilityID": "CVE-2026-1234",
                            "Severity": "CRITICAL",
                            "PkgName": "openssl",
                            "FixedVersion": "3.0.14",
                        }
                    ]
                }
            ]
        }
        mock_subprocess.run.return_value = MagicMock(
            returncode=0,
            stdout=json.dumps(trivy_output),
            stderr="",
        )

        result = self.tool._run(image="nginx:latest")
        assert "FOUND 1" in result
        assert "CVE-2026-1234" in result
        assert "openssl" in result

    @patch("backend.tools.security.subprocess")
    def test_clean_image(self, mock_subprocess):
        mock_subprocess.run.return_value = MagicMock(
            returncode=0,
            stdout=json.dumps({"Results": [{"Vulnerabilities": None}]}),
            stderr="",
        )

        result = self.tool._run(image="alpine:latest")
        assert "CLEAN" in result

    @patch("backend.tools.security.subprocess")
    def test_trivy_not_installed(self, mock_subprocess):
        mock_subprocess.run.side_effect = FileNotFoundError()

        result = self.tool._run(image="test:latest")
        assert "ERROR" in result
        assert "not found" in result

    @patch("backend.tools.security.subprocess")
    def test_scan_timeout(self, mock_subprocess):
        import subprocess as real_subprocess

        mock_subprocess.run.side_effect = real_subprocess.TimeoutExpired(cmd="trivy", timeout=300)
        mock_subprocess.TimeoutExpired = real_subprocess.TimeoutExpired

        result = self.tool._run(image="huge:latest")
        assert "TIMEOUT" in result


# ---------------------------------------------------------------------------
# GitHub PR
# ---------------------------------------------------------------------------


class TestGitHubPRTool:
    def setup_method(self):
        self.tool = GitHubPRTool(github_token="ghp_test")

    def test_create_pr_success(self, mock_github):
        mock_repo = MagicMock()
        mock_branch = MagicMock()
        mock_branch.commit.sha = "abc123"
        mock_repo.get_branch.return_value = mock_branch
        mock_pr = MagicMock()
        mock_pr.number = 42
        mock_pr.html_url = "https://github.com/org/repo/pull/42"
        mock_repo.create_pull.return_value = mock_pr
        mock_github.Github.return_value.get_repo.return_value = mock_repo

        result = self.tool._run(
            owner="org",
            repo="repo",
            branch_name="fix/vuln",
            title="Fix vulnerability",
            body="Automated fix",
            file_updates=[
                {
                    "path": "requirements.txt",
                    "content": "django==5.1",
                    "message": "bump django",
                }
            ],
        )
        assert "PR_CREATED" in result
        assert "#42" in result

    def test_repo_not_accessible(self, mock_github):
        mock_github.Github.return_value.get_repo.side_effect = Exception("Not Found")

        result = self.tool._run(
            owner="org",
            repo="private",
            branch_name="fix/test",
            title="Test",
        )
        assert "ERROR" in result
        assert "Cannot access" in result
