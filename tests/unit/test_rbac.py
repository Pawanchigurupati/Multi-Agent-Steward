"""Unit tests for the RBAC system."""

from __future__ import annotations

from backend.core.rbac import ROLE_PERMISSIONS, Permission, Role, has_permission


class TestRolePermissions:
    def test_platform_admin_has_all_permissions(self) -> None:
        for perm in Permission:
            assert has_permission(Role.PLATFORM_ADMIN, perm)

    def test_viewer_read_only(self) -> None:
        # Viewer can view
        assert has_permission(Role.VIEWER, Permission.VIEW_INCIDENTS)
        assert has_permission(Role.VIEWER, Permission.VIEW_REPORTS)
        assert has_permission(Role.VIEWER, Permission.VIEW_COSTS)

        # Viewer cannot create/update/approve
        assert not has_permission(Role.VIEWER, Permission.CREATE_INCIDENTS)
        assert not has_permission(Role.VIEWER, Permission.UPDATE_INCIDENTS)
        assert not has_permission(Role.VIEWER, Permission.APPROVE_CHANGES)
        assert not has_permission(Role.VIEWER, Permission.TRIGGER_AGENTS)
        assert not has_permission(Role.VIEWER, Permission.MANAGE_USERS)

    def test_operator_can_act_but_not_approve(self) -> None:
        assert has_permission(Role.OPERATOR, Permission.CREATE_TICKETS)
        assert has_permission(Role.OPERATOR, Permission.TRIGGER_AGENTS)
        assert not has_permission(Role.OPERATOR, Permission.APPROVE_CHANGES)
        assert not has_permission(Role.OPERATOR, Permission.TRIGGER_DEPLOYMENTS)

    def test_manager_can_approve(self) -> None:
        assert has_permission(Role.MANAGER, Permission.APPROVE_CHANGES)
        assert has_permission(Role.MANAGER, Permission.TRIGGER_AGENTS)
        assert not has_permission(Role.MANAGER, Permission.MANAGE_USERS)
        assert not has_permission(Role.MANAGER, Permission.TRIGGER_DEPLOYMENTS)

    def test_tenant_admin_can_manage_users(self) -> None:
        assert has_permission(Role.TENANT_ADMIN, Permission.MANAGE_USERS)
        assert has_permission(Role.TENANT_ADMIN, Permission.TRIGGER_DEPLOYMENTS)
        assert not has_permission(Role.TENANT_ADMIN, Permission.MANAGE_TENANTS)

    def test_invalid_role_returns_false(self) -> None:
        assert not has_permission("nonexistent_role", Permission.VIEW_REPORTS)

    def test_role_hierarchy_is_superset(self) -> None:
        """Each higher role should have at least all the permissions of the lower role."""
        hierarchy = [Role.VIEWER, Role.OPERATOR, Role.MANAGER, Role.TENANT_ADMIN]
        for i in range(len(hierarchy) - 1):
            lower = ROLE_PERMISSIONS[hierarchy[i]]
            higher = ROLE_PERMISSIONS[hierarchy[i + 1]]
            assert lower.issubset(higher), (
                f"{hierarchy[i + 1]} should be a superset of {hierarchy[i]}"
            )
