"""Phase 4 partial-failure, verification, compensation, and receipt demo."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx

from demo.property_operations.adapter import InMemoryPropertyAdapter
from demo.property_operations.connector import build_property_connector
from demo.property_operations.domain.phase4_plans import build_phase4_plan_json
from demo.property_operations.scenario.phase2_demo import run_property_preflight
from packages.application.compensation import run_compensation_once
from packages.application.execution import run_worker_once
from packages.application.verification import (
    VerificationRequest,
    run_synchronous_verification,
)
from packages.persistence_postgres import DurableExecutionRepository

_PHASE4_TIME = datetime(2026, 7, 28, 14, 0, tzinfo=UTC)
_EXPECTATION: dict[str, object] = {
    "incident_key": "leak:P-104:4B",
    "outcome": "one active work order, active reservation, current tenant notified",
}


def prepare_phase4_transaction(
    repository: DurableExecutionRepository,
    *,
    workspace_id: str,
    transaction_id: str,
    notification_fault: str | None = None,
    cancellation_fault: str | None = None,
    omit_irreversible_gate: bool = False,
    provider_url: str | None = None,
    now: datetime = _PHASE4_TIME,
) -> dict[str, Any]:
    serialized_plan = build_phase4_plan_json(
        notification_fault=notification_fault,
        cancellation_fault=cancellation_fault,
        omit_irreversible_gate=omit_irreversible_gate,
    )
    if provider_url is None:
        preflight = run_property_preflight(
            serialized_plan,
            transaction_id=transaction_id,
            adapter=InMemoryPropertyAdapter(),
            observed_at=now,
        )
    else:
        connector = build_property_connector(provider_url)
        preflight = run_property_preflight(
            serialized_plan,
            transaction_id=transaction_id,
            adapter=connector,
            observed_at=now,
            preflight_hook=connector.preflight,
            projection_hook=connector.project,
        )
    if preflight.transaction.state != "READY":
        return {"state": preflight.transaction.state, "change_set": preflight.change_set}
    repository.persist_preflight(
        workspace_id=workspace_id,
        client_request_id=f"request:{transaction_id}",
        transaction=preflight.transaction,
        change_set=preflight.change_set,
        snapshots=preflight.snapshots,
        timeline=preflight.timeline,
        now=now,
    )
    repository.request_commit(
        workspace_id=workspace_id,
        transaction_id=transaction_id,
        idempotency_key=f"commit:{transaction_id}",
        expected_version=1,
        expected_plan_digest=preflight.executable_plan.canonical_digest,
        now=now + timedelta(milliseconds=1),
    )
    return repository.transaction_view(workspace_id, transaction_id)


def drive_execution(
    repository: DurableExecutionRepository,
    *,
    provider_url: str,
    workspace_id: str,
    transaction_id: str,
    now: datetime = _PHASE4_TIME,
) -> dict[str, Any]:
    adapter = build_property_connector(provider_url)
    for offset in range(1, 12):
        view = repository.transaction_view(workspace_id, transaction_id)
        if view["state"] != "EXECUTING":
            return view
        run_worker_once(
            repository,
            adapter,
            worker_id="phase4-worker",
            now=now + timedelta(seconds=offset),
        )
    raise RuntimeError("Phase 4 execution did not reach a contained state")


def verify_outcome(
    repository: DurableExecutionRepository,
    *,
    provider_url: str,
    workspace_id: str,
    transaction_id: str,
    mode: str = "normal",
) -> str:
    now = datetime.now(UTC)
    view = repository.transaction_view(workspace_id, transaction_id)
    request = VerificationRequest(
        workspace_id=workspace_id,
        transaction_id=transaction_id,
        verifier_name="property.outcome",
        verifier_version="0.4.0",
        expectation={**_EXPECTATION, "mode": mode},
        deadline_at=now + timedelta(seconds=30),
        idempotency_key=f"verify:{transaction_id}:{mode}",
        expected_version=int(view["version"]),
    )
    return run_synchronous_verification(
        repository,
        build_property_connector(provider_url).outcome_verifier("property.outcome", "0.4.0"),
        request,
        now=now,
    ).status


def compensate_transaction(
    repository: DurableExecutionRepository,
    *,
    provider_url: str,
    workspace_id: str,
    transaction_id: str,
) -> dict[str, Any]:
    view = repository.transaction_view(workspace_id, transaction_id)
    repository.request_compensation(
        workspace_id=workspace_id,
        transaction_id=transaction_id,
        idempotency_key=f"compensate:{transaction_id}",
        expected_version=int(view["version"]),
        compensators={"vendor_reserved": "property.reservation.cancel"},
        reason="contain Phase 4 partial failure",
        now=datetime.now(UTC),
    )
    handler = build_property_connector(provider_url).compensation_handler("vendor_reserved")
    for _ in range(10):
        result = run_compensation_once(
            repository,
            handler,
            workspace_id=workspace_id,
            transaction_id=transaction_id,
            worker_id="phase4-compensator",
            now=datetime.now(UTC),
        )
        if result.status in {"compensated", "manual_review", "idle"}:
            break
    return repository.transaction_view(workspace_id, transaction_id)


def finalize_receipt(
    repository: DurableExecutionRepository, *, workspace_id: str, transaction_id: str
) -> dict[str, Any]:
    view = repository.transaction_view(workspace_id, transaction_id)
    return repository.issue_receipt(
        workspace_id=workspace_id,
        transaction_id=transaction_id,
        expected_version=int(view["version"]),
        now=datetime.now(UTC),
    )


def run_phase4_demo(
    repository: DurableExecutionRepository,
    *,
    provider_url: str,
    workspace_id: str = "workspace-phase4-demo",
) -> dict[str, Any]:
    verified_workspace = f"{workspace_id}:verified"
    compensated_workspace = f"{workspace_id}:compensated"
    residual_workspace = f"{workspace_id}:residual"

    _reset_provider(provider_url)
    verified_tx = f"{workspace_id}:verified"
    prepare_phase4_transaction(
        repository,
        workspace_id=verified_workspace,
        transaction_id=verified_tx,
        provider_url=provider_url,
    )
    verified_execution = drive_execution(
        repository,
        provider_url=provider_url,
        workspace_id=verified_workspace,
        transaction_id=verified_tx,
    )
    verified_status = verify_outcome(
        repository,
        provider_url=provider_url,
        workspace_id=verified_workspace,
        transaction_id=verified_tx,
    )
    verified_receipt = finalize_receipt(
        repository, workspace_id=verified_workspace, transaction_id=verified_tx
    )

    _reset_provider(provider_url)
    compensated_tx = f"{workspace_id}:compensated"
    prepare_phase4_transaction(
        repository,
        workspace_id=compensated_workspace,
        transaction_id=compensated_tx,
        notification_fault="fail_before_effect",
        provider_url=provider_url,
    )
    before_failure = drive_execution(
        repository,
        provider_url=provider_url,
        workspace_id=compensated_workspace,
        transaction_id=compensated_tx,
    )
    compensated = compensate_transaction(
        repository,
        provider_url=provider_url,
        workspace_id=compensated_workspace,
        transaction_id=compensated_tx,
    )
    compensated_receipt = finalize_receipt(
        repository, workspace_id=compensated_workspace, transaction_id=compensated_tx
    )

    _reset_provider(provider_url)
    residual_tx = f"{workspace_id}:residual"
    prepare_phase4_transaction(
        repository,
        workspace_id=residual_workspace,
        transaction_id=residual_tx,
        notification_fault="wrong_recipient_after_success",
        provider_url=provider_url,
    )
    drive_execution(
        repository,
        provider_url=provider_url,
        workspace_id=residual_workspace,
        transaction_id=residual_tx,
    )
    residual_verification = verify_outcome(
        repository,
        provider_url=provider_url,
        workspace_id=residual_workspace,
        transaction_id=residual_tx,
    )
    residual = compensate_transaction(
        repository,
        provider_url=provider_url,
        workspace_id=residual_workspace,
        transaction_id=residual_tx,
    )
    residual_receipt = finalize_receipt(
        repository, workspace_id=residual_workspace, transaction_id=residual_tx
    )

    metric_sets = [
        repository.phase4_metrics(candidate)
        for candidate in (verified_workspace, compensated_workspace, residual_workspace)
    ]
    total_compensations = sum(int(item["compensations"]) for item in metric_sets)
    successful_compensations = sum(int(item["successful_compensations"]) for item in metric_sets)
    total_verifications = sum(int(item["verifications"]) for item in metric_sets)
    failed_verifications = sum(int(item["failed_verifications"]) for item in metric_sets)
    return {
        "phase": 4,
        "verified": {
            "execution_state": verified_execution["state"],
            "verification": verified_status,
            "transaction": repository.transaction_view(verified_workspace, verified_tx),
            "receipt": verified_receipt,
            "receipt_valid": repository.validate_stored_receipt(verified_workspace, verified_tx),
        },
        "compensated_before_irreversible": {
            "failure_state": before_failure["state"],
            "transaction": compensated,
            "receipt": compensated_receipt,
            "receipt_valid": repository.validate_stored_receipt(
                compensated_workspace, compensated_tx
            ),
        },
        "residual_after_irreversible": {
            "verification": residual_verification,
            "transaction": residual,
            "receipt": residual_receipt,
            "receipt_valid": repository.validate_stored_receipt(residual_workspace, residual_tx),
        },
        "metrics": {
            "compensation_success_rate": (
                successful_compensations / total_compensations if total_compensations else 0.0
            ),
            "verification_failure_rate": (
                failed_verifications / total_verifications if total_verifications else 0.0
            ),
        },
    }


def render_phase4_report(result: dict[str, Any]) -> str:
    return "\n".join(
        (
            "CommitLayer Phase 4 - contained outcomes and unsigned receipt report",
            "",
            json.dumps(result, indent=2, sort_keys=True),
        )
    )


def _reset_provider(provider_url: str) -> None:
    response = httpx.post(f"{provider_url.rstrip('/')}/reset", timeout=2.0)
    response.raise_for_status()


__all__ = [
    "compensate_transaction",
    "drive_execution",
    "finalize_receipt",
    "prepare_phase4_transaction",
    "render_phase4_report",
    "run_phase4_demo",
    "verify_outcome",
]
