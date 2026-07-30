from __future__ import annotations

import os

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

from packages.persistence_postgres import build_engine


def test_phase3_migration_upgrades_clean_database_and_has_no_drift() -> None:
    url = os.environ.get("COMMITLAYER_TEST_DATABASE_URL")
    if url is None:
        pytest.skip("migration test requires COMMITLAYER_TEST_DATABASE_URL")
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url)
    os.environ["COMMITLAYER_DATABASE_URL"] = url
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    command.check(config)

    engine = build_engine(url)
    tables = set(inspect(engine).get_table_names())
    engine.dispose()
    assert {
        "workspaces",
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
        "outbox",
        "callback_inbox",
        "compensations",
        "verifications",
        "receipts",
        "workspace_quotas",
    } <= tables
