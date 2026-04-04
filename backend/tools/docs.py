"""Documentation tools — Git diff analysis, Notion, Confluence, Changelog."""

from __future__ import annotations

import re
import subprocess

from crewai.tools import BaseTool
from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Git Diff Analyzer
# ---------------------------------------------------------------------------


class GitDiffAnalyzerInput(BaseModel):
    repo_path: str = Field(..., description="Path to the git repository")
    base_ref: str = Field(default="HEAD~1", description="Base commit/branch to diff from")
    head_ref: str = Field(default="HEAD", description="Head commit/branch to diff to")


class GitDiffAnalyzerTool(BaseTool):
    name: str = "Git Diff Analyzer"
    description: str = (
        "Analyze git diffs between two commits to identify documentation-relevant changes. "
        "Returns affected files, change types, and suggestions for doc updates."
    )
    args_schema: type[BaseModel] = GitDiffAnalyzerInput

    def _run(
        self,
        repo_path: str,
        base_ref: str = "HEAD~1",
        head_ref: str = "HEAD",
    ) -> str:
        try:
            result = subprocess.run(
                ["git", "diff", "--stat", "--name-status", base_ref, head_ref],
                capture_output=True,
                text=True,
                cwd=repo_path,
                timeout=30,
            )
        except Exception as e:
            return f"ERROR: Git diff failed: {e}"

        if result.returncode != 0:
            return f"ERROR: {result.stderr[:500]}"

        lines = result.stdout.strip().split("\n")
        if not lines or not lines[0]:
            return "NO_CHANGES: No differences found between the specified refs."

        api_changes = []
        config_changes = []
        doc_changes = []
        other_changes = []

        for line in lines:
            parts = line.split("\t")
            if len(parts) < 2:
                continue
            status, filepath = parts[0], parts[-1]

            if any(kw in filepath for kw in ["api", "routes", "endpoints", "schema"]):
                api_changes.append(f"  [{status}] {filepath}")
            elif any(kw in filepath for kw in ["config", ".env", ".yml", ".yaml", ".toml"]):
                config_changes.append(f"  [{status}] {filepath}")
            elif any(kw in filepath for kw in [".md", "docs/", "README"]):
                doc_changes.append(f"  [{status}] {filepath}")
            else:
                other_changes.append(f"  [{status}] {filepath}")

        sections = []
        if api_changes:
            sections.append("API changes (docs likely needed):\n" + "\n".join(api_changes))
        if config_changes:
            sections.append("Config changes:\n" + "\n".join(config_changes))
        if doc_changes:
            sections.append("Doc files changed:\n" + "\n".join(doc_changes))
        if other_changes:
            sections.append(
                f"Other changes ({len(other_changes)} files):\n" + "\n".join(other_changes[:10])
            )

        return f"DIFF {base_ref}..{head_ref}:\n" + "\n\n".join(sections)


# ---------------------------------------------------------------------------
# Notion Update
# ---------------------------------------------------------------------------


class NotionUpdateInput(BaseModel):
    page_id: str = Field(..., description="Notion page ID to update")
    content: str = Field(..., description="Markdown content to append/update")
    mode: str = Field(default="append", description="Mode: 'append' or 'replace'")


class NotionUpdateTool(BaseTool):
    name: str = "Notion Page Updater"
    description: str = (
        "Update a Notion page with new content. Supports appending or replacing page content."
    )
    args_schema: type[BaseModel] = NotionUpdateInput

    notion_token: str = ""

    def _run(self, page_id: str, content: str, mode: str = "append") -> str:
        import requests

        headers = {
            "Authorization": f"Bearer {self.notion_token}",
            "Content-Type": "application/json",
            "Notion-Version": "2022-06-28",
        }

        blocks = [
            {
                "object": "block",
                "type": "paragraph",
                "paragraph": {"rich_text": [{"type": "text", "text": {"content": paragraph}}]},
            }
            for paragraph in content.split("\n\n")
            if paragraph.strip()
        ]

        url = f"https://api.notion.com/v1/blocks/{page_id}/children"

        try:
            resp = requests.patch(url, headers=headers, json={"children": blocks}, timeout=30)
            resp.raise_for_status()
            return f"UPDATED: Notion page {page_id} — {len(blocks)} blocks added."
        except Exception as e:
            return f"ERROR: Notion update failed: {e}"


# ---------------------------------------------------------------------------
# Confluence Update
# ---------------------------------------------------------------------------


class ConfluenceUpdateInput(BaseModel):
    space_key: str = Field(..., description="Confluence space key")
    page_title: str = Field(..., description="Page title to update or create")
    content: str = Field(..., description="HTML or wiki markup content")
    base_url: str = Field(..., description="Confluence base URL")


class ConfluenceUpdateTool(BaseTool):
    name: str = "Confluence Page Updater"
    description: str = (
        "Update or create a Confluence page with new content. "
        "Use this for maintaining runbooks, architecture docs, and changelogs."
    )
    args_schema: type[BaseModel] = ConfluenceUpdateInput

    confluence_user: str = ""
    confluence_token: str = ""

    def _run(
        self,
        space_key: str,
        page_title: str,
        content: str,
        base_url: str,
    ) -> str:
        import requests

        auth = (self.confluence_user, self.confluence_token)
        search_url = f"{base_url}/rest/api/content"
        params = {"title": page_title, "spaceKey": space_key, "expand": "version"}

        try:
            resp = requests.get(search_url, auth=auth, params=params, timeout=30)
            resp.raise_for_status()
            results = resp.json().get("results", [])
        except Exception as e:
            return f"ERROR: Confluence search failed: {e}"

        body = {"storage": {"value": content, "representation": "storage"}}

        if results:
            page = results[0]
            page_id = page["id"]
            version = page["version"]["number"] + 1
            update_url = f"{base_url}/rest/api/content/{page_id}"
            payload = {
                "version": {"number": version},
                "title": page_title,
                "type": "page",
                "body": body,
            }
            try:
                resp = requests.put(update_url, auth=auth, json=payload, timeout=30)
                resp.raise_for_status()
                return f"UPDATED: Confluence page '{page_title}' (v{version})"
            except Exception as e:
                return f"ERROR: Confluence update failed: {e}"
        else:
            payload = {
                "type": "page",
                "title": page_title,
                "space": {"key": space_key},
                "body": body,
            }
            try:
                resp = requests.post(search_url, auth=auth, json=payload, timeout=30)
                resp.raise_for_status()
                return f"CREATED: Confluence page '{page_title}' in space {space_key}"
            except Exception as e:
                return f"ERROR: Confluence create failed: {e}"


# ---------------------------------------------------------------------------
# Changelog Generator
# ---------------------------------------------------------------------------


class ChangelogGeneratorInput(BaseModel):
    repo_path: str = Field(..., description="Path to the git repository")
    from_ref: str = Field(..., description="Start ref (tag or commit)")
    to_ref: str = Field(default="HEAD", description="End ref")


class ChangelogGeneratorTool(BaseTool):
    name: str = "Changelog Generator"
    description: str = (
        "Parse conventional commits between two refs and generate a grouped changelog. "
        "Groups commits by type: features, fixes, breaking changes, etc."
    )
    args_schema: type[BaseModel] = ChangelogGeneratorInput

    def _run(self, repo_path: str, from_ref: str, to_ref: str = "HEAD") -> str:
        try:
            result = subprocess.run(
                ["git", "log", "--pretty=format:%s|||%h|||%an", f"{from_ref}..{to_ref}"],
                capture_output=True,
                text=True,
                cwd=repo_path,
                timeout=30,
            )
        except Exception as e:
            return f"ERROR: Git log failed: {e}"

        if not result.stdout.strip():
            return f"NO_COMMITS: No commits found between {from_ref} and {to_ref}."

        pattern = re.compile(
            r"^(feat|fix|docs|style|refactor|perf|test|build|ci|chore|breaking)(\(.+?\))?!?:\s*(.+)"
        )

        categories: dict[str, list[str]] = {
            "feat": [],
            "fix": [],
            "breaking": [],
            "docs": [],
            "refactor": [],
            "perf": [],
            "other": [],
        }

        for line in result.stdout.strip().split("\n"):
            parts = line.split("|||")
            if len(parts) < 3:
                continue
            msg, sha, author = parts

            match = pattern.match(msg)
            if match:
                ctype = match.group(1)
                desc = match.group(3)
                entry = f"  - {desc} ({sha} by {author})"
                if "!" in msg.split(":")[0]:
                    categories["breaking"].append(entry)
                elif ctype in categories:
                    categories[ctype].append(entry)
                else:
                    categories["other"].append(entry)
            else:
                categories["other"].append(f"  - {msg} ({sha} by {author})")

        labels = {
            "breaking": "BREAKING CHANGES",
            "feat": "Features",
            "fix": "Bug Fixes",
            "docs": "Documentation",
            "refactor": "Refactoring",
            "perf": "Performance",
            "other": "Other",
        }

        sections = []
        for key in ["breaking", "feat", "fix", "docs", "refactor", "perf", "other"]:
            if categories[key]:
                sections.append(f"### {labels[key]}\n" + "\n".join(categories[key]))

        return f"## Changelog ({from_ref}..{to_ref})\n\n" + "\n\n".join(sections)
