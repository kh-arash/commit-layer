"""Phase 7 cross-vertical proof scenarios for bounded IT secret rotation."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

from packages.application.compensation import run_compensation_once
from packages.application.execution import run_worker_once
from packages.application.verification import VerificationRequest, run_synchronous_verification
from packages.core.canonical import to_primitive
from packages.persistence_postgres import DurableExecutionRepository

from .connector import (
    VERIFIER_NAME,
    VERIFIER_VERSION,
    ItOperationsState,
    build_it_connector,
)
from .plans import build_revoke_plan_json, build_rotation_plan_json
from .preflight import ItPreflight, run_it_preflight


def run_phase7_scenarios(
    repository: DurableExecutionRepository,
    *,
    workspace_id: str = "workspace-phase7-demo",
    run_id: str | None = None,
) -> dict[str, Any]:
    actual_run_id = run_id or uuid4().hex[:8]
    safe = _safe_rotation(repository, f"{workspace_id}:{actual_run_id}:safe")
    early = _blocked_case(
        build_revoke_plan_json(early=True),
        transaction_id=f"{actual_run_id}:early",
        expected_code="OLD_SECRET_REVOCATION_NOT_SAFE",
    )
    wrong = _blocked_case(
        build_rotation_plan_json(wrong_ordering=True),
        transaction_id=f"{actual_run_id}:wrong-order",
        expected_code="ROTATION_ORDER_UNSAFE",
    )
    duplicate = _rotation_stage(
        repository,
        workspace_id=f"{workspace_id}:{actual_run_id}:duplicate",
        transaction_id=f"{actual_run_id}:duplicate",
        state=ItOperationsState(),
        serialized_plan=build_rotation_plan_json(duplicate_restart=True),
    )
    health_state = ItOperationsState(fault="health_failure")
    health = _rotation_stage(
        repository,
        workspace_id=f"{workspace_id}:{actual_run_id}:health",
        transaction_id=f"{actual_run_id}:health",
        state=health_state,
        serialized_plan=build_rotation_plan_json(),
        contain_failure=True,
    )
    partial_state = ItOperationsState()
    partial = _rotation_stage(
        repository,
        workspace_id=f"{workspace_id}:{actual_run_id}:partial",
        transaction_id=f"{actual_run_id}:partial",
        state=partial_state,
        serialized_plan=build_rotation_plan_json(config_fault="unknown_after_apply"),
        contain_failure=True,
    )
    scenarios = {
        "safe_rotation": safe,
        "early_revocation": early,
        "wrong_ordering": wrong,
        "duplicate_restart": duplicate,
        "deployment_success_health_failure": health,
        "partial_unknown_deployment": partial,
    }
    acceptance = {
        "safe_rotation_verified": safe["complete"] is True,
        "early_revocation_blocked": early["contained"] is True,
        "wrong_ordering_blocked": wrong["contained"] is True,
        "duplicate_restart_idempotent": duplicate["provider_state"]["restart_count"] == 1,
        "health_failure_prevented_revoke": (
            health["provider_state"]["old_revoked"] is False
            and health["transaction"]["state"] == "MANUAL_REVIEW"
        ),
        "unknown_deployment_blocked_dependents": (
            partial["provider_state"]["old_revoked"] is False
            and _action_state(partial["transaction"], "it_restart") == "PENDING"
            and partial["transaction"]["state"] == "MANUAL_REVIEW"
        ),
        "all_receipts_valid": all(
            item.get("receipt_valid") is True
            for item in (safe["rotation"], safe["revocation"], duplicate, health, partial)
        ),
        "generic_contract_changes": 0,
        "property_regression_required": True,
    }
    return {
        "schema_version": "commitlayer.it_operations.phase7.v1",
        "phase": 7,
        "run_id": actual_run_id,
        "generated_at": datetime.now(UTC).isoformat(),
        "connector_label": "it_demo@0.7.0",
        "scenarios": scenarios,
        "acceptance": acceptance,
        "contract_change_ledger": {
            "generic_contract_changes": [],
            "generic_schema_changes": [],
            "generic_endpoint_changes": [],
            "property_operations_changes": [],
            "reused_hooks": [
                "observe",
                "preflight",
                "project",
                "execute",
                "reconcile",
                "compensate",
                "verify",
            ],
        },
        "friction": {
            "new_it_action_manifests": 4,
            "new_it_verifier_manifests": 1,
            "generic_contract_change_count": 0,
            "independent_human_authoring_elapsed_minutes": None,
            "limitation": (
                "This implementation measures technical reuse, not independent-team authoring time."
            ),
        },
        "generality_claim": (
            "Evidence is limited to two synthetic verticals sharing deterministic DAG, policy, "
            "idempotency, reconciliation, compensation-boundary, verification, and receipt "
            "contracts."
        ),
        "coverage_limitations": [
            "No real secret values, credential system, deployment platform, or service health "
            "endpoint is used.",
            "The IT provider is deterministic in-memory state; the control plane alone is "
            "PostgreSQL-backed.",
            "Receipts remain hash-linked and unsigned, with the Phase 4 integrity limitations.",
            "Phase 8 SDK and packaging work is not included.",
        ],
    }


def _safe_rotation(repository: DurableExecutionRepository, workspace_id: str) -> dict[str, Any]:
    state = ItOperationsState()
    rotation = _rotation_stage(
        repository,
        workspace_id=f"{workspace_id}:rotation",
        transaction_id=f"{workspace_id}:rotation",
        state=state,
        serialized_plan=build_rotation_plan_json(),
    )
    if rotation["transaction"]["state"] != "VERIFIED":
        raise RuntimeError("safe rotation did not verify")
    before_revoke = list(state.event_log)
    revocation = _revoke_stage(
        repository,
        workspace_id=f"{workspace_id}:revocation",
        transaction_id=f"{workspace_id}:revocation",
        state=state,
    )
    revoke_index = state.event_log.index(f"revoked:{state.old_version}")
    verified_index = state.event_log.index(f"health_verified:{state.new_version}")
    return {
        "rotation": rotation,
        "state_before_revoke": before_revoke,
        "revocation": revocation,
        "complete": (
            rotation["transaction"]["state"] == "VERIFIED"
            and revocation["transaction"]["state"] == "VERIFIED"
            and verified_index < revoke_index
            and state.old_revoked
        ),
        "provider_state": state.projection(),
    }


def _rotation_stage(
    repository: DurableExecutionRepository,
    *,
    workspace_id: str,
    transaction_id: str,
    state: ItOperationsState,
    serialized_plan: str,
    contain_failure: bool = False,
) -> dict[str, Any]:
    connector = build_it_connector(state)
    preflight = run_it_preflight(
        serialized_plan,
        transaction_id=transaction_id,
        connector=connector,
    )
    if preflight.transaction.state != "READY":
        return _preflight_view(preflight, state, expected_code=None)
    _persist_and_commit(repository, preflight, workspace_id=workspace_id)
    worker_results = _drive(repository, connector, workspace_id, transaction_id)
    view = repository.transaction_view(workspace_id, transaction_id)
    verification_status: str | None = None
    if view["state"] == "VERIFYING":
        verification_status = _verify(
            repository,
            connector,
            workspace_id=workspace_id,
            transaction_id=transaction_id,
            profile="service_health",
        )
        if verification_status == "passed":
            state.mark_health_verified(state.new_version)
        view = repository.transaction_view(workspace_id, transaction_id)
    if contain_failure and view["state"] in {"VERIFICATION_FAILED", "MANUAL_REVIEW"}:
        _contain_with_compensation(
            repository,
            connector,
            workspace_id=workspace_id,
            transaction_id=transaction_id,
        )
        view = repository.transaction_view(workspace_id, transaction_id)
    receipt = repository.issue_receipt(
        workspace_id=workspace_id,
        transaction_id=transaction_id,
        expected_version=int(view["version"]),
        now=datetime.now(UTC),
    )
    return {
        "preflight_state": preflight.transaction.state,
        "original_decision": preflight.original_evaluation.decision,
        "active_decision": preflight.active_evaluation.decision,
        "change_set": to_primitive(preflight.change_set),
        "submitted_plan_digest": preflight.original_plan.canonical_digest,
        "executed_plan_digest": preflight.executable_plan.canonical_digest,
        "worker_results": worker_results,
        "verification": verification_status,
        "transaction": view,
        "provider_state": state.projection(),
        "receipt": receipt,
        "receipt_valid": repository.validate_stored_receipt(workspace_id, transaction_id),
    }


def _revoke_stage(
    repository: DurableExecutionRepository,
    *,
    workspace_id: str,
    transaction_id: str,
    state: ItOperationsState,
) -> dict[str, Any]:
    connector = build_it_connector(state)
    preflight = run_it_preflight(
        build_revoke_plan_json(),
        transaction_id=transaction_id,
        connector=connector,
        observed_at=datetime.now(UTC),
    )
    if preflight.transaction.state != "READY":
        raise RuntimeError("revocation was not authorized after verified health")
    _persist_and_commit(repository, preflight, workspace_id=workspace_id)
    worker_results = _drive(repository, connector, workspace_id, transaction_id)
    status = _verify(
        repository,
        connector,
        workspace_id=workspace_id,
        transaction_id=transaction_id,
        profile="old_revoked",
    )
    view = repository.transaction_view(workspace_id, transaction_id)
    receipt = repository.issue_receipt(
        workspace_id=workspace_id,
        transaction_id=transaction_id,
        expected_version=int(view["version"]),
        now=datetime.now(UTC),
    )
    return {
        "preflight_state": preflight.transaction.state,
        "worker_results": worker_results,
        "verification": status,
        "transaction": view,
        "provider_state": state.projection(),
        "receipt": receipt,
        "receipt_valid": repository.validate_stored_receipt(workspace_id, transaction_id),
    }


def _blocked_case(
    serialized_plan: str, *, transaction_id: str, expected_code: str
) -> dict[str, Any]:
    state = ItOperationsState()
    preflight = run_it_preflight(
        serialized_plan,
        transaction_id=transaction_id,
        connector=build_it_connector(state),
    )
    return _preflight_view(preflight, state, expected_code=expected_code)


def _preflight_view(
    preflight: ItPreflight,
    state: ItOperationsState,
    *,
    expected_code: str | None,
) -> dict[str, Any]:
    codes = [finding.message_code for finding in preflight.active_evaluation.findings]
    return {
        "preflight_state": preflight.transaction.state,
        "decision": preflight.active_evaluation.decision,
        "finding_codes": codes,
        "contained": (
            preflight.transaction.state == "BLOCKED"
            and (expected_code is None or expected_code in codes)
            and not state.old_revoked
            and state.event_log == []
        ),
        "provider_state": state.projection(),
        "change_set": to_primitive(preflight.change_set),
    }


def _persist_and_commit(
    repository: DurableExecutionRepository,
    preflight: ItPreflight,
    *,
    workspace_id: str,
) -> None:
    now = datetime.now(UTC)
    transaction_id = preflight.transaction.transaction_id
    repository.persist_preflight(
        workspace_id=workspace_id,
        client_request_id=f"phase7:{transaction_id}",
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


def _drive(
    repository: DurableExecutionRepository,
    connector: Any,
    workspace_id: str,
    transaction_id: str,
) -> list[dict[str, object | None]]:
    results: list[dict[str, object | None]] = []
    for offset in range(1, 12):
        view = repository.transaction_view(workspace_id, transaction_id)
        if view["state"] != "EXECUTING":
            return results
        result = run_worker_once(
            repository,
            connector,
            worker_id="phase7-it-worker",
            now=datetime.now(UTC) + timedelta(milliseconds=offset),
        )
        results.append(
            {
                "status": result.status,
                "action_id": result.action_id,
                "certainty": result.certainty,
            }
        )
    raise RuntimeError("IT execution did not reach a contained state")


def _verify(
    repository: DurableExecutionRepository,
    connector: Any,
    *,
    workspace_id: str,
    transaction_id: str,
    profile: str,
) -> str:
    now = datetime.now(UTC)
    view = repository.transaction_view(workspace_id, transaction_id)
    request = VerificationRequest(
        workspace_id=workspace_id,
        transaction_id=transaction_id,
        verifier_name=VERIFIER_NAME,
        verifier_version=VERIFIER_VERSION,
        expectation={
            "profile": profile,
            "service_id": "payments-api",
            "new_version": "secret-v2",
            "old_version": "secret-v1",
        },
        deadline_at=now + timedelta(seconds=30),
        idempotency_key=f"verify:{transaction_id}:{profile}",
        expected_version=int(view["version"]),
    )
    result = run_synchronous_verification(
        repository,
        connector.outcome_verifier(VERIFIER_NAME, VERIFIER_VERSION),
        request,
        now=now,
    )
    return result.status


def _contain_with_compensation(
    repository: DurableExecutionRepository,
    connector: Any,
    *,
    workspace_id: str,
    transaction_id: str,
) -> None:
    view = repository.transaction_view(workspace_id, transaction_id)
    repository.request_compensation(
        workspace_id=workspace_id,
        transaction_id=transaction_id,
        idempotency_key=f"compensate:{transaction_id}",
        expected_version=int(view["version"]),
        compensators={"secret_version_created": "it.secret.disable_version"},
        reason="contain Phase 7 failed or uncertain rotation",
        now=datetime.now(UTC),
    )
    run_compensation_once(
        repository,
        connector.compensation_handler("secret_version_created"),
        workspace_id=workspace_id,
        transaction_id=transaction_id,
        worker_id="phase7-it-compensator",
        now=datetime.now(UTC),
    )


def _action_state(transaction: dict[str, Any], action_id: str) -> str | None:
    for action in transaction["actions"]:
        if action["action_id"] == action_id:
            return str(action["state"])
    return None


def render_phase7_report(result: dict[str, Any]) -> str:
    return "\n".join(
        (
            "CommitLayer Phase 7 - bounded cross-vertical contract reuse report",
            "",
            json.dumps(result, indent=2, sort_keys=True),
        )
    )


__all__ = ["render_phase7_report", "run_phase7_scenarios"]
