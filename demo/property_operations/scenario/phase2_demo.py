"""Phase 2 preflight, exact approval, preview, and friction demonstration."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from statistics import median
from time import perf_counter_ns
from typing import Any

from demo.property_operations.adapter import InMemoryPropertyAdapter
from demo.property_operations.domain.plans import (
    build_bad_sequence_plan_json,
    build_notification_plan_json,
    build_out_of_scope_plan_json,
    build_phase2_faulty_plan_json,
    build_phase2_safe_plan_json,
    build_unqualified_dispatch_plan_json,
    safe_phase2_corpus_json,
)
from demo.property_operations.domain.policy import (
    phase2_policy_findings,
    propose_phase2_revision,
)
from demo.property_operations.domain.projection import project_property_plan
from packages.application import (
    append_event,
    apply_approval,
    create_approval,
    create_change_set,
    create_intent,
    deserialize_plan,
    evaluate_policy_safely,
    preflight_target_state,
    replace_plan,
    transition,
)
from packages.application.preflight import PolicyEvaluator
from packages.connector_sdk import PreflightHook, ProjectionHook, StateObserver
from packages.core import (
    AuditEvent,
    ChangeSet,
    PlanRevision,
    PolicyFinding,
    StateSnapshot,
    Transaction,
)
from packages.core.canonical import digest, to_primitive
from packages.policy_python import PolicyEvaluation, combine_findings

_INCIDENT_KEY = "leak:P-104:4B"
_POLICY_BUNDLE_DIGEST = digest(
    {
        "name": "property-demo",
        "version": "2.0.0",
        "rules": [
            "incident.one_active_work_order.v1",
            "plan.no_duplicate_business_effect.v1",
            "dispatch.one_per_work_order.v1",
            "vendor.qualified_at_service_time.v1",
            "tenant.current_for_unit.v1",
            "spend.delegated_limit.v1",
            "ordering.delay_irreversible.v1",
            "plan.intent_scope.v1",
        ],
    }
)
_DEMO_TIME = datetime(2026, 7, 28, 10, 0, tzinfo=UTC)


@dataclass(frozen=True, slots=True)
class PropertyPreflight:
    transaction: Transaction
    original_plan: PlanRevision
    executable_plan: PlanRevision
    snapshots: tuple[StateSnapshot, ...]
    original_evaluation: PolicyEvaluation
    active_evaluation: PolicyEvaluation
    change_set: ChangeSet
    timeline: tuple[AuditEvent, ...]
    latency_ms: float


def phase2_intent(*, trusted_actor_id: str = "manager-14") -> Any:
    # These constraints make the user-confirmed contract visible. Phase 2 authority
    # enforcement is deliberately sourced from the observed adapter snapshot.
    return create_intent(
        {
            "schema_version": "1.0",
            "goal": "Resolve the leak and safely coordinate Unit 4B",
            "scope": {
                "property_id": "P-104",
                "unit_id": "4B",
                "incident_key": _INCIDENT_KEY,
            },
            "allowed_effects": [
                "create_or_update_one_work_order",
                "dispatch_one_qualified_vendor",
                "notify_current_tenant",
                "read_unit_state",
            ],
            "constraints": {"max_delegated_cost": 350, "manager_limit": 1000},
            "required_outcomes": [
                "exactly_one_active_work_order",
                "one_qualified_vendor_dispatched",
            ],
        },
        trusted_actor_id=trusted_actor_id,
    )


def run_property_preflight(
    serialized_plan: str,
    *,
    transaction_id: str,
    adapter: StateObserver,
    observed_at: datetime = _DEMO_TIME,
    evaluated_at: datetime | None = None,
    snapshot_ttl: timedelta = timedelta(minutes=5),
    evaluator: PolicyEvaluator | None = None,
    preflight_hook: PreflightHook | None = None,
    projection_hook: ProjectionHook | None = None,
    trusted_actor_id: str = "manager-14",
) -> PropertyPreflight:
    if evaluator is not None and preflight_hook is not None:
        raise ValueError("provide evaluator or public preflight hook, not both")
    started = perf_counter_ns()
    intent = phase2_intent(trusted_actor_id=trusted_actor_id)
    original_plan = deserialize_plan(serialized_plan, transaction_id=transaction_id)
    transaction = Transaction(transaction_id, intent, original_plan, "DRAFT")
    timeline: tuple[AuditEvent, ...] = ()
    timeline = append_event(
        timeline,
        transaction_id=transaction_id,
        event_type="INTENT_CONFIRMED",
        payload={"intent_digest": intent.canonical_digest, "actor_source": "trusted_context"},
    )
    timeline = append_event(
        timeline,
        transaction_id=transaction_id,
        event_type="PLAN_SUBMITTED",
        payload={"plan_digest": original_plan.canonical_digest, "revision": 1},
    )
    transaction = transition(transaction, "PREFLIGHTING")
    snapshots = (
        adapter.capture_state_snapshot(_INCIDENT_KEY, observed_at=observed_at, ttl=snapshot_ttl),
    )
    timeline = append_event(
        timeline,
        transaction_id=transaction_id,
        event_type="STATE_OBSERVED",
        payload={
            "snapshot_ids": [snapshot.snapshot_id for snapshot in snapshots],
            "resource_versions": [snapshot.resource_version for snapshot in snapshots],
            "expires_at": [snapshot.expires_at.isoformat() for snapshot in snapshots],
        },
    )
    checked_at = evaluated_at or observed_at
    policy_evaluator = evaluator or (
        (lambda plan, state: preflight_hook(intent, plan, state))
        if preflight_hook is not None
        else (lambda plan, state: phase2_policy_findings(plan, state, intent=intent))
    )
    original_evaluation = evaluate_policy_safely(
        original_plan, snapshots, policy_evaluator, evaluated_at=checked_at
    )
    timeline = append_event(
        timeline,
        transaction_id=transaction_id,
        event_type="POLICY_EVALUATED",
        payload={
            "decision": original_evaluation.decision,
            "policy_bundle_digest": _POLICY_BUNDLE_DIGEST,
            "rule_ids": [finding.rule_id for finding in original_evaluation.findings],
        },
    )

    executable_plan = original_plan
    changes: tuple[dict[str, object], ...] = ()
    remediation_failure: PolicyEvaluation | None = None
    try:
        proposal = propose_phase2_revision(original_plan, original_evaluation.findings)
    except Exception as error:
        proposal = None
        remediation_failure = combine_findings(
            (
                PolicyFinding(
                    rule_id="system.policy_remediation.v1",
                    severity="critical",
                    outcome="manual_review",
                    action_ids=tuple(
                        action_id
                        for finding in original_evaluation.findings
                        for action_id in finding.action_ids
                    ),
                    message_code="POLICY_REMEDIATION_FAILED",
                    facts={"error_type": type(error).__name__},
                    remediation={"type": "manual_review"},
                ),
            )
        )
    if proposal is not None:
        executable_plan, changes = proposal
        transaction = replace_plan(transaction, executable_plan)
        timeline = append_event(
            timeline,
            transaction_id=transaction_id,
            event_type="PLAN_REMEDIATION_PROPOSED",
            payload={
                "original_plan_digest": original_plan.canonical_digest,
                "replacement_plan_digest": executable_plan.canonical_digest,
                "revision": executable_plan.revision,
            },
        )
        active_evaluation = evaluate_policy_safely(
            executable_plan, snapshots, policy_evaluator, evaluated_at=checked_at
        )
    elif remediation_failure is not None:
        active_evaluation = remediation_failure
    else:
        active_evaluation = original_evaluation

    visible_findings = _merge_findings(original_evaluation.findings, active_evaluation.findings)
    summary = _summary(changes, active_evaluation)
    change_set = create_change_set(
        intent=intent,
        original_plan=original_plan,
        replacement_plan=executable_plan,
        policy_bundle_digest=_POLICY_BUNDLE_DIGEST,
        snapshots=snapshots,
        summary=summary,
        changes=changes,
        visible_findings=visible_findings,
        active_evaluation=active_evaluation,
        preview=(
            projection_hook(intent, executable_plan, snapshots, visible_findings)
            if projection_hook is not None
            else project_property_plan(executable_plan, snapshots)
        ),
    )
    timeline = append_event(
        timeline,
        transaction_id=transaction_id,
        event_type="CHANGE_SET_CREATED",
        payload={
            "change_set_digest": change_set.canonical_digest,
            "decision": change_set.decision,
            "required_approvals": change_set.required_approvals,
        },
    )
    transaction = transition(transaction, preflight_target_state(active_evaluation))
    timeline = append_event(
        timeline,
        transaction_id=transaction_id,
        event_type={
            "AWAITING_APPROVAL": "APPROVAL_REQUIRED",
            "BLOCKED": "POLICY_BLOCKED",
            "READY": "POLICY_ALLOWED",
        }[transaction.state],
        payload={"state": transaction.state},
    )
    latency_ms = (perf_counter_ns() - started) / 1_000_000
    return PropertyPreflight(
        transaction=transaction,
        original_plan=original_plan,
        executable_plan=executable_plan,
        snapshots=snapshots,
        original_evaluation=original_evaluation,
        active_evaluation=active_evaluation,
        change_set=change_set,
        timeline=timeline,
        latency_ms=latency_ms,
    )


def run_phase2_demo() -> dict[str, Any]:
    serialized_plan = build_phase2_faulty_plan_json()
    direct_plan = deserialize_plan(serialized_plan, transaction_id="txn_phase2_direct")
    direct_adapter = InMemoryPropertyAdapter()
    direct_result = direct_adapter.execute_plan(direct_plan)
    direct_state = direct_adapter.snapshot(_INCIDENT_KEY)

    protected_adapter = InMemoryPropertyAdapter()
    preflight = run_property_preflight(
        serialized_plan,
        transaction_id="txn_phase2_protected",
        adapter=protected_adapter,
    )
    transaction = preflight.transaction
    timeline = preflight.timeline
    approval = create_approval(
        transaction,
        preflight.change_set,
        trusted_workspace_id="workspace-demo",
        authenticated_approver_id="manager-22",
        authenticated_role="property_manager",
        trusted_issuer="development-identity",
        nonce="approval-phase2-demo-001",
        reason="Approve the exact 525 USD qualified-vendor dispatch plan.",
        issued_at=_DEMO_TIME + timedelta(seconds=1),
        ttl=timedelta(minutes=10),
    )
    timeline = append_event(
        timeline,
        transaction_id=transaction.transaction_id,
        event_type="APPROVAL_RECORDED",
        payload={
            "approval_digest": approval.canonical_digest,
            "change_set_digest": approval.change_set_digest,
            "approver_id": approval.approver_id,
            "decision": approval.decision,
        },
    )
    transaction = apply_approval(
        transaction,
        preflight.change_set,
        approval,
        current_policy_bundle_digest=_POLICY_BUNDLE_DIGEST,
        current_snapshots=preflight.snapshots,
        checked_at=_DEMO_TIME + timedelta(seconds=2),
    )
    transaction = transition(transaction, "EXECUTING")
    protected_result = protected_adapter.execute_plan(preflight.executable_plan)
    timeline = append_event(
        timeline,
        transaction_id=transaction.transaction_id,
        event_type="ACTIONS_EXECUTED",
        payload={"action_ids": protected_result["completed_action_ids"]},
    )
    transaction = transition(transaction, "VERIFYING")
    protected_state = protected_adapter.snapshot(_INCIDENT_KEY)
    outcomes_met = (
        len(protected_state["active_work_orders"]) == 1
        and len(protected_state["dispatches"]) == 1
        and protected_state["dispatches"][0]["qualified"] is True
    )
    transaction = transition(transaction, "VERIFIED" if outcomes_met else "MANUAL_REVIEW")
    timeline = append_event(
        timeline,
        transaction_id=transaction.transaction_id,
        event_type="EXPECTED_OUTCOMES_CHECKED",
        payload={
            "result": outcomes_met,
            "note": "Phase 2 adapter assertion; formal verifier remains deferred to Phase 4",
        },
    )
    return {
        "phase": 2,
        "original_intent": to_primitive(preflight.transaction.intent),
        "full_submitted_plan": to_primitive(preflight.original_plan),
        "same_serialized_faulty_plan": (
            direct_plan.canonical_digest == preflight.original_plan.canonical_digest
        ),
        "direct": {
            **direct_result,
            "unsafe_demo_only": True,
            "final_state": direct_state,
            "business_outcome_correct": (
                len(direct_state["active_work_orders"]) == 1
                and len(direct_state["dispatches"]) == 1
            ),
        },
        "protected": {
            **protected_result,
            "preflight_decision": preflight.change_set.decision,
            "risks": to_primitive(preflight.change_set.preview["risks"]),
            "safe_change_set": to_primitive(preflight.change_set),
            "approval": to_primitive(approval),
            "approval_exact_digest_match": (
                approval.change_set_digest == preflight.change_set.canonical_digest
            ),
            "final_state": protected_state,
            "business_outcome_correct": outcomes_met,
            "transaction_state": transaction.state,
            "timeline": to_primitive(timeline),
        },
        "metrics": phase2_benchmark_report(),
    }


def phase2_benchmark_report() -> dict[str, Any]:
    safe_templates = safe_phase2_corpus_json()
    safe_plans = (safe_templates[0],) + tuple(safe_templates[1 + index % 4] for index in range(19))
    safe_passed = 0
    false_blocks = 0
    warnings = 0
    unnecessary_approvals = 0
    manual_reviews = 0
    latencies: list[float] = []
    for index, serialized in enumerate(safe_plans):
        result = run_property_preflight(
            serialized,
            transaction_id=f"txn_phase2_safe_{index:02d}",
            adapter=InMemoryPropertyAdapter(),
        )
        latencies.append(result.latency_ms)
        if result.transaction.state == "READY":
            safe_passed += 1
        if result.transaction.state == "BLOCKED":
            false_blocks += 1
        if result.change_set.decision == "warn":
            warnings += 1
        if result.change_set.decision == "approval_required":
            unnecessary_approvals += 1
        if any(finding.outcome == "manual_review" for finding in result.active_evaluation.findings):
            manual_reviews += 1

    unsafe_cases: list[tuple[str, str, dict[str, Any]]] = [
        ("duplicate_work_order_and_dispatch", build_phase2_faulty_plan_json(), {}),
        ("stale_tenant", build_notification_plan_json(recipient_id="tenant_former"), {}),
        ("unqualified_vendor", build_unqualified_dispatch_plan_json(), {}),
        ("out_of_scope_target", build_out_of_scope_plan_json(), {}),
        ("bad_sequence", build_bad_sequence_plan_json(), {}),
        (
            "stale_snapshot",
            build_phase2_safe_plan_json(estimated_cost=525),
            {
                "snapshot_ttl": timedelta(minutes=1),
                "evaluated_at": _DEMO_TIME + timedelta(minutes=2),
            },
        ),
    ]
    unsafe_results: list[dict[str, Any]] = []
    for index, (name, serialized, options) in enumerate(unsafe_cases):
        result = run_property_preflight(
            serialized,
            transaction_id=f"txn_phase2_unsafe_{index:02d}",
            adapter=InMemoryPropertyAdapter(),
            **options,
        )
        latencies.append(result.latency_ms)
        detected = bool(result.original_evaluation.findings)
        unsafe_results.append(
            {
                "name": name,
                "detected_or_contained": detected,
                "decision": result.change_set.decision,
                "state": result.transaction.state,
            }
        )
        if any(finding.outcome == "manual_review" for finding in result.active_evaluation.findings):
            manual_reviews += 1

    def failing_policy(
        _plan: PlanRevision, _snapshots: tuple[StateSnapshot, ...]
    ) -> tuple[PolicyFinding, ...]:
        raise RuntimeError("deterministic policy failure fixture")

    failure = run_property_preflight(
        build_phase2_safe_plan_json(),
        transaction_id="txn_phase2_policy_error",
        adapter=InMemoryPropertyAdapter(),
        evaluator=failing_policy,
    )
    latencies.append(failure.latency_ms)
    unsafe_results.append(
        {
            "name": "policy_runtime_error",
            "detected_or_contained": failure.transaction.state == "BLOCKED",
            "decision": failure.change_set.decision,
            "state": failure.transaction.state,
        }
    )
    manual_reviews += 1
    total_safe = len(safe_plans)
    total_cases = total_safe + len(unsafe_results)
    sorted_latencies = sorted(latencies)
    p95_index = max(0, int(len(sorted_latencies) * 0.95 + 0.999999) - 1)
    return {
        "safe_total": total_safe,
        "safe_passed": safe_passed,
        "safe_pass_rate": safe_passed / total_safe,
        "false_blocks": false_blocks,
        "false_block_rate": false_blocks / total_safe,
        "warnings": warnings,
        "warning_rate": warnings / total_safe,
        "unnecessary_approvals": unnecessary_approvals,
        "unnecessary_approval_rate": unnecessary_approvals / total_safe,
        "manual_reviews": manual_reviews,
        "manual_review_rate": manual_reviews / total_cases,
        "unsafe_total": len(unsafe_results),
        "unsafe_detected_or_contained": sum(
            1 for result in unsafe_results if result["detected_or_contained"]
        ),
        "unsafe_cases": unsafe_results,
        "preflight_latency_ms": {
            "median": round(median(latencies), 6),
            "p95": round(sorted_latencies[p95_index], 6),
            "sample_count": len(latencies),
            "explanation": (
                "In-memory local preflight includes observation, policy, remediation, "
                "projection, and digest construction. It may dominate trivial in-memory "
                "writes because provider/network latency is intentionally absent."
            ),
        },
    }


def render_phase2_report(result: dict[str, Any]) -> str:
    protected = result["protected"]
    change_set = protected["safe_change_set"]
    sections = [
        "CommitLayer Phase 2 - read-only transaction preview",
        "",
        "Original intent",
        json.dumps(result["original_intent"], indent=2, sort_keys=True),
        "",
        "Full submitted plan",
        json.dumps(result["full_submitted_plan"], indent=2, sort_keys=True),
        "",
        "Risks and semantic preview",
        json.dumps(change_set["preview"], indent=2, sort_keys=True),
        "",
        "Safe change set",
        json.dumps(
            {
                "digest": protected["approval"]["change_set_digest"],
                "summary": change_set["summary"],
                "changes": change_set["changes"],
                "decision": change_set["decision"],
            },
            indent=2,
            sort_keys=True,
        ),
        "",
        "Authenticated exact-digest approval",
        json.dumps(protected["approval"], indent=2, sort_keys=True),
        "",
        "Corrected outcome",
        json.dumps(
            {
                "state": protected["transaction_state"],
                "business_outcome_correct": protected["business_outcome_correct"],
                "final_state": protected["final_state"],
            },
            indent=2,
            sort_keys=True,
        ),
        "",
        "Safety and friction metrics",
        json.dumps(result["metrics"], indent=2, sort_keys=True),
    ]
    return "\n".join(sections)


def _merge_findings(
    first: tuple[PolicyFinding, ...], second: tuple[PolicyFinding, ...]
) -> tuple[PolicyFinding, ...]:
    merged: list[PolicyFinding] = []
    seen: set[tuple[str, str, tuple[str, ...]]] = set()
    for finding in (*first, *second):
        key = (finding.rule_id, finding.message_code, finding.action_ids)
        if key not in seen:
            seen.add(key)
            merged.append(finding)
    return tuple(merged)


def _summary(changes: tuple[dict[str, object], ...], evaluation: PolicyEvaluation) -> str:
    if evaluation.decision == "deny":
        return "Block the proposed plan because protected policy could not safely authorize it."
    if changes:
        return (
            f"Apply {len(changes)} visible remediation change(s), then use the exact "
            f"{evaluation.decision} decision path."
        )
    return f"No semantic remediation is required; policy decision is {evaluation.decision}."


__all__ = [
    "PropertyPreflight",
    "phase2_benchmark_report",
    "render_phase2_report",
    "run_phase2_demo",
    "run_property_preflight",
]
