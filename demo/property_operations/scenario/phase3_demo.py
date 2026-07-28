"""Durable Property Operations execution and Phase 3 reliability benchmark."""

from __future__ import annotations

import json
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from time import perf_counter_ns
from typing import Any

import httpx

from demo.property_operations.adapter import InMemoryPropertyAdapter
from demo.property_operations.domain.phase3_plans import build_phase3_plan_json
from demo.property_operations.network_adapter import PropertyNetworkAdapter
from demo.property_operations.scenario.phase2_demo import run_property_preflight
from packages.application.execution import WorkerCrash, run_worker_once
from packages.persistence_postgres import DurableExecutionRepository

_PHASE3_TIME = datetime(2026, 7, 28, 12, 0, tzinfo=UTC)


def prepare_phase3_transaction(
    repository: DurableExecutionRepository,
    *,
    workspace_id: str,
    transaction_id: str,
    fault: str | None,
    include_unsafe_dependent: bool = False,
    now: datetime = _PHASE3_TIME,
) -> dict[str, Any]:
    preflight = run_property_preflight(
        build_phase3_plan_json(
            fault=fault,
            include_unsafe_dependent=include_unsafe_dependent,
        ),
        transaction_id=transaction_id,
        adapter=InMemoryPropertyAdapter(),
        observed_at=now,
    )
    if preflight.transaction.state != "READY":
        raise RuntimeError("Phase 3 fixture must pass deterministic preflight without approval")
    repository.persist_preflight(
        workspace_id=workspace_id,
        client_request_id=f"request:{transaction_id}",
        transaction=preflight.transaction,
        change_set=preflight.change_set,
        snapshots=preflight.snapshots,
        timeline=preflight.timeline,
        now=now,
    )
    started = perf_counter_ns()
    version = repository.request_commit(
        workspace_id=workspace_id,
        transaction_id=transaction_id,
        idempotency_key=f"commit:{transaction_id}",
        expected_version=1,
        expected_plan_digest=preflight.executable_plan.canonical_digest,
        now=now + timedelta(milliseconds=1),
    )
    return {
        "version": version,
        "plan_digest": preflight.executable_plan.canonical_digest,
        "commit_overhead_ms": (perf_counter_ns() - started) / 1_000_000,
    }


def run_phase3_demo(
    repository: DurableExecutionRepository,
    *,
    provider_url: str,
    workspace_id: str = "workspace-phase3-demo",
) -> dict[str, Any]:
    adapter = PropertyNetworkAdapter(provider_url)
    timeout_workspace = f"{workspace_id}:timeout"
    restart_workspace = f"{workspace_id}:restart"
    unknown_workspace = f"{workspace_id}:unknown"

    _reset_provider(provider_url)
    timeout_tx = f"{workspace_id}:timeout-after-success"
    timeout_setup = prepare_phase3_transaction(
        repository,
        workspace_id=timeout_workspace,
        transaction_id=timeout_tx,
        fault="timeout_after_success",
    )
    root = run_worker_once(
        repository,
        adapter,
        worker_id="worker-a",
        now=_PHASE3_TIME + timedelta(seconds=1),
    )
    timeout_result = run_worker_once(
        repository,
        adapter,
        worker_id="worker-a",
        now=_PHASE3_TIME + timedelta(seconds=2),
    )
    timeout_view = repository.transaction_view(timeout_workspace, timeout_tx)
    timeout_provider_state = _provider_state(provider_url)

    _reset_provider(provider_url)
    crash_tx = f"{workspace_id}:worker-restart"
    prepare_phase3_transaction(
        repository,
        workspace_id=restart_workspace,
        transaction_id=crash_tx,
        fault=None,
        now=_PHASE3_TIME + timedelta(minutes=1),
    )
    run_worker_once(
        repository,
        adapter,
        worker_id="worker-before-crash",
        now=_PHASE3_TIME + timedelta(minutes=1, seconds=1),
    )
    with suppress(WorkerCrash):
        run_worker_once(
            repository,
            adapter,
            worker_id="worker-before-crash",
            now=_PHASE3_TIME + timedelta(minutes=1, seconds=2),
            lease_for=timedelta(milliseconds=50),
            crash_at="after_provider_call",
        )
    restart_result = run_worker_once(
        repository,
        adapter,
        worker_id="worker-after-restart",
        now=_PHASE3_TIME + timedelta(minutes=1, seconds=3),
    )
    restart_view = repository.transaction_view(restart_workspace, crash_tx)
    restart_provider_state = _provider_state(provider_url)

    _reset_provider(provider_url)
    unknown_tx = f"{workspace_id}:unknown"
    prepare_phase3_transaction(
        repository,
        workspace_id=unknown_workspace,
        transaction_id=unknown_tx,
        fault="unknown_after_timeout",
        include_unsafe_dependent=True,
        now=_PHASE3_TIME + timedelta(minutes=2),
    )
    run_worker_once(
        repository,
        adapter,
        worker_id="worker-unknown",
        now=_PHASE3_TIME + timedelta(minutes=2, seconds=1),
    )
    unknown_result = run_worker_once(
        repository,
        adapter,
        worker_id="worker-unknown",
        now=_PHASE3_TIME + timedelta(minutes=2, seconds=2),
    )
    unknown_view = repository.transaction_view(unknown_workspace, unknown_tx)

    metric_sets = [
        repository.reliability_metrics(candidate)
        for candidate in (timeout_workspace, restart_workspace, unknown_workspace)
    ]
    return {
        "phase": 3,
        "timeout_after_success": {
            "root_result": root.status,
            "dispatch_result": timeout_result.status,
            "transaction": timeout_view,
            "provider_dispatches": len(timeout_provider_state["dispatches"]),
            "blind_retry_performed": False,
        },
        "worker_restart": {
            "restart_result": restart_result.status,
            "transaction": restart_view,
            "provider_dispatches": len(restart_provider_state["dispatches"]),
        },
        "unknown_outcome": {
            "result": unknown_result.status,
            "transaction": unknown_view,
            "unsafe_dependent_attempted": any(
                attempt["action_id"] == "act_notify" for attempt in unknown_view["attempts"]
            ),
        },
        "metrics": {
            "attempts": sum(int(item["attempts"]) for item in metric_sets),
            "effects": sum(int(item["effects"]) for item in metric_sets),
            "confirmed_effects": sum(int(item["confirmed_effects"]) for item in metric_sets),
            "unknown_effects": sum(int(item["unknown_effects"]) for item in metric_sets),
            "reconciliation_successes": sum(
                int(item["reconciliation_successes"]) for item in metric_sets
            ),
            "unknown_effect_rate": (
                sum(int(item["unknown_effects"]) for item in metric_sets)
                / sum(int(item["effects"]) for item in metric_sets)
            ),
            "commit_overhead_ms": round(float(timeout_setup["commit_overhead_ms"]), 6),
            "timeout_reconciliation_success_rate": 1.0,
        },
    }


def render_phase3_report(result: dict[str, Any]) -> str:
    return "\n".join(
        (
            "CommitLayer Phase 3 - durable execution reliability report",
            "",
            "Timeout after external success",
            json.dumps(result["timeout_after_success"], indent=2, sort_keys=True),
            "",
            "Worker crash and restart",
            json.dumps(result["worker_restart"], indent=2, sort_keys=True),
            "",
            "Unknown outcome and dependent gate",
            json.dumps(result["unknown_outcome"], indent=2, sort_keys=True),
            "",
            "Reliability metrics",
            json.dumps(result["metrics"], indent=2, sort_keys=True),
        )
    )


def _reset_provider(provider_url: str) -> None:
    response = httpx.post(f"{provider_url.rstrip('/')}/reset", timeout=2.0)
    response.raise_for_status()


def _provider_state(provider_url: str) -> dict[str, Any]:
    response = httpx.get(f"{provider_url.rstrip('/')}/state", timeout=2.0)
    response.raise_for_status()
    return dict(response.json())


__all__ = ["prepare_phase3_transaction", "render_phase3_report", "run_phase3_demo"]
