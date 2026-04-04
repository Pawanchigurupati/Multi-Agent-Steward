"""Unit tests for general utility tools (ConstitutionCheck)."""

from __future__ import annotations

from backend.tools.general import ConstitutionCheckTool


class TestConstitutionCheckTool:
    def setup_method(self):
        self.tool = ConstitutionCheckTool()

    def test_allowed_read_action(self):
        result = self.tool._run(
            agent_role="health",
            action_type="read",
            tenant_id="tenant-1",
        )
        assert "ALLOWED" in result

    def test_denied_deploy_outside_window(self):
        """Deploy on Saturday should be denied for non-P1."""
        from datetime import datetime
        from unittest.mock import patch

        saturday = datetime(2026, 3, 28, 10, 0)
        with patch("backend.constitution.engine.datetime") as mock_dt:
            mock_dt.now.return_value = saturday
            mock_dt.side_effect = lambda *args, **kwargs: datetime(*args, **kwargs)

            result = self.tool._run(
                agent_role="deployment",
                action_type="deploy",
                tenant_id="tenant-1",
                priority="P3",
            )
        assert "DENIED" in result or "APPROVAL_NEEDED" in result

    def test_unknown_agent_role(self):
        result = self.tool._run(
            agent_role="nonexistent_agent",
            action_type="read",
            tenant_id="tenant-1",
        )
        assert "ERROR" in result
        assert "Unknown agent role" in result

    def test_unknown_action_type(self):
        result = self.tool._run(
            agent_role="health",
            action_type="destroy",
            tenant_id="tenant-1",
        )
        assert "ERROR" in result
        assert "Unknown action type" in result

    def test_p1_deploy_allowed(self):
        """P1 deploys bypass change window restrictions."""
        from datetime import datetime
        from unittest.mock import patch

        tuesday = datetime(2026, 3, 24, 10, 0)
        with patch("backend.constitution.engine.datetime") as mock_dt:
            mock_dt.now.return_value = tuesday
            mock_dt.side_effect = lambda *args, **kwargs: datetime(*args, **kwargs)

            result = self.tool._run(
                agent_role="deployment",
                action_type="deploy",
                tenant_id="tenant-1",
                priority="P1",
            )
        assert "ALLOWED" in result or "APPROVAL_NEEDED" not in result
