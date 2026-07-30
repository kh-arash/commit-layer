from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import Engine, update

from demo.property_operations.adapter import InMemoryPropertyAdapter
from demo.property_operations.domain.plans import (
    build_out_of_scope_plan_json,
    build_phase2_safe_plan_json,
)
from demo.property_operations.scenario.phase2_demo import run_property_preflight
from packages.persistence_postgres import DurableExecutionRepository, PersistenceConflict
from packages.persistence_postgres.models import WorkspaceQuotaRow


def test_workspace_open_transaction_quota_fails_closed(
    phase3_engine: Engine,
    phase3_repository: DurableExecutionRepository,
) -> None:
    now = datetime.now(UTC)
    first = run_property_preflight(
        build_phase2_safe_plan_json(),
        transaction_id="quota-transaction-1",
        adapter=InMemoryPropertyAdapter(),
        observed_at=now,
    )
    assert phase3_repository.persist_preflight(
        workspace_id="quota-workspace",
        client_request_id="quota-request-1",
        transaction=first.transaction,
        change_set=first.change_set,
        snapshots=first.snapshots,
        timeline=first.timeline,
        now=now,
    )
    with phase3_engine.begin() as connection:
        connection.execute(
            update(WorkspaceQuotaRow)
            .where(WorkspaceQuotaRow.workspace_id == "quota-workspace")
            .values(max_open_transactions=1)
        )
    second = run_property_preflight(
        build_phase2_safe_plan_json(),
        transaction_id="quota-transaction-2",
        adapter=InMemoryPropertyAdapter(),
        observed_at=now + timedelta(seconds=1),
    )
    with pytest.raises(PersistenceConflict, match="open transaction quota"):
        phase3_repository.persist_preflight(
            workspace_id="quota-workspace",
            client_request_id="quota-request-2",
            transaction=second.transaction,
            change_set=second.change_set,
            snapshots=second.snapshots,
            timeline=second.timeline,
            now=now + timedelta(seconds=1),
        )
    with phase3_engine.begin() as connection:
        connection.execute(
            update(WorkspaceQuotaRow)
            .where(WorkspaceQuotaRow.workspace_id == "quota-workspace")
            .values(max_open_transactions=1000, max_actions_per_plan=1)
        )
    with pytest.raises(PersistenceConflict, match="plan action quota"):
        phase3_repository.persist_preflight(
            workspace_id="quota-workspace",
            client_request_id="quota-request-3",
            transaction=second.transaction,
            change_set=second.change_set,
            snapshots=second.snapshots,
            timeline=second.timeline,
            now=now + timedelta(seconds=2),
        )


def test_blocked_transactions_do_not_consume_open_transaction_quota(
    phase3_engine: Engine,
    phase3_repository: DurableExecutionRepository,
) -> None:
    now = datetime.now(UTC)
    blocked = run_property_preflight(
        build_out_of_scope_plan_json(),
        transaction_id="blocked-quota-transaction",
        adapter=InMemoryPropertyAdapter(),
        observed_at=now,
    )
    assert blocked.transaction.state == "BLOCKED"
    assert phase3_repository.persist_preflight(
        workspace_id="blocked-quota-workspace",
        client_request_id="blocked-quota-request",
        transaction=blocked.transaction,
        change_set=blocked.change_set,
        snapshots=blocked.snapshots,
        timeline=blocked.timeline,
        now=now,
    )
    with phase3_engine.begin() as connection:
        connection.execute(
            update(WorkspaceQuotaRow)
            .where(WorkspaceQuotaRow.workspace_id == "blocked-quota-workspace")
            .values(max_open_transactions=1)
        )

    ready = run_property_preflight(
        build_phase2_safe_plan_json(),
        transaction_id="ready-quota-transaction",
        adapter=InMemoryPropertyAdapter(),
        observed_at=now + timedelta(seconds=1),
    )
    assert ready.transaction.state == "READY"
    assert phase3_repository.persist_preflight(
        workspace_id="blocked-quota-workspace",
        client_request_id="ready-quota-request",
        transaction=ready.transaction,
        change_set=ready.change_set,
        snapshots=ready.snapshots,
        timeline=ready.timeline,
        now=now + timedelta(seconds=1),
    )

    another_ready = run_property_preflight(
        build_phase2_safe_plan_json(),
        transaction_id="another-ready-quota-transaction",
        adapter=InMemoryPropertyAdapter(),
        observed_at=now + timedelta(seconds=2),
    )
    with pytest.raises(PersistenceConflict, match="open transaction quota"):
        phase3_repository.persist_preflight(
            workspace_id="blocked-quota-workspace",
            client_request_id="another-ready-quota-request",
            transaction=another_ready.transaction,
            change_set=another_ready.change_set,
            snapshots=another_ready.snapshots,
            timeline=another_ready.timeline,
            now=now + timedelta(seconds=2),
        )
