from __future__ import annotations

import os

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from packages.persistence_postgres import build_engine


def test_runtime_role_cannot_bypass_rls_and_missing_context_denies() -> None:
    url = os.environ.get("COMMITLAYER_TEST_DATABASE_URL")
    if url is None:
        pytest.skip("Phase 8 RLS test requires COMMITLAYER_TEST_DATABASE_URL")
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url)
    os.environ["COMMITLAYER_DATABASE_URL"] = url
    command.upgrade(config, "head")

    admin = build_engine(url)
    with admin.begin() as connection:
        protected_tables = set(
            connection.scalars(
                text(
                    "SELECT relname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
                    "WHERE n.nspname='public' AND c.relrowsecurity AND c.relforcerowsecurity"
                )
            )
        )
        assert {
            "workspaces",
            "transactions",
            "actions",
            "approvals",
            "external_effects",
            "callback_inbox",
            "audit_events",
            "receipts",
            "workspace_quotas",
        } <= protected_tables
        connection.execute(text("DROP ROLE IF EXISTS commitlayer_phase8_test"))
        connection.execute(
            text(
                "CREATE ROLE commitlayer_phase8_test LOGIN PASSWORD 'phase8-test-password' "
                "NOSUPERUSER NOCREATEDB NOCREATEROLE INHERIT NOREPLICATION NOBYPASSRLS"
            )
        )
        connection.execute(text("GRANT commitlayer_runtime TO commitlayer_phase8_test"))
        connection.execute(
            text(
                "INSERT INTO workspaces (id, slug, status, created_at, updated_at, version) "
                "VALUES ('rls-a', 'rls-a', 'active', now(), now(), 1), "
                "('rls-b', 'rls-b', 'active', now(), now(), 1) "
                "ON CONFLICT (id) DO NOTHING"
            )
        )

    runtime_url = make_url(url).set(
        username="commitlayer_phase8_test",
        password="phase8-test-password",
    )
    runtime = create_engine(runtime_url)
    with runtime.connect() as connection:
        assert connection.scalar(text("SELECT count(*) FROM workspaces")) == 0
        connection.rollback()
        transaction = connection.begin()
        connection.execute(text("SELECT set_config('commitlayer.workspace_id', 'rls-a', true)"))
        assert connection.scalar(text("SELECT count(*) FROM workspaces")) == 1
        assert connection.scalar(text("SELECT id FROM workspaces")) == "rls-a"
        transaction.rollback()

    with admin.connect() as connection:
        attributes = connection.execute(
            text(
                "SELECT rolsuper, rolbypassrls FROM pg_roles "
                "WHERE rolname = 'commitlayer_phase8_test'"
            )
        ).one()
        assert attributes == (False, False)
    runtime.dispose()
    with admin.begin() as connection:
        connection.execute(text("DROP ROLE commitlayer_phase8_test"))
    admin.dispose()
