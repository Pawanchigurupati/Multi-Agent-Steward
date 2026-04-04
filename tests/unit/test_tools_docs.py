"""Unit tests for documentation tools (GitDiff, Notion, Confluence, Changelog)."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from backend.tools.docs import (
    ChangelogGeneratorTool,
    ConfluenceUpdateTool,
    GitDiffAnalyzerTool,
    NotionUpdateTool,
)

# ---------------------------------------------------------------------------
# Git Diff Analyzer
# ---------------------------------------------------------------------------


class TestGitDiffAnalyzerTool:
    def setup_method(self):
        self.tool = GitDiffAnalyzerTool()

    @patch("backend.tools.docs.subprocess")
    def test_categorizes_changes(self, mock_subprocess):
        mock_subprocess.run.return_value = MagicMock(
            returncode=0,
            stdout=(
                "M\tbackend/api/routes/auth.py\n"
                "A\tbackend/schemas/new.py\n"
                "M\tconfig/settings.yaml\n"
                "M\tREADME.md\n"
                "M\tbackend/services/billing.py\n"
            ),
        )

        result = self.tool._run(repo_path="/repo")
        assert "API changes" in result
        assert "Config changes" in result
        assert "Doc files changed" in result

    @patch("backend.tools.docs.subprocess")
    def test_no_changes(self, mock_subprocess):
        mock_subprocess.run.return_value = MagicMock(returncode=0, stdout="")

        result = self.tool._run(repo_path="/repo")
        assert "NO_CHANGES" in result

    @patch("backend.tools.docs.subprocess")
    def test_git_error(self, mock_subprocess):
        mock_subprocess.run.return_value = MagicMock(
            returncode=128,
            stderr="fatal: bad revision",
            stdout="",
        )

        result = self.tool._run(repo_path="/repo", base_ref="nonexistent")
        assert "ERROR" in result


# ---------------------------------------------------------------------------
# Notion
# ---------------------------------------------------------------------------


class TestNotionUpdateTool:
    def setup_method(self):
        self.tool = NotionUpdateTool(notion_token="ntn_test")

    def test_update_success(self, mock_requests):
        mock_resp = MagicMock()
        mock_resp.raise_for_status = MagicMock()
        mock_requests.patch.return_value = mock_resp

        result = self.tool._run(
            page_id="page-123",
            content="New paragraph one\n\nNew paragraph two",
        )
        assert "UPDATED" in result
        assert "2 blocks" in result

    def test_update_failure(self, mock_requests):
        mock_requests.patch.side_effect = Exception("401 Unauthorized")

        result = self.tool._run(page_id="page-123", content="test")
        assert "ERROR" in result


# ---------------------------------------------------------------------------
# Confluence
# ---------------------------------------------------------------------------


class TestConfluenceUpdateTool:
    def setup_method(self):
        self.tool = ConfluenceUpdateTool(
            confluence_user="user@test.com",
            confluence_token="conf_test",
        )

    def test_update_existing_page(self, mock_requests):
        search_resp = MagicMock()
        search_resp.json.return_value = {"results": [{"id": "12345", "version": {"number": 3}}]}
        search_resp.raise_for_status = MagicMock()

        update_resp = MagicMock()
        update_resp.raise_for_status = MagicMock()

        mock_requests.get.return_value = search_resp
        mock_requests.put.return_value = update_resp

        result = self.tool._run(
            space_key="ENG",
            page_title="Runbook",
            content="<p>Updated</p>",
            base_url="https://wiki.example.com",
        )
        assert "UPDATED" in result
        assert "v4" in result

    def test_create_new_page(self, mock_requests):
        search_resp = MagicMock()
        search_resp.json.return_value = {"results": []}
        search_resp.raise_for_status = MagicMock()

        create_resp = MagicMock()
        create_resp.raise_for_status = MagicMock()

        mock_requests.get.return_value = search_resp
        mock_requests.post.return_value = create_resp

        result = self.tool._run(
            space_key="ENG",
            page_title="New Runbook",
            content="<p>Content</p>",
            base_url="https://wiki.example.com",
        )
        assert "CREATED" in result


# ---------------------------------------------------------------------------
# Changelog Generator
# ---------------------------------------------------------------------------


class TestChangelogGeneratorTool:
    def setup_method(self):
        self.tool = ChangelogGeneratorTool()

    @patch("backend.tools.docs.subprocess")
    def test_parses_conventional_commits(self, mock_subprocess):
        mock_subprocess.run.return_value = MagicMock(
            returncode=0,
            stdout=(
                "feat(auth): add SSO login|||abc1234|||Alice\n"
                "fix(api): handle null response|||def5678|||Bob\n"
                "docs: update README|||ghi9012|||Charlie\n"
                "chore: bump deps|||jkl3456|||Dave\n"
            ),
        )

        result = self.tool._run(repo_path="/repo", from_ref="v1.0.0")
        assert "Features" in result
        assert "Bug Fixes" in result
        assert "Documentation" in result
        assert "add SSO login" in result

    @patch("backend.tools.docs.subprocess")
    def test_breaking_change(self, mock_subprocess):
        mock_subprocess.run.return_value = MagicMock(
            returncode=0,
            stdout="feat!: remove legacy API|||abc1234|||Alice\n",
        )

        result = self.tool._run(repo_path="/repo", from_ref="v1.0.0")
        assert "BREAKING CHANGES" in result

    @patch("backend.tools.docs.subprocess")
    def test_no_commits(self, mock_subprocess):
        mock_subprocess.run.return_value = MagicMock(returncode=0, stdout="")

        result = self.tool._run(repo_path="/repo", from_ref="v2.0.0")
        assert "NO_COMMITS" in result
