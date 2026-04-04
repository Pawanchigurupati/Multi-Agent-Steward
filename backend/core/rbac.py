"""Role-Based Access Control (RBAC) system.

5 roles:
  - platform_admin: Full access across all tenants
  - tenant_admin:   Full access within their tenant
  - manager:        Can approve changes, view reports, manage tickets
  - operator:       Can view and act on tickets, trigger agents
  - viewer:         Read-only access to dashboards and reports
"""

from __future__ import annotations

from enum import StrEnum

from fastapi import Depends, HTTPException, status

from backend.core.security import TokenPayload, get_current_user


class Role(StrEnum):
    PLATFORM_ADMIN = "platform_admin"
    TENANT_ADMIN = "tenant_admin"
    MANAGER = "manager"
    OPERATOR = "operator"
    VIEWER = "viewer"


class Permission(StrEnum):
    # Tenant management
    MANAGE_TENANTS = "manage_tenants"
    MANAGE_USERS = "manage_users"

    # Incidents & tickets
    VIEW_INCIDENTS = "view_incidents"
    CREATE_INCIDENTS = "create_incidents"
    UPDATE_INCIDENTS = "update_incidents"

    VIEW_TICKETS = "view_tickets"
    CREATE_TICKETS = "create_tickets"
    UPDATE_TICKETS = "update_tickets"

    # Changes & deployments
    VIEW_CHANGES = "view_changes"
    CREATE_CHANGES = "create_changes"
    APPROVE_CHANGES = "approve_changes"

    VIEW_DEPLOYMENTS = "view_deployments"
    TRIGGER_DEPLOYMENTS = "trigger_deployments"

    # Agents
    VIEW_AGENT_RUNS = "view_agent_runs"
    TRIGGER_AGENTS = "trigger_agents"

    # Reports
    VIEW_REPORTS = "view_reports"
    EXPORT_REPORTS = "export_reports"

    # Cost
    VIEW_COSTS = "view_costs"


# Role → permission mapping
ROLE_PERMISSIONS: dict[Role, set[Permission]] = {
    Role.PLATFORM_ADMIN: set(Permission),  # All permissions
    Role.TENANT_ADMIN: {
        Permission.MANAGE_USERS,
        Permission.VIEW_INCIDENTS,
        Permission.CREATE_INCIDENTS,
        Permission.UPDATE_INCIDENTS,
        Permission.VIEW_TICKETS,
        Permission.CREATE_TICKETS,
        Permission.UPDATE_TICKETS,
        Permission.VIEW_CHANGES,
        Permission.CREATE_CHANGES,
        Permission.APPROVE_CHANGES,
        Permission.VIEW_DEPLOYMENTS,
        Permission.TRIGGER_DEPLOYMENTS,
        Permission.VIEW_AGENT_RUNS,
        Permission.TRIGGER_AGENTS,
        Permission.VIEW_REPORTS,
        Permission.EXPORT_REPORTS,
        Permission.VIEW_COSTS,
    },
    Role.MANAGER: {
        Permission.VIEW_INCIDENTS,
        Permission.CREATE_INCIDENTS,
        Permission.UPDATE_INCIDENTS,
        Permission.VIEW_TICKETS,
        Permission.CREATE_TICKETS,
        Permission.UPDATE_TICKETS,
        Permission.VIEW_CHANGES,
        Permission.CREATE_CHANGES,
        Permission.APPROVE_CHANGES,
        Permission.VIEW_DEPLOYMENTS,
        Permission.VIEW_AGENT_RUNS,
        Permission.TRIGGER_AGENTS,
        Permission.VIEW_REPORTS,
        Permission.EXPORT_REPORTS,
        Permission.VIEW_COSTS,
    },
    Role.OPERATOR: {
        Permission.VIEW_INCIDENTS,
        Permission.CREATE_INCIDENTS,
        Permission.UPDATE_INCIDENTS,
        Permission.VIEW_TICKETS,
        Permission.CREATE_TICKETS,
        Permission.UPDATE_TICKETS,
        Permission.VIEW_CHANGES,
        Permission.CREATE_CHANGES,
        Permission.VIEW_DEPLOYMENTS,
        Permission.VIEW_AGENT_RUNS,
        Permission.TRIGGER_AGENTS,
        Permission.VIEW_REPORTS,
        Permission.VIEW_COSTS,
    },
    Role.VIEWER: {
        Permission.VIEW_INCIDENTS,
        Permission.VIEW_TICKETS,
        Permission.VIEW_CHANGES,
        Permission.VIEW_DEPLOYMENTS,
        Permission.VIEW_AGENT_RUNS,
        Permission.VIEW_REPORTS,
        Permission.VIEW_COSTS,
    },
}


def has_permission(role: str, permission: Permission) -> bool:
    """Check if a role has a specific permission."""
    try:
        role_enum = Role(role)
    except ValueError:
        return False
    return permission in ROLE_PERMISSIONS.get(role_enum, set())


def require_permission(*permissions: Permission):
    """FastAPI dependency factory: require one or more permissions.

    Usage:
        @router.get("/reports", dependencies=[Depends(require_permission(Permission.VIEW_REPORTS))])
        async def get_reports(...):
            ...
    """

    def dependency(current_user: TokenPayload = Depends(get_current_user)) -> TokenPayload:
        for perm in permissions:
            if not has_permission(current_user.role, perm):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Permission denied: requires '{perm.value}'",
                )
        return current_user

    return dependency
