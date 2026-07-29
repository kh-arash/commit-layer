from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import Engine

from demo.property_operations.domain.plans import build_faulty_plan_json
from demo.property_operations.network_adapter import PropertyNetworkAdapter
from demo.property_operations.scenario.phase3_demo import (
    prepare_phase3_transaction,
    run_phase3_demo,
)
from packages.application import deserialize_plan
from packages.application.execution import ProviderEffect, WorkerCrash, run_worker_once
from packages.persistence_postgres import (
    DurableExecutionRepository,
    LogicalRetryConflict,
    PersistenceConflict,
    build_session_factory,
)

NOW = datetime(2026, 7, 28, 12, 0, tzinfo=UTC)


def test_timeout_restart_and_unknown_paths_meet_phase3_acceptance(
    phase3_repository: DurableExecutionRepository,
    property_provider_url: str,
) -> None:
    result = run_phase3_demo(
        phase3_repository,
        provider_url=property_provider_url,
        workspace_id="reliability-acceptance",
    )

    timeout = result["timeout_after_success"]
    assert timeout["dispatch_result"] == "reconciled"
    assert timeout["blind_retry_performed"] is False
    assert timeout["provider_dispatches"] == 1
    assert len(timeout["transaction"]["attempts"]) == 2
    assert len(timeout["transaction"]["effects"]) == 2

    restart = result["worker_restart"]
    assert restart["restart_result"] == "reconciled"
    assert restart["provider_dispatches"] == 1
    assert restart["transaction"]["state"] == "VERIFYING"

    unknown = result["unknown_outcome"]
    assert unknown["result"] == "manual_review"
    assert unknown["transaction"]["state"] == "MANUAL_REVIEW"
    assert unknown["unsafe_dependent_attempted"] is False
    assert (
        next(
            action
            for action in unknown["transaction"]["actions"]
            if action["action_id"] == "act_notify"
        )["state"]
        == "PENDING"
    )


def test_two_workers_lease_one_action_and_commit_retry_key_is_stable(
    phase3_repository: DurableExecutionRepository,
) -> None:
    setup = prepare_phase3_transaction(
        phase3_repository,
        workspace_id="concurrency",
        transaction_id="concurrency:transaction",
        fault=None,
    )
    same_version = phase3_repository.request_commit(
        workspace_id="concurrency",
        transaction_id="concurrency:transaction",
        idempotency_key="commit:concurrency:transaction",
        expected_version=1,
        expected_plan_digest=str(setup["plan_digest"]),
        now=NOW + timedelta(seconds=1),
    )
    assert same_version == 2
    with pytest.raises(LogicalRetryConflict):
        phase3_repository.request_commit(
            workspace_id="concurrency",
            transaction_id="concurrency:transaction",
            idempotency_key="different-key",
            expected_version=2,
            expected_plan_digest=str(setup["plan_digest"]),
            now=NOW + timedelta(seconds=1),
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        leases = list(
            pool.map(
                lambda worker: phase3_repository.lease_next(
                    worker_id=worker,
                    now=NOW + timedelta(seconds=2),
                    lease_for=timedelta(seconds=30),
                ),
                ("worker-1", "worker-2"),
            )
        )
    assert sum(lease is not None for lease in leases) == 1


def test_crash_before_provider_call_reconciles_absent_before_safe_retry(
    phase3_repository: DurableExecutionRepository,
    property_provider_url: str,
) -> None:
    import httpx

    httpx.post(f"{property_provider_url}/reset", timeout=2).raise_for_status()
    prepare_phase3_transaction(
        phase3_repository,
        workspace_id="crash-before",
        transaction_id="crash-before:transaction",
        fault=None,
    )
    adapter = PropertyNetworkAdapter(property_provider_url)
    with pytest.raises(WorkerCrash):
        run_worker_once(
            phase3_repository,
            adapter,
            worker_id="worker-crash",
            now=NOW + timedelta(seconds=1),
            lease_for=timedelta(milliseconds=10),
            crash_at="before_provider_call",
        )
    reconciled = run_worker_once(
        phase3_repository,
        adapter,
        worker_id="worker-restart",
        now=NOW + timedelta(seconds=2),
    )
    retried = run_worker_once(
        phase3_repository,
        adapter,
        worker_id="worker-restart",
        now=NOW + timedelta(seconds=3),
    )
    view = phase3_repository.transaction_view("crash-before", "crash-before:transaction")

    assert reconciled.status == "retry_scheduled"
    assert reconciled.certainty == "absent"
    assert retried.status == "confirmed"
    assert [effect["certainty"] for effect in view["effects"]] == ["absent", "confirmed"]


def test_timeout_before_effect_reconciles_absent_then_retries_same_key(
    phase3_repository: DurableExecutionRepository,
    property_provider_url: str,
) -> None:
    import httpx

    httpx.post(f"{property_provider_url}/reset", timeout=2).raise_for_status()
    prepare_phase3_transaction(
        phase3_repository,
        workspace_id="timeout-before",
        transaction_id="timeout-before:transaction",
        fault="timeout_before_effect",
    )
    adapter = PropertyNetworkAdapter(property_provider_url)
    run_worker_once(
        phase3_repository,
        adapter,
        worker_id="worker-timeout-before",
        now=NOW + timedelta(seconds=1),
    )
    absent = run_worker_once(
        phase3_repository,
        adapter,
        worker_id="worker-timeout-before",
        now=NOW + timedelta(seconds=2),
    )
    retried = run_worker_once(
        phase3_repository,
        adapter,
        worker_id="worker-timeout-before",
        now=NOW + timedelta(seconds=3),
    )
    view = phase3_repository.transaction_view("timeout-before", "timeout-before:transaction")
    dispatch_attempts = [
        attempt for attempt in view["attempts"] if attempt["action_id"] == "act_dispatch"
    ]

    assert absent.status == "retry_scheduled"
    assert absent.certainty == "absent"
    assert retried.status == "confirmed"
    assert len(dispatch_attempts) == 2
    assert dispatch_attempts[0]["idempotency_key"] == dispatch_attempts[1]["idempotency_key"]


def test_crash_after_local_commit_does_not_repeat_confirmed_action(
    phase3_repository: DurableExecutionRepository,
    property_provider_url: str,
) -> None:
    import httpx

    httpx.post(f"{property_provider_url}/reset", timeout=2).raise_for_status()
    prepare_phase3_transaction(
        phase3_repository,
        workspace_id="crash-after-commit",
        transaction_id="crash-after-commit:transaction",
        fault=None,
    )
    adapter = PropertyNetworkAdapter(property_provider_url)
    with pytest.raises(WorkerCrash):
        run_worker_once(
            phase3_repository,
            adapter,
            worker_id="worker-local-commit",
            now=NOW + timedelta(seconds=1),
            crash_at="after_local_commit",
        )
    resumed = run_worker_once(
        phase3_repository,
        adapter,
        worker_id="worker-local-restart",
        now=NOW + timedelta(seconds=2),
    )
    view = phase3_repository.transaction_view(
        "crash-after-commit", "crash-after-commit:transaction"
    )
    work_order_attempts = [
        attempt for attempt in view["attempts"] if attempt["action_id"] == "act_work_order"
    ]

    assert resumed.status == "confirmed"
    assert len(work_order_attempts) == 1
    assert view["state"] == "VERIFYING"


def test_commit_rechecks_provider_preconditions_before_write(
    phase3_repository: DurableExecutionRepository,
    property_provider_url: str,
) -> None:
    import httpx

    httpx.post(f"{property_provider_url}/reset", timeout=2).raise_for_status()
    prepare_phase3_transaction(
        phase3_repository,
        workspace_id="precondition-race",
        transaction_id="precondition-race:transaction",
        fault=None,
    )
    httpx.delete(f"{property_provider_url}/work-orders/WO-41", timeout=2).raise_for_status()
    result = run_worker_once(
        phase3_repository,
        PropertyNetworkAdapter(property_provider_url),
        worker_id="worker-precondition",
        now=NOW + timedelta(seconds=1),
    )
    view = phase3_repository.transaction_view("precondition-race", "precondition-race:transaction")

    assert result.status == "manual_review"
    assert view["state"] == "MANUAL_REVIEW"
    assert view["effects"] == []


def test_absent_reconciliation_stops_at_bounded_retry_limit(
    phase3_repository: DurableExecutionRepository,
    property_provider_url: str,
) -> None:
    import httpx

    httpx.post(f"{property_provider_url}/reset", timeout=2).raise_for_status()
    prepare_phase3_transaction(
        phase3_repository,
        workspace_id="bounded-absent",
        transaction_id="bounded-absent:transaction",
        fault="timeout_before_effect_always",
    )
    adapter = PropertyNetworkAdapter(property_provider_url)
    root = run_worker_once(
        phase3_repository,
        adapter,
        worker_id="worker-bounded",
        now=NOW + timedelta(seconds=1),
    )
    results = [
        run_worker_once(
            phase3_repository,
            adapter,
            worker_id="worker-bounded",
            now=NOW + timedelta(seconds=offset),
        )
        for offset in (2, 3, 4)
    ]
    view = phase3_repository.transaction_view("bounded-absent", "bounded-absent:transaction")
    dispatch_attempts = [
        attempt for attempt in view["attempts"] if attempt["action_id"] == "act_dispatch"
    ]

    assert root.status == "confirmed"
    assert [result.status for result in results] == [
        "retry_scheduled",
        "retry_scheduled",
        "manual_review",
    ]
    assert len(dispatch_attempts) == 3
    assert view["state"] == "MANUAL_REVIEW"


def test_expired_lease_fences_stale_worker_completion(
    phase3_repository: DurableExecutionRepository,
) -> None:
    prepare_phase3_transaction(
        phase3_repository,
        workspace_id="lease-fence",
        transaction_id="lease-fence:transaction",
        fault=None,
    )
    stale = phase3_repository.lease_next(
        worker_id="worker-stale",
        now=NOW + timedelta(seconds=1),
        lease_for=timedelta(milliseconds=10),
    )
    replacement = phase3_repository.lease_next(
        worker_id="worker-replacement",
        now=NOW + timedelta(seconds=2),
        lease_for=timedelta(seconds=30),
    )
    assert stale is not None
    assert replacement is not None
    assert replacement.mode == "reconcile"

    with pytest.raises(PersistenceConflict, match="lease is stale"):
        phase3_repository.record_confirmed(
            stale,
            ProviderEffect(
                external_id="must-not-commit",
                effect_type="stale-worker-effect",
                observed_version=None,
                data={},
            ),
            now=NOW + timedelta(seconds=3),
        )


def test_fresh_repository_instance_resumes_durable_in_flight_attempt(
    phase3_repository: DurableExecutionRepository,
    phase3_engine: Engine,
    property_provider_url: str,
) -> None:
    import httpx

    httpx.post(f"{property_provider_url}/reset", timeout=2).raise_for_status()
    prepare_phase3_transaction(
        phase3_repository,
        workspace_id="fresh-repository-restart",
        transaction_id="fresh-repository-restart:transaction",
        fault=None,
    )
    adapter = PropertyNetworkAdapter(property_provider_url)
    root = run_worker_once(
        phase3_repository,
        adapter,
        worker_id="worker-old-process",
        now=NOW + timedelta(seconds=1),
    )
    with pytest.raises(WorkerCrash):
        run_worker_once(
            phase3_repository,
            adapter,
            worker_id="worker-old-process",
            now=NOW + timedelta(seconds=2),
            lease_for=timedelta(milliseconds=10),
            crash_at="after_provider_call",
        )

    restarted_repository = DurableExecutionRepository(build_session_factory(phase3_engine))
    resumed = run_worker_once(
        restarted_repository,
        adapter,
        worker_id="worker-new-process",
        now=NOW + timedelta(seconds=3),
    )
    view = restarted_repository.transaction_view(
        "fresh-repository-restart", "fresh-repository-restart:transaction"
    )
    provider_state = httpx.get(f"{property_provider_url}/state", timeout=2).json()

    assert root.status == "confirmed"
    assert resumed.status == "reconciled"
    assert len(provider_state["dispatches"]) == 1
    assert view["state"] == "VERIFYING"


def test_confirmed_key_collision_contains_loser_without_breaking_worker_processing(
    phase3_repository: DurableExecutionRepository,
    property_provider_url: str,
) -> None:
    import httpx

    httpx.post(f"{property_provider_url}/reset", timeout=2).raise_for_status()
    workspace = "confirmed-collision"
    transaction_ids = ("confirmed-collision:first", "confirmed-collision:second")
    for transaction_id in transaction_ids:
        prepare_phase3_transaction(
            phase3_repository,
            workspace_id=workspace,
            transaction_id=transaction_id,
            fault=None,
        )
    adapter = PropertyNetworkAdapter(property_provider_url)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(
            pool.map(
                lambda worker_id: run_worker_once(
                    phase3_repository,
                    adapter,
                    worker_id=worker_id,
                    now=NOW + timedelta(seconds=1),
                ),
                ("collision-worker-1", "collision-worker-2"),
            )
        )

    views = [
        phase3_repository.transaction_view(workspace, transaction_id)
        for transaction_id in transaction_ids
    ]
    assert sorted(result.status for result in results) == ["confirmed", "manual_review"]
    assert sorted(effect["certainty"] for view in views for effect in view["effects"]) == [
        "confirmed",
        "probable",
    ]
    assert sum(view["state"] == "MANUAL_REVIEW" for view in views) == 1
    manual = next(view for view in views if view["state"] == "MANUAL_REVIEW")
    assert manual["attempts"][0]["error_class"] == "ConfirmedEffectCollision"
    assert any(
        event["event_type"] == "CONFIRMED_EFFECT_COLLISION"
        for event in phase3_repository.timeline(workspace, str(manual["transaction_id"]))
    )


def test_unsupported_durable_action_type_fails_loudly() -> None:
    plan = deserialize_plan(build_faulty_plan_json(), transaction_id="unsupported-create")
    create_action = next(
        action for action in plan.actions if action.semantic_type == "property.work_order.create"
    )

    with pytest.raises(ValueError, match="unsupported durable property action"):
        PropertyNetworkAdapter("http://127.0.0.1:1").preconditions_hold(create_action)
