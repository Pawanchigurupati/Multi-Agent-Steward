"""Constitution configuration loader with per-tenant overrides."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import yaml

from backend.constitution.types import (
    EscalationChannel,
    EscalationRule,
    Priority,
    SeverityMapping,
)

_DEFAULT_CONFIG_PATH = Path(__file__).parent / "defaults.yaml"


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Deep merge override into base. Override values take precedence."""
    result = copy.deepcopy(base)
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = copy.deepcopy(value)
    return result


class ConstitutionConfig:
    """Loads and provides access to Constitution configuration.

    Loads defaults from defaults.yaml, then optionally merges per-tenant
    overrides from a tenant-specific YAML file.
    """

    def __init__(
        self,
        defaults_path: Path | None = None,
        tenant_overrides: dict[str, Any] | None = None,
    ) -> None:
        path = defaults_path or _DEFAULT_CONFIG_PATH
        with open(path) as f:
            self._config: dict[str, Any] = yaml.safe_load(f)

        if tenant_overrides:
            self._config = _deep_merge(self._config, tenant_overrides)

    @classmethod
    def for_tenant(
        cls,
        tenant_id: str,
        tenants_dir: Path | None = None,
    ) -> ConstitutionConfig:
        """Load config with tenant-specific overrides if they exist."""
        overrides: dict[str, Any] | None = None
        if tenants_dir:
            tenant_file = tenants_dir / f"{tenant_id}.yaml"
            if tenant_file.exists():
                with open(tenant_file) as f:
                    overrides = yaml.safe_load(f)
        return cls(tenant_overrides=overrides)

    @property
    def change_windows(self) -> dict[str, Any]:
        return self._config["change_windows"]

    @property
    def blast_radius(self) -> dict[str, int]:
        return self._config["blast_radius"]

    @property
    def approval_matrix(self) -> dict[str, dict[str, bool]]:
        return self._config["approval_matrix"]

    @property
    def rate_limits(self) -> dict[str, int]:
        return self._config["rate_limits"]

    @property
    def agent_permissions(self) -> dict[str, list[str]]:
        return self._config["agent_permissions"]

    def get_severity_mappings(self) -> list[SeverityMapping]:
        return [
            SeverityMapping(
                min_cvss=m["min_cvss"],
                max_cvss=m["max_cvss"],
                priority=Priority(m["priority"]),
                label=m["label"],
            )
            for m in self._config["severity_mapping"]
        ]

    def get_escalation_rule(self, priority: Priority) -> EscalationRule:
        rule = self._config["escalation_rules"][priority.value]
        return EscalationRule(
            priority=priority,
            channels=[EscalationChannel(c) for c in rule["channels"]],
            initial_timeout_minutes=rule["initial_timeout_minutes"],
            auto_escalate_after_minutes=rule["auto_escalate_after_minutes"],
            max_escalations=rule["max_escalations"],
        )

    def requires_approval(self, action_type: str, priority: Priority) -> bool:
        """Check if an action+priority combo requires human approval."""
        action_rules = self.approval_matrix.get(action_type)
        if action_rules is None:
            return False
        return action_rules.get(priority.value, False)

    def get_blast_radius_limit(self, priority: Priority) -> int:
        return self.blast_radius.get(priority.value, 1)

    def get_rate_limit(self, action_type: str) -> int:
        return self.rate_limits.get(action_type, self.rate_limits["default"])

    def get_agent_allowed_actions(self, agent_role: str) -> list[str]:
        return self.agent_permissions.get(agent_role, [])
