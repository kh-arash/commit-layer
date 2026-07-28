from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from demo.property_operations.adapter import InMemoryPropertyAdapter
from demo.property_operations.domain.plans import build_phase2_faulty_plan_json
from demo.property_operations.scenario.phase2_demo import (
    PropertyPreflight,
    run_property_preflight,
)
from packages.application import InvalidApproval, apply_approval, create_approval
from packages.core import Approval

NOW = datetime(2026, 7, 28, 10, 0, tzinfo=UTC)
POLICY_DIGEST = "sha256:a0b04addf01c3f5ee1e8922f9d73f6bef8261f271492ceba7bbd22a6a58d44d4"


def _preflight(adapter: InMemoryPropertyAdapter) -> PropertyPreflight:
    return run_property_preflight(
        build_phase2_faulty_plan_json(),
        transaction_id="approval",
        adapter=adapter,
        observed_at=NOW,
    )


def _approval(result: PropertyPreflight) -> Approval:
    return create_approval(
        result.transaction,
        result.change_set,
        trusted_workspace_id="workspace-demo",
        authenticated_approver_id="manager-22",
        authenticated_role="property_manager",
        trusted_issuer="development-identity",
        nonce="approval-test-001",
        reason="Approved exact preview",
        issued_at=NOW + timedelta(seconds=1),
        ttl=timedelta(minutes=5),
    )


def test_authenticated_exact_approval_advances_to_ready() -> None:
    result = _preflight(InMemoryPropertyAdapter())
    approval = _approval(result)

    ready = apply_approval(
        result.transaction,
        result.change_set,
        approval,
        current_policy_bundle_digest=result.change_set.policy_bundle_digest,
        current_snapshots=result.snapshots,
        checked_at=NOW + timedelta(seconds=2),
    )

    assert ready.state == "READY"
    assert approval.change_set_digest == result.change_set.canonical_digest
    assert approval.plan_digest == result.executable_plan.canonical_digest
    assert approval.intent_digest == result.transaction.intent.canonical_digest


def test_untrusted_or_underprivileged_approver_cannot_approve() -> None:
    result = _preflight(InMemoryPropertyAdapter())
    with pytest.raises(InvalidApproval, match="role"):
        create_approval(
            result.transaction,
            result.change_set,
            trusted_workspace_id="workspace-demo",
            authenticated_approver_id="agent-7",
            authenticated_role="agent",
            trusted_issuer="development-identity",
            nonce="approval-test-002",
            reason="self approval",
            issued_at=NOW,
            ttl=timedelta(minutes=5),
        )
    with pytest.raises(InvalidApproval, match="separation-of-duty"):
        create_approval(
            result.transaction,
            result.change_set,
            trusted_workspace_id="workspace-demo",
            authenticated_approver_id="manager-14",
            authenticated_role="property_manager",
            trusted_issuer="development-identity",
            nonce="approval-test-self",
            reason="self approval",
            issued_at=NOW,
            ttl=timedelta(minutes=5),
        )


def test_plan_policy_state_and_expiry_changes_invalidate_approval() -> None:
    adapter = InMemoryPropertyAdapter()
    result = _preflight(adapter)
    approval = _approval(result)

    mutated_plan = replace(result.executable_plan, revision=result.executable_plan.revision + 1)
    with pytest.raises(InvalidApproval, match="plan"):
        apply_approval(
            replace(result.transaction, current_plan=mutated_plan),
            result.change_set,
            approval,
            current_policy_bundle_digest=result.change_set.policy_bundle_digest,
            current_snapshots=result.snapshots,
            checked_at=NOW + timedelta(seconds=2),
        )

    with pytest.raises(InvalidApproval, match="policy"):
        apply_approval(
            result.transaction,
            result.change_set,
            approval,
            current_policy_bundle_digest="sha256:changed-policy",
            current_snapshots=result.snapshots,
            checked_at=NOW + timedelta(seconds=2),
        )

    adapter.change_current_tenant("tenant_new")
    changed_snapshots = (
        adapter.capture_state_snapshot("leak:P-104:4B", observed_at=NOW + timedelta(seconds=2)),
    )
    with pytest.raises(InvalidApproval, match="snapshot"):
        apply_approval(
            result.transaction,
            result.change_set,
            approval,
            current_policy_bundle_digest=result.change_set.policy_bundle_digest,
            current_snapshots=changed_snapshots,
            checked_at=NOW + timedelta(seconds=3),
        )

    with pytest.raises(InvalidApproval, match="expiry"):
        apply_approval(
            result.transaction,
            result.change_set,
            approval,
            current_policy_bundle_digest=result.change_set.policy_bundle_digest,
            current_snapshots=result.snapshots,
            checked_at=NOW + timedelta(minutes=6),
        )


def test_rejection_is_append_only_decision_that_blocks() -> None:
    result = _preflight(InMemoryPropertyAdapter())
    rejection = create_approval(
        result.transaction,
        result.change_set,
        trusted_workspace_id="workspace-demo",
        authenticated_approver_id="manager-14",
        authenticated_role="property_manager",
        trusted_issuer="development-identity",
        nonce="approval-test-reject",
        reason="Cost not justified",
        issued_at=NOW,
        ttl=timedelta(minutes=5),
        decision="rejected",
    )
    blocked = apply_approval(
        result.transaction,
        result.change_set,
        rejection,
        current_policy_bundle_digest=POLICY_DIGEST,
        current_snapshots=result.snapshots,
        checked_at=NOW + timedelta(seconds=1),
    )
    assert blocked.state == "BLOCKED"
