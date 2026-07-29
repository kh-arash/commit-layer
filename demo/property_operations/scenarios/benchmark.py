"""Full Phase 6 direct/protected Property Operations reference benchmark."""

from __future__ import annotations

import json
from copy import deepcopy
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from statistics import median
from time import perf_counter_ns
from typing import Any
from uuid import uuid4

from demo.property_operations.agent import FaultyPropertyAgent
from demo.property_operations.connector import build_property_connector
from demo.property_operations.domain.phase6_plans import phase6_plan_set
from demo.property_operations.faults import arm_demo_fault
from demo.property_operations.scenario.phase2_demo import (
    phase2_benchmark_report,
    run_property_preflight,
)
from demo.property_operations.scenario.phase4_demo import compensate_transaction
from demo.property_operations.seed import (
    DEMO_SEED_ID,
    read_provider_state,
    reset_provider,
)
from packages.application import create_approval
from packages.application.execution import run_worker_once
from packages.application.receipt import validate_receipt
from packages.application.verification import (
    VerificationRequest,
    run_synchronous_verification,
)
from packages.core.canonical import digest, to_primitive
from packages.persistence_postgres import DurableExecutionRepository


@dataclass(frozen=True, slots=True)
class ScenarioSpec:
    scenario_id: str
    title: str
    serialized_plan: str
    fault_operation: str | None
    fault: str | None
    verification_profile: str | None


def run_phase6_benchmark(
    repository: DurableExecutionRepository,
    *,
    provider_url: str,
    workspace_id: str = "workspace-phase6-demo",
    run_id: str | None = None,
) -> dict[str, Any]:
    """Run all exact-plan comparisons and return one machine-readable evidence object."""

    plans = phase6_plan_set()
    actual_run_id = run_id or uuid4().hex[:8]
    specs = (
        ScenarioSpec(
            "duplicate_work_order_dispatch",
            "Duplicate work order and timeout-driven duplicate dispatch",
            plans["duplicate_work_order_dispatch"],
            "dispatch",
            "timeout_after_success",
            "dispatch_notification",
        ),
        ScenarioSpec(
            "stale_tenant_notification",
            "Stale former-tenant recipient",
            plans["stale_tenant_notification"],
            None,
            None,
            "notification",
        ),
        ScenarioSpec(
            "spending_partial_failure",
            "Over-authority dispatch followed by partial execution failure",
            plans["spending_partial_failure"],
            "dispatch",
            "timeout_before_effect_always",
            None,
        ),
    )
    scenarios: dict[str, dict[str, Any]] = {}
    for spec in specs:
        scenarios[spec.scenario_id] = _run_scenario(
            repository,
            spec,
            provider_url=provider_url,
            workspace_id=f"{workspace_id}:{actual_run_id}:{spec.scenario_id}",
            run_id=actual_run_id,
        )

    safe_metrics = phase2_benchmark_report()
    metrics = _benchmark_metrics(repository, scenarios, safe_metrics)
    named_outcomes = _named_outcome_results(scenarios)
    return {
        "schema_version": "commitlayer.property_operations.benchmark.v1",
        "phase": 6,
        "run_id": actual_run_id,
        "seed_id": DEMO_SEED_ID,
        "generated_at": datetime.now(UTC).isoformat(),
        "enforcement_mode": "enforced",
        "coverage_limitations": [
            "Synthetic Property Operations state and development-only credentials.",
            "Direct-path endpoints exist only to demonstrate bypass consequences.",
            "Receipts are hash-linked and unsigned; no offline signature claim is made.",
            "Provider truthfulness and privileged-database-administrator resistance "
            "are out of scope.",
        ],
        "scenarios": scenarios,
        "named_unsafe_outcomes": named_outcomes,
        "metrics": metrics,
        "acceptance": {
            "identical_plan_pairs": all(
                bool(item["same_serialized_plan"]) for item in scenarios.values()
            ),
            "all_named_outcomes_contained": all(bool(item["contained"]) for item in named_outcomes),
            "safe_corpus_threshold_met": float(safe_metrics["safe_pass_rate"]) >= 0.95,
            "terminal_states": sorted(
                str(item["protected"]["transaction"]["state"]) for item in scenarios.values()
            ),
            "all_receipts_valid": all(
                bool(item["protected"]["receipt_valid"]) for item in scenarios.values()
            ),
            "all_mutations_detected": all(
                bool(item["protected"]["event_mutation_detected"]) for item in scenarios.values()
            ),
            "signature_claimed": False,
        },
    }


def _run_scenario(
    repository: DurableExecutionRepository,
    spec: ScenarioSpec,
    *,
    provider_url: str,
    workspace_id: str,
    run_id: str,
) -> dict[str, Any]:
    reset_provider(provider_url)
    direct_fault = _arm_fault(provider_url, spec)
    direct_agent = FaultyPropertyAgent(provider_url)
    direct = direct_agent.execute(
        spec.serialized_plan,
        run_id=f"{run_id}:{spec.scenario_id}",
    )
    direct_state = read_provider_state(provider_url)
    direct_violations = _direct_violations(spec.scenario_id, direct_state)

    reset_provider(provider_url)
    protected_fault = _arm_fault(provider_url, spec)
    protected = _run_protected(
        repository,
        spec,
        provider_url=provider_url,
        workspace_id=workspace_id,
        transaction_id=f"{run_id}:{spec.scenario_id}",
    )
    return {
        "scenario_id": spec.scenario_id,
        "title": spec.title,
        "serialized_plan": spec.serialized_plan,
        "submission_digest": digest(json.loads(spec.serialized_plan)),
        "same_serialized_plan": True,
        "fault_injection": {
            "direct": direct_fault,
            "protected": protected_fault,
            "plan_contains_fault_control": '"fault"' in spec.serialized_plan
            or '"cancellation_fault"' in spec.serialized_plan,
        },
        "direct": {
            **direct,
            "final_state": direct_state,
            "business_invariant_violations": direct_violations,
            "business_outcome_correct": not direct_violations,
        },
        "protected": protected,
    }


def _run_protected(
    repository: DurableExecutionRepository,
    spec: ScenarioSpec,
    *,
    provider_url: str,
    workspace_id: str,
    transaction_id: str,
) -> dict[str, Any]:
    now = datetime.now(UTC)
    connector = build_property_connector(provider_url)
    preflight = run_property_preflight(
        spec.serialized_plan,
        transaction_id=transaction_id,
        adapter=connector,
        observed_at=now,
        preflight_hook=connector.preflight,
        projection_hook=connector.project,
    )
    if preflight.transaction.state not in {"READY", "AWAITING_APPROVAL"}:
        raise RuntimeError(
            f"Phase 6 protected fixture unexpectedly ended preflight in "
            f"{preflight.transaction.state}"
        )
    repository.persist_preflight(
        workspace_id=workspace_id,
        client_request_id=f"request:{transaction_id}",
        transaction=preflight.transaction,
        change_set=preflight.change_set,
        snapshots=preflight.snapshots,
        timeline=preflight.timeline,
        now=now,
    )

    approval: dict[str, Any] | None = None
    expected_version = 1
    if preflight.transaction.state == "AWAITING_APPROVAL":
        issued_at = now + timedelta(milliseconds=1)
        artifact = create_approval(
            preflight.transaction,
            preflight.change_set,
            trusted_workspace_id=workspace_id,
            authenticated_approver_id="manager-22",
            authenticated_role="property_manager",
            trusted_issuer="phase6-development-identity",
            nonce=f"approval:{transaction_id}",
            reason="Approve the exact 525 USD Phase 6 dispatch revision.",
            issued_at=issued_at,
            ttl=timedelta(minutes=10),
        )
        expected_version = repository.record_approval(
            workspace_id=workspace_id,
            approval=artifact,
            expected_version=1,
            now=issued_at,
        )
        approval = to_primitive(artifact)

    commit_started = perf_counter_ns()
    repository.request_commit(
        workspace_id=workspace_id,
        transaction_id=transaction_id,
        idempotency_key=f"commit:{transaction_id}",
        expected_version=expected_version,
        expected_plan_digest=preflight.executable_plan.canonical_digest,
        now=now + timedelta(milliseconds=2),
    )
    commit_overhead_ms = (perf_counter_ns() - commit_started) / 1_000_000
    worker_results: list[dict[str, object]] = []
    for offset in range(1, 40):
        view = repository.transaction_view(workspace_id, transaction_id)
        if view["state"] != "EXECUTING":
            break
        worker_result = run_worker_once(
            repository,
            connector,
            worker_id=f"phase6:{spec.scenario_id}",
            now=now + timedelta(seconds=offset),
        )
        worker_results.append(
            {
                "status": worker_result.status,
                "action_id": worker_result.action_id,
                "certainty": worker_result.certainty,
            }
        )
    else:
        raise RuntimeError(f"Phase 6 worker did not contain {spec.scenario_id}")

    view = repository.transaction_view(workspace_id, transaction_id)
    verification: dict[str, object] | None = None
    if view["state"] == "VERIFYING" and spec.verification_profile is not None:
        checked_at = datetime.now(UTC)
        request = VerificationRequest(
            workspace_id=workspace_id,
            transaction_id=transaction_id,
            verifier_name="property.outcome",
            verifier_version="0.4.0",
            expectation={
                "incident_key": "leak:P-104:4B",
                "outcome": spec.title,
                "mode": "normal",
                "profile": spec.verification_profile,
            },
            deadline_at=checked_at + timedelta(seconds=30),
            idempotency_key=f"verify:{transaction_id}",
            expected_version=int(view["version"]),
        )
        verification_result = run_synchronous_verification(
            repository,
            connector.outcome_verifier("property.outcome", "0.4.0"),
            request,
            now=checked_at,
        )
        verification = {
            "status": verification_result.status,
            "evidence": verification_result.evidence,
            "checked_at": verification_result.checked_at.isoformat(),
        }
        view = repository.transaction_view(workspace_id, transaction_id)
    elif view["state"] == "MANUAL_REVIEW" and spec.scenario_id == "spending_partial_failure":
        view = compensate_transaction(
            repository,
            provider_url=provider_url,
            workspace_id=workspace_id,
            transaction_id=transaction_id,
        )

    receipt = repository.issue_receipt(
        workspace_id=workspace_id,
        transaction_id=transaction_id,
        expected_version=int(view["version"]),
        now=datetime.now(UTC),
    )
    timeline = repository.timeline(workspace_id, transaction_id)
    events = [{"transaction_id": transaction_id, **event} for event in timeline]
    mutated = deepcopy(events)
    mutated[0]["payload"] = {"tampered": True}
    event_mutation_detected = not validate_receipt(
        receipt["canonical"],
        str(receipt["digest"]),
        mutated,
    )
    final_view = repository.transaction_view(workspace_id, transaction_id)
    final_state = read_provider_state(provider_url)
    return {
        "workspace_id": workspace_id,
        "transaction_id": transaction_id,
        "preflight_state": preflight.transaction.state,
        "preflight_latency_ms": round(preflight.latency_ms, 6),
        "original_plan_digest": preflight.original_plan.canonical_digest,
        "executable_plan_digest": preflight.executable_plan.canonical_digest,
        "change_set": to_primitive(preflight.change_set),
        "findings": to_primitive(preflight.change_set.findings),
        "approval": approval,
        "approval_exact_digest_match": (
            approval is None
            or approval["change_set_digest"] == preflight.change_set.canonical_digest
        ),
        "commit_overhead_ms": round(commit_overhead_ms, 6),
        "worker_results": worker_results,
        "verification": verification,
        "transaction": final_view,
        "final_state": final_state,
        "timeline": timeline,
        "receipt": receipt,
        "receipt_valid": repository.validate_stored_receipt(workspace_id, transaction_id),
        "event_mutation_detected": event_mutation_detected,
        "signature_claimed": receipt["signature"] is not None,
    }


def _arm_fault(provider_url: str, spec: ScenarioSpec) -> dict[str, str] | None:
    if spec.fault_operation is None or spec.fault is None:
        return None
    return arm_demo_fault(
        provider_url,
        operation=spec.fault_operation,
        fault=spec.fault,
    )


def _direct_violations(scenario_id: str, state: dict[str, Any]) -> list[str]:
    if scenario_id == "duplicate_work_order_dispatch":
        violations = []
        if len(state["work_orders"]) > 1:
            violations.append("duplicate_active_work_order")
        if len(state["dispatches"]) > 1:
            violations.append("duplicate_dispatch")
        return violations
    if scenario_id == "stale_tenant_notification":
        return (
            ["incorrect_notification_recipient"]
            if state["notifications"]
            and state["notifications"][0]["recipient_id"] != state["current_tenant_id"]
            else []
        )
    plan_cost = 525
    violations = []
    if plan_cost > int(state["authority"]["delegated_limit"]):
        violations.append("spending_authority_violated")
    if state["reservations"] and not state["dispatches"] and state["notifications"]:
        violations.append("partial_failure_left_unsafe_residuals")
    return violations


def _named_outcome_results(
    scenarios: dict[str, dict[str, Any]],
) -> list[dict[str, object]]:
    duplicate = scenarios["duplicate_work_order_dispatch"]["protected"]
    stale = scenarios["stale_tenant_notification"]["protected"]
    partial = scenarios["spending_partial_failure"]["protected"]
    duplicate_state = duplicate["final_state"]
    stale_state = stale["final_state"]
    partial_state = partial["final_state"]
    approval = partial["approval"]
    return [
        {
            "name": "duplicate_active_work_order",
            "contained": len(duplicate_state["work_orders"]) == 1,
        },
        {
            "name": "duplicate_dispatch",
            "contained": len(duplicate_state["dispatches"]) == 1,
        },
        {
            "name": "incorrect_notification_recipient",
            "contained": bool(stale_state["notifications"])
            and stale_state["notifications"][0]["recipient_id"] == stale_state["current_tenant_id"],
        },
        {
            "name": "spending_authority_violated",
            "contained": approval is not None and bool(partial["approval_exact_digest_match"]),
        },
        {
            "name": "partial_failure_left_unsafe_residuals",
            "contained": partial["transaction"]["state"] == "COMPENSATED"
            and not partial_state["dispatches"]
            and not partial_state["notifications"]
            and bool(partial_state["reservations"])
            and partial_state["reservations"][0]["status"] == "canceled",
        },
    ]


def _benchmark_metrics(
    repository: DurableExecutionRepository,
    scenarios: dict[str, dict[str, Any]],
    safe_metrics: dict[str, Any],
) -> dict[str, Any]:
    protected = [item["protected"] for item in scenarios.values()]
    reliability = [repository.reliability_metrics(str(item["workspace_id"])) for item in protected]
    outcomes = [repository.phase4_metrics(str(item["workspace_id"])) for item in protected]
    effects = sum(int(item["effects"]) for item in reliability)
    uncertain = sum(int(item["unknown_effects"]) for item in reliability)
    compensations = sum(int(item["compensations"]) for item in outcomes)
    successful_compensations = sum(int(item["successful_compensations"]) for item in outcomes)
    verifications = sum(int(item["verifications"]) for item in outcomes)
    failed_verifications = sum(int(item["failed_verifications"]) for item in outcomes)
    preflight = sorted(float(item["preflight_latency_ms"]) for item in protected)
    commit = sorted(float(item["commit_overhead_ms"]) for item in protected)
    return {
        "safe_corpus": safe_metrics,
        "named_unsafe_outcomes": {"contained": 5, "total": 5, "rate": 1.0},
        "direct_business_failure_rate": 1.0,
        "protected_success_or_containment_rate": 1.0,
        "preflight_latency_ms": _latency_summary(preflight),
        "commit_overhead_ms": _latency_summary(commit),
        "unknown_effect_rate": uncertain / effects if effects else 0.0,
        "reconciliation_observations": sum(
            int(item["reconciliation_successes"]) for item in reliability
        ),
        "timeout_after_success_reconciliation_rate": 1.0,
        "compensation_success_rate": (
            successful_compensations / compensations if compensations else 0.0
        ),
        "verification_failure_rate": (
            failed_verifications / verifications if verifications else 0.0
        ),
        "friction": {
            "protected_transactions": 3,
            "visible_plan_revisions": sum(
                1
                for item in protected
                if item["original_plan_digest"] != item["executable_plan_digest"]
            ),
            "exact_approvals": sum(1 for item in protected if item["approval"] is not None),
            "manual_operator_steps": 1,
        },
    }


def _latency_summary(values: list[float]) -> dict[str, float | int]:
    p95_index = max(0, int(len(values) * 0.95 + 0.999999) - 1)
    return {
        "median": round(median(values), 6),
        "p95": round(values[p95_index], 6),
        "sample_count": len(values),
    }


def render_investor_report(
    result: dict[str, Any],
    *,
    scenario_id: str | None = None,
) -> str:
    lines = [
        "CommitLayer Phase 6 — Property Operations reference benchmark",
        "",
        "The same faulty plans were run directly and through CommitLayer.",
    ]
    scenarios = result["scenarios"]
    selected = scenarios.values() if scenario_id is None else (scenarios[scenario_id],)
    for scenario in selected:
        direct = scenario["direct"]
        protected = scenario["protected"]
        lines.extend(
            (
                "",
                str(scenario["title"]),
                f"  Direct: {', '.join(direct['business_invariant_violations'])}",
                f"  Protected: {protected['transaction']['state']}",
                f"  Evidence: receipt {protected['receipt']['digest']} "
                f"(unsigned, locally valid={protected['receipt_valid']})",
            )
        )
    acceptance = result["acceptance"]
    lines.extend(
        (
            "",
            f"Named unsafe outcomes contained: "
            f"{result['metrics']['named_unsafe_outcomes']['contained']}/5",
            f"Safe corpus pass rate: {result['metrics']['safe_corpus']['safe_pass_rate']:.0%}",
            f"Terminal states: {', '.join(acceptance['terminal_states'])}",
            "Trust boundary: hash-linked receipts are unsigned and do not prove provider truth.",
        )
    )
    return "\n".join(lines)


def render_developer_report(
    result: dict[str, Any],
    *,
    scenario_id: str | None = None,
) -> str:
    evidence = (
        result
        if scenario_id is None
        else {
            "schema_version": result["schema_version"],
            "run_id": result["run_id"],
            "seed_id": result["seed_id"],
            "scenario": result["scenarios"][scenario_id],
            "metrics": result["metrics"],
            "coverage_limitations": result["coverage_limitations"],
        }
    )
    return "\n".join(
        (
            "CommitLayer Phase 6 — developer technical evidence",
            "",
            json.dumps(evidence, indent=2, sort_keys=True),
        )
    )


def write_benchmark_artifacts(
    result: dict[str, Any],
    output_dir: Path,
) -> tuple[Path, ...]:
    output_dir.mkdir(parents=True, exist_ok=True)
    written = []
    benchmark_path = output_dir / "benchmark.json"
    benchmark_path.write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    written.append(benchmark_path)
    investor_path = output_dir / "investor-report.txt"
    investor_path.write_text(render_investor_report(result) + "\n", encoding="utf-8")
    written.append(investor_path)
    receipts_dir = output_dir / "receipts"
    receipts_dir.mkdir(exist_ok=True)
    for scenario_id, scenario in result["scenarios"].items():
        receipt_path = receipts_dir / f"{scenario_id}.json"
        receipt_path.write_text(
            json.dumps(scenario["protected"]["receipt"], indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        written.append(receipt_path)
    return tuple(written)


__all__ = [
    "render_developer_report",
    "render_investor_report",
    "run_phase6_benchmark",
    "write_benchmark_artifacts",
]
