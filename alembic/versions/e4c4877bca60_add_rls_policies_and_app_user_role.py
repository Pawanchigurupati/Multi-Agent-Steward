"""add RLS policies and app_user role

Revision ID: e4c4877bca60
Revises: 5492e3e25bd9
Create Date: 2026-03-28 19:26:33.729898

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "e4c4877bca60"
down_revision: str | Sequence[str] | None = "5492e3e25bd9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Tables that have tenant_id and need RLS
RLS_TABLES = [
    "users",
    "incidents",
    "tickets",
    "agent_runs",
    "change_requests",
    "deployments",
    "cost_reports",
    "sla_records",
]


def upgrade() -> None:
    """Create app_user role, enable RLS, and add policies."""

    # 1. Create app_user role (non-superuser) if it doesn't exist
    op.execute(
        """
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'app_user') THEN
                CREATE ROLE app_user LOGIN PASSWORD 'app_user_password';
            END IF;
        END $$;
        """
    )

    # 2. Grant usage on schema and tables
    op.execute("GRANT USAGE ON SCHEMA public TO app_user;")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO app_user;")
    op.execute(
        "ALTER DEFAULT PRIVILEGES IN SCHEMA public "
        "GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO app_user;"
    )

    # 3. Enable RLS and create policies on all tenant-scoped tables
    for table in RLS_TABLES:
        # Enable RLS
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;")

        # Force RLS even for table owner (important for superuser connections)
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY;")

        # Create policy: rows visible only when tenant_id matches session var
        op.execute(
            f"""
            CREATE POLICY tenant_isolation ON {table}
                USING (tenant_id = current_setting('app.current_tenant_id', true))
                WITH CHECK (tenant_id = current_setting('app.current_tenant_id', true));
            """
        )

    # 4. Exempt the superuser/migration role from RLS
    #    The 'steward' role (used for migrations) bypasses RLS
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'steward') THEN
                ALTER ROLE steward BYPASSRLS;
            END IF;
        END $$;
        """
    )


def downgrade() -> None:
    """Remove RLS policies and app_user role."""

    for table in RLS_TABLES:
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation ON {table};")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY;")
        op.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY;")

    op.execute("REVOKE ALL ON ALL TABLES IN SCHEMA public FROM app_user;")
    op.execute("REVOKE USAGE ON SCHEMA public FROM app_user;")
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'app_user') THEN
                DROP ROLE app_user;
            END IF;
        END $$;
        """
    )
