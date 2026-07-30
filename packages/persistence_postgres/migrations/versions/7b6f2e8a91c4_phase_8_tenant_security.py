"""phase 8 tenant security

Revision ID: 7b6f2e8a91c4
Revises: e68b6c16175e
Create Date: 2026-07-30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "7b6f2e8a91c4"
down_revision: str | None = "e68b6c16175e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_WORKSPACE_TABLES = (
    "actors",
    "intents",
    "intent_revisions",
    "transactions",
    "plan_revisions",
    "actions",
    "action_dependencies",
    "state_snapshots",
    "change_sets",
    "approvals",
    "audit_events",
    "execution_attempts",
    "external_effects",
    "compensations",
    "verifications",
    "receipts",
    "outbox",
    "callback_inbox",
    "workspace_quotas",
)


def upgrade() -> None:
    op.create_table(
        "workspace_quotas",
        sa.Column("workspace_id", sa.String(length=128), nullable=False),
        sa.Column("max_actions_per_plan", sa.Integer(), server_default="100", nullable=False),
        sa.Column("max_open_transactions", sa.Integer(), server_default="1000", nullable=False),
        sa.Column("max_request_bytes", sa.Integer(), server_default="1048576", nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("max_actions_per_plan BETWEEN 1 AND 1000"),
        sa.CheckConstraint("max_open_transactions BETWEEN 1 AND 100000"),
        sa.CheckConstraint("max_request_bytes BETWEEN 1024 AND 10485760"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"]),
        sa.PrimaryKeyConstraint("workspace_id"),
    )
    connection = op.get_bind()
    connection.execute(
        sa.text(
            "DO $$ BEGIN "
            "IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'commitlayer_runtime') THEN "
            "CREATE ROLE commitlayer_runtime NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
            "NOINHERIT NOREPLICATION NOBYPASSRLS; END IF; "
            "IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'commitlayer_migrator') THEN "
            "CREATE ROLE commitlayer_migrator NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
            "NOINHERIT NOREPLICATION NOBYPASSRLS; END IF; END $$"
        )
    )
    connection.execute(
        sa.text(
            "DO $$ BEGIN "
            "IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'commitlayer_runtime_user') THEN "
            "GRANT commitlayer_runtime TO commitlayer_runtime_user; END IF; "
            "IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'commitlayer_migration') THEN "
            "GRANT commitlayer_migrator TO commitlayer_migration; END IF; END $$"
        )
    )
    connection.execute(sa.text("GRANT USAGE ON SCHEMA public TO commitlayer_runtime"))
    connection.execute(
        sa.text(
            "GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public "
            "TO commitlayer_runtime"
        )
    )
    connection.execute(
        sa.text("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO commitlayer_runtime")
    )
    connection.execute(
        sa.text("GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO commitlayer_migrator")
    )
    connection.execute(
        sa.text("GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO commitlayer_migrator")
    )
    connection.execute(
        sa.text(
            "ALTER DEFAULT PRIVILEGES GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES "
            "TO commitlayer_runtime"
        )
    )
    connection.execute(
        sa.text("ALTER DEFAULT PRIVILEGES GRANT USAGE, SELECT ON SEQUENCES TO commitlayer_runtime")
    )
    _enable_rls("workspaces", "id")
    for table in _WORKSPACE_TABLES:
        _enable_rls(table, "workspace_id")


def _enable_rls(table: str, workspace_column: str) -> None:
    op.execute(sa.text(f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY'))
    op.execute(sa.text(f'ALTER TABLE "{table}" FORCE ROW LEVEL SECURITY'))
    op.execute(
        sa.text(
            f'CREATE POLICY workspace_isolation ON "{table}" '
            f"USING ({workspace_column} = "
            "NULLIF(current_setting('commitlayer.workspace_id', true), '')) "
            f"WITH CHECK ({workspace_column} = "
            "NULLIF(current_setting('commitlayer.workspace_id', true), ''))"
        )
    )


def downgrade() -> None:
    for table in (*_WORKSPACE_TABLES, "workspaces"):
        op.execute(sa.text(f'DROP POLICY IF EXISTS workspace_isolation ON "{table}"'))
        op.execute(sa.text(f'ALTER TABLE "{table}" NO FORCE ROW LEVEL SECURITY'))
        op.execute(sa.text(f'ALTER TABLE "{table}" DISABLE ROW LEVEL SECURITY'))
    op.drop_table("workspace_quotas")
