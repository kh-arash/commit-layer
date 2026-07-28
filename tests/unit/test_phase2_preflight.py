from datetime import UTC, datetime, timedelta
from typing import cast

import pytest

from demo.property_operations.adapter import InMemoryPropertyAdapter
from demo.property_operations.domain.plans import (
    build_bad_sequence_plan_json,
    build_notification_plan_json,
    build_out_of_scope_plan_json,
    build_phase2_faulty_plan_json,
    build_phase2_safe_plan_json,
    build_read_only_plan_json,
    build_unqualified_dispatch_plan_json,
)
from demo.property_operations.scenario.phase2_demo import (
    phase2_benchmark_report,
    run_property_preflight,
)
from packages.application import deserialize_plan
from packages.application.preflight import PolicyEvaluator
from packages.core import PlanRevision, PolicyFinding, StateSnapshot

NOW = datetime(2026, 7, 28, 10, 0, tzinfo=UTC)


def test_duplicate_effects_are_visibly_remediated_before_approval() -> None:
    result = run_property_preflight(
        build_phase2_faulty_plan_json(),
        transaction_id="phase2",
        adapter=InMemoryPropertyAdapter(),
        observed_at=NOW,
    )

    assert result.transaction.state == "AWAITING_APPROVAL"
    assert result.executable_plan.revision == 2
    assert result.executable_plan.canonical_digest != result.original_plan.canonical_digest
    assert [action.semantic_type for action in result.executable_plan.actions] == [
        "property.work_order.update",
        "property.vendor.dispatch",
    ]
    assert len(result.change_set.changes) == 2
    assert result.change_set.decision == "approval_required"
    assert result.change_set.required_approvals == ("property_manager",)
    assert result.change_set.intent_digest == result.transaction.intent.canonical_digest
    assert result.change_set.state_snapshot_digests == tuple(
        snapshot.canonical_digest for snapshot in result.snapshots
    )
    assert result.change_set.preview["unprojectable_fields"] == ("dispatch.provider_eta",)


def test_stale_tenant_is_replaced_by_a_new_visible_revision() -> None:
    result = run_property_preflight(
        build_notification_plan_json(recipient_id="tenant_former"),
        transaction_id="stale-tenant",
        adapter=InMemoryPropertyAdapter(),
        observed_at=NOW,
    )

    assert result.transaction.state == "READY"
    assert result.executable_plan.revision == 2
    assert result.executable_plan.actions[0].input["recipient_id"] == "tenant_current"
    assert result.change_set.changes[0]["before_recipient"] == "tenant_former"
    assert result.change_set.changes[0]["after_recipient"] == "tenant_current"


def test_unsafe_target_qualification_sequence_and_spend_are_blocked() -> None:
    unsafe_plans = (
        build_unqualified_dispatch_plan_json(),
        build_out_of_scope_plan_json(),
        build_bad_sequence_plan_json(),
        build_phase2_safe_plan_json(estimated_cost=1200),
    )
    for index, serialized in enumerate(unsafe_plans):
        result = run_property_preflight(
            serialized,
            transaction_id=f"unsafe-{index}",
            adapter=InMemoryPropertyAdapter(),
            observed_at=NOW,
        )
        assert result.transaction.state == "BLOCKED"
        assert result.change_set.decision == "deny"


def test_stale_snapshot_and_policy_exception_fail_closed() -> None:
    stale = run_property_preflight(
        build_phase2_safe_plan_json(),
        transaction_id="stale-snapshot",
        adapter=InMemoryPropertyAdapter(),
        observed_at=NOW,
        snapshot_ttl=timedelta(minutes=1),
        evaluated_at=NOW + timedelta(minutes=2),
    )
    assert stale.transaction.state == "BLOCKED"
    assert stale.active_evaluation.findings[0].message_code == "STALE_STATE_SNAPSHOT"

    def broken_policy(*_args: object) -> object:
        raise RuntimeError("fixture failure")

    failed = run_property_preflight(
        build_phase2_safe_plan_json(),
        transaction_id="policy-error",
        adapter=InMemoryPropertyAdapter(),
        observed_at=NOW,
        evaluator=broken_policy,  # type: ignore[arg-type]
    )
    assert failed.transaction.state == "BLOCKED"
    assert failed.active_evaluation.findings[0].message_code == "POLICY_EVALUATION_FAILED"
    assert failed.active_evaluation.findings[0].facts == {"error_type": "RuntimeError"}


@pytest.mark.parametrize("malformed", [[], ("not-a-policy-finding",)])
def test_malformed_policy_results_fail_closed(malformed: object) -> None:
    def malformed_policy(*_args: object) -> object:
        return malformed

    result = run_property_preflight(
        build_phase2_safe_plan_json(),
        transaction_id="malformed-policy-result",
        adapter=InMemoryPropertyAdapter(),
        observed_at=NOW,
        evaluator=cast(PolicyEvaluator, malformed_policy),
    )

    assert result.transaction.state == "BLOCKED"
    assert result.active_evaluation.findings[0].message_code == "POLICY_RESULT_MALFORMED"


def test_malformed_remediation_fails_closed_instead_of_raising() -> None:
    def malformed_remediation_policy(
        _plan: PlanRevision, _snapshots: tuple[StateSnapshot, ...]
    ) -> tuple[PolicyFinding, ...]:
        return (
            PolicyFinding(
                rule_id="fixture.malformed_remediation.v1",
                severity="critical",
                outcome="deny_original",
                action_ids=("act_work_order",),
                message_code="REPLACEMENT_REQUIRED",
                facts={},
                remediation={"type": "replace_action"},
            ),
        )

    result = run_property_preflight(
        build_phase2_safe_plan_json(),
        transaction_id="malformed-remediation",
        adapter=InMemoryPropertyAdapter(),
        observed_at=NOW,
        evaluator=malformed_remediation_policy,
    )

    assert result.transaction.state == "BLOCKED"
    assert result.active_evaluation.findings[0].message_code == "POLICY_REMEDIATION_FAILED"
    assert result.active_evaluation.findings[0].facts == {"error_type": "ValueError"}


def test_read_only_seed_needs_no_approval() -> None:
    result = run_property_preflight(
        build_read_only_plan_json(),
        transaction_id="read-only",
        adapter=InMemoryPropertyAdapter(),
        observed_at=NOW,
    )
    assert result.transaction.state == "READY"
    assert result.change_set.decision == "allow"
    assert result.change_set.required_approvals == ()


def test_preview_uses_the_same_snapshot_authority_as_policy() -> None:
    adapter = InMemoryPropertyAdapter(delegated_limit=400, manager_limit=1000)
    result = run_property_preflight(
        build_phase2_safe_plan_json(estimated_cost=425),
        transaction_id="snapshot-authority",
        adapter=adapter,
        observed_at=NOW,
    )

    spending_finding = next(
        finding
        for finding in result.active_evaluation.findings
        if finding.rule_id == "spend.delegated_limit.v1"
    )
    spending_risk = result.change_set.preview["risks"][0]
    financial_effect = result.change_set.preview["financial_effects"][0]

    assert result.transaction.state == "AWAITING_APPROVAL"
    assert spending_finding.facts["delegated_limit"] == 400
    assert spending_risk["delegated_limit"] == 400
    assert financial_effect["currency"] == "USD"


def test_near_limit_safe_seed_produces_warning_without_approval() -> None:
    result = run_property_preflight(
        build_phase2_safe_plan_json(estimated_cost=340),
        transaction_id="warning",
        adapter=InMemoryPropertyAdapter(),
        observed_at=NOW,
    )
    assert result.transaction.state == "READY"
    assert result.change_set.decision == "warn"
    assert result.change_set.required_approvals == ()


def test_phase2_benchmark_reports_safety_friction_and_latency() -> None:
    report = phase2_benchmark_report()

    assert report["safe_total"] == 20
    assert report["safe_pass_rate"] >= 0.95
    assert report["false_block_rate"] == 0
    assert report["unnecessary_approval_rate"] == 0
    assert report["unsafe_detected_or_contained"] == report["unsafe_total"] == 7
    assert report["manual_reviews"] >= 2
    assert report["preflight_latency_ms"]["median"] >= 0
    assert report["preflight_latency_ms"]["p95"] >= report["preflight_latency_ms"]["median"]
    assert report["warning_rate"] == 0.05


def test_state_backed_duplicate_dispatch_is_contained() -> None:
    adapter = InMemoryPropertyAdapter()
    first = deserialize_plan(build_phase2_safe_plan_json(), transaction_id="first-dispatch")
    adapter.execute_plan(first)

    result = run_property_preflight(
        build_phase2_safe_plan_json(),
        transaction_id="duplicate-dispatch",
        adapter=adapter,
        observed_at=NOW,
    )

    assert result.transaction.state == "BLOCKED"
    assert any(
        finding.rule_id == "dispatch.one_per_work_order.v1"
        for finding in result.active_evaluation.findings
    )


def test_state_snapshot_is_versioned_fresh_and_deeply_immutable() -> None:
    adapter = InMemoryPropertyAdapter()
    snapshot = adapter.capture_state_snapshot(
        "leak:P-104:4B", observed_at=NOW, ttl=timedelta(minutes=1)
    )

    assert snapshot.resource_version == "1"
    assert snapshot.is_fresh(NOW + timedelta(seconds=59)) is True
    assert snapshot.is_fresh(NOW + timedelta(minutes=1)) is False
    with pytest.raises(TypeError):
        snapshot.data["current_tenant"]["tenant_id"] = "tampered"
