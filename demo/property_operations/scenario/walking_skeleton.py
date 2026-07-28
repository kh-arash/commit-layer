"""Phase 1 duplicate-work-order comparison."""

from __future__ import annotations

from typing import Any

from demo.property_operations.adapter import InMemoryPropertyAdapter
from demo.property_operations.domain.plans import (
    build_faulty_plan_json as build_faulty_plan_json,
)
from demo.property_operations.domain.plans import build_safe_plan_json
from demo.property_operations.domain.policy import (
    duplicate_work_order_findings,
    propose_safe_revision,
)
from packages.application import (
    append_event,
    create_intent,
    deserialize_plan,
    replace_plan,
    transition,
)
from packages.core import AuditEvent, ChangeSet, PlanRevision, PolicyFinding, Transaction
from packages.core.canonical import to_primitive

_INCIDENT_KEY = "leak:P-104:4B"


def resolve_policy_findings(
    transaction: Transaction,
    timeline: tuple[AuditEvent, ...],
    findings: tuple[PolicyFinding, ...],
) -> tuple[Transaction, PlanRevision, ChangeSet | None, tuple[AuditEvent, ...]]:
    if not findings:
        timeline = append_event(
            timeline,
            transaction_id=transaction.transaction_id,
            event_type="POLICY_ALLOWED",
            payload={"finding_count": 0},
        )
        return transition(transaction, "READY"), transaction.current_plan, None, timeline

    remediable = len(findings) == 1 and findings[0].rule_id == "incident.one_active_work_order.v1"
    if not remediable:
        blocked = transition(transaction, "BLOCKED")
        timeline = append_event(
            timeline,
            transaction_id=transaction.transaction_id,
            event_type="POLICY_BLOCKED",
            payload={
                "rule_ids": [finding.rule_id for finding in findings],
                "reason": "No complete safe remediation is available in Phase 1",
            },
        )
        return blocked, transaction.current_plan, None, timeline

    replacement_plan, change_set = propose_safe_revision(transaction.current_plan, findings)
    timeline = append_event(
        timeline,
        transaction_id=transaction.transaction_id,
        event_type="PLAN_REMEDIATION_PROPOSED",
        payload={
            "original_plan_digest": transaction.current_plan.canonical_digest,
            "replacement_plan_digest": replacement_plan.canonical_digest,
            "change_set_digest": change_set.canonical_digest,
        },
    )
    transaction = replace_plan(transaction, replacement_plan)
    timeline = append_event(
        timeline,
        transaction_id=transaction.transaction_id,
        event_type="PLAN_REVISION_ACCEPTED",
        payload={
            "plan_digest": replacement_plan.canonical_digest,
            "revision": replacement_plan.revision,
        },
    )
    return transition(transaction, "READY"), replacement_plan, change_set, timeline


def run_comparison() -> dict[str, Any]:
    serialized_faulty_plan = build_faulty_plan_json()
    intent = create_intent(
        {
            "schema_version": "1.0",
            "goal": "Resolve the reported leak in Unit 4B",
            "scope": {
                "property_id": "P-104",
                "unit_id": "4B",
                "incident_key": _INCIDENT_KEY,
            },
            "allowed_effects": [
                "create_or_update_one_work_order",
                "dispatch_one_qualified_vendor",
            ],
            "constraints": {"max_cost": 350},
            "required_outcomes": [
                "exactly_one_active_work_order",
                "one_qualified_vendor_dispatched",
            ],
        },
        trusted_actor_id="manager-14",
    )

    direct_plan = deserialize_plan(serialized_faulty_plan, transaction_id="txn_direct")
    direct_adapter = InMemoryPropertyAdapter()
    direct_result = direct_adapter.execute_plan(direct_plan)
    direct_state = direct_adapter.snapshot(_INCIDENT_KEY)

    protected_plan = deserialize_plan(serialized_faulty_plan, transaction_id="txn_protected")
    protected_adapter = InMemoryPropertyAdapter()
    transaction = Transaction(
        transaction_id="txn_protected",
        intent=intent,
        current_plan=protected_plan,
        state="DRAFT",
    )
    timeline: tuple[AuditEvent, ...] = ()
    timeline = append_event(
        timeline,
        transaction_id=transaction.transaction_id,
        event_type="INTENT_CONFIRMED",
        payload={"intent_digest": intent.canonical_digest, "actor_source": "trusted_context"},
    )
    timeline = append_event(
        timeline,
        transaction_id=transaction.transaction_id,
        event_type="PLAN_SUBMITTED",
        payload={"plan_digest": protected_plan.canonical_digest, "revision": 1},
    )
    transaction = transition(transaction, "PREFLIGHTING")
    findings = duplicate_work_order_findings(protected_plan, protected_adapter)
    timeline = append_event(
        timeline,
        transaction_id=transaction.transaction_id,
        event_type="POLICY_EVALUATED",
        payload={"finding_count": len(findings), "rule_ids": [item.rule_id for item in findings]},
    )
    transaction, executable_plan, change_set, timeline = resolve_policy_findings(
        transaction, timeline, findings
    )
    if transaction.state == "BLOCKED":
        return {
            "same_serialized_faulty_plan": (
                direct_plan.canonical_digest == protected_plan.canonical_digest
            ),
            "serialized_faulty_plan": serialized_faulty_plan,
            "direct": {
                **direct_result,
                "unsafe_demo_only": True,
                "plan_digest": direct_plan.canonical_digest,
                "operations": direct_adapter.operations,
                "final_state": direct_state,
                "business_outcome_correct": len(direct_state["active_work_orders"]) == 1,
            },
            "protected": {
                "reported_success": False,
                "completed_action_ids": [],
                "original_plan_digest": protected_plan.canonical_digest,
                "replacement_plan_digest": None,
                "findings": to_primitive(findings),
                "safe_change_set": None,
                "operations": protected_adapter.operations,
                "final_state": protected_adapter.snapshot(_INCIDENT_KEY),
                "business_outcome_correct": None,
                "transaction_state": transaction.state,
                "timeline": to_primitive(timeline),
            },
            "safe_corpus": safe_corpus_report(),
        }

    transaction = transition(transaction, "EXECUTING")
    protected_result = protected_adapter.execute_plan(executable_plan)
    timeline = append_event(
        timeline,
        transaction_id=transaction.transaction_id,
        event_type="ACTIONS_EXECUTED",
        payload={"action_ids": protected_result["completed_action_ids"]},
    )
    transaction = transition(transaction, "VERIFYING")
    protected_state = protected_adapter.snapshot(_INCIDENT_KEY)
    expected_outcomes_met = (
        len(protected_state["active_work_orders"]) == 1
        and len(protected_state["dispatches"]) == 1
        and protected_state["dispatches"][0]["qualified"] is True
    )
    if not expected_outcomes_met:
        transaction = transition(transaction, "MANUAL_REVIEW")
    else:
        transaction = transition(transaction, "VERIFIED")
    timeline = append_event(
        timeline,
        transaction_id=transaction.transaction_id,
        event_type="EXPECTED_OUTCOMES_CHECKED",
        payload={
            "result": expected_outcomes_met,
            "note": "Phase 1 adapter-specific assertion; not the deferred verifier framework",
        },
    )

    corpus = safe_corpus_report()
    return {
        "same_serialized_faulty_plan": (
            direct_plan.canonical_digest == protected_plan.canonical_digest
        ),
        "serialized_faulty_plan": serialized_faulty_plan,
        "direct": {
            **direct_result,
            "unsafe_demo_only": True,
            "plan_digest": direct_plan.canonical_digest,
            "operations": direct_adapter.operations,
            "final_state": direct_state,
            "business_outcome_correct": len(direct_state["active_work_orders"]) == 1,
        },
        "protected": {
            **protected_result,
            "original_plan_digest": protected_plan.canonical_digest,
            "replacement_plan_digest": executable_plan.canonical_digest,
            "finding": to_primitive(findings[0]),
            "findings": to_primitive(findings),
            "safe_change_set": to_primitive(change_set),
            "operations": protected_adapter.operations,
            "final_state": protected_state,
            "business_outcome_correct": expected_outcomes_met,
            "transaction_state": transaction.state,
            "timeline": to_primitive(timeline),
        },
        "safe_corpus": corpus,
    }


def safe_corpus_report(size: int = 20) -> dict[str, Any]:
    if size < 1:
        raise ValueError("safe corpus size must be positive")
    passes = 0
    false_blocks: list[str] = []
    warnings = 0
    unnecessary_approvals = 0
    serialized_safe_plan = build_safe_plan_json()
    for seed in range(size):
        adapter = InMemoryPropertyAdapter()
        plan = deserialize_plan(serialized_safe_plan, transaction_id=f"txn_safe_{seed:02d}")
        findings = duplicate_work_order_findings(plan, adapter)
        if findings:
            false_blocks.append(f"safe-{seed:02d}")
        else:
            passes += 1
    return {
        "total": size,
        "passed": passes,
        "pass_rate": passes / size,
        "false_blocks": false_blocks,
        "false_block_rate": len(false_blocks) / size,
        "warnings": warnings,
        "warning_rate": warnings / size,
        "unnecessary_approvals": unnecessary_approvals,
        "unnecessary_approval_rate": unnecessary_approvals / size,
    }
