"""Minimal authenticated, exact-digest Phase 2 approval handling."""

from __future__ import annotations

from datetime import datetime, timedelta

from packages.application.service import transition
from packages.core import Approval, ChangeSet, StateSnapshot, Transaction


class InvalidApproval(ValueError):
    """Raised when an approval cannot authorize the current artifacts."""


def create_approval(
    transaction: Transaction,
    change_set: ChangeSet,
    *,
    trusted_workspace_id: str,
    authenticated_approver_id: str,
    authenticated_role: str,
    trusted_issuer: str,
    nonce: str,
    reason: str,
    issued_at: datetime,
    ttl: timedelta,
    decision: str = "approved",
) -> Approval:
    if transaction.state != "AWAITING_APPROVAL":
        raise InvalidApproval("transaction is not awaiting approval")
    _validate_change_set_context(transaction, change_set)
    if not all(
        (trusted_workspace_id, authenticated_approver_id, authenticated_role, trusted_issuer, nonce)
    ):
        raise InvalidApproval("trusted approval context is incomplete")
    if decision == "approved" and authenticated_role not in change_set.required_approvals:
        raise InvalidApproval("approver role does not satisfy the change set")
    if decision == "approved" and authenticated_approver_id == transaction.intent.actor_id:
        raise InvalidApproval("proposer cannot approve a separation-of-duty decision")
    if ttl <= timedelta(0):
        raise InvalidApproval("approval TTL must be positive")
    return Approval(
        transaction_id=transaction.transaction_id,
        workspace_id=trusted_workspace_id,
        intent_digest=transaction.intent.canonical_digest,
        plan_digest=transaction.current_plan.canonical_digest,
        change_set_digest=change_set.canonical_digest,
        policy_bundle_digest=change_set.policy_bundle_digest,
        state_snapshot_digests=change_set.state_snapshot_digests,
        approver_id=authenticated_approver_id,
        approver_role=authenticated_role,
        issuer=trusted_issuer,
        decision=decision,
        reason=reason,
        issued_at=issued_at,
        expires_at=issued_at + ttl,
        nonce=nonce,
    )


def apply_approval(
    transaction: Transaction,
    change_set: ChangeSet,
    approval: Approval,
    *,
    current_policy_bundle_digest: str,
    current_snapshots: tuple[StateSnapshot, ...],
    checked_at: datetime,
) -> Transaction:
    if transaction.state != "AWAITING_APPROVAL":
        raise InvalidApproval("transaction is not awaiting approval")
    _validate_change_set_context(transaction, change_set)
    expected_snapshot_digests = tuple(snapshot.canonical_digest for snapshot in current_snapshots)
    checks = {
        "transaction": approval.transaction_id == transaction.transaction_id,
        "intent": approval.intent_digest == transaction.intent.canonical_digest,
        "plan": approval.plan_digest == transaction.current_plan.canonical_digest,
        "change_set": approval.change_set_digest == change_set.canonical_digest,
        "policy": approval.policy_bundle_digest == current_policy_bundle_digest,
        "change_set_policy": change_set.policy_bundle_digest == current_policy_bundle_digest,
        "snapshots": approval.state_snapshot_digests == expected_snapshot_digests,
        "change_set_snapshots": change_set.state_snapshot_digests == expected_snapshot_digests,
        "role": approval.approver_role in change_set.required_approvals,
        "expiry": checked_at < approval.expires_at,
        "issued": checked_at >= approval.issued_at,
        "freshness": all(snapshot.is_fresh(checked_at) for snapshot in current_snapshots),
    }
    failed = sorted(name for name, passed in checks.items() if not passed)
    if failed:
        raise InvalidApproval(f"approval does not match current artifacts: {failed}")
    if approval.decision == "rejected":
        return transition(transaction, "BLOCKED")
    return transition(transaction, "READY")


def _validate_change_set_context(transaction: Transaction, change_set: ChangeSet) -> None:
    checks = {
        "transaction": change_set.transaction_id == transaction.transaction_id,
        "intent": change_set.intent_digest == transaction.intent.canonical_digest,
        "plan": change_set.replacement_plan_digest == transaction.current_plan.canonical_digest,
        "decision": change_set.decision == "approval_required",
        "roles": bool(change_set.required_approvals),
    }
    failed = sorted(name for name, passed in checks.items() if not passed)
    if failed:
        raise InvalidApproval(f"change set does not match approval context: {failed}")


__all__ = ["InvalidApproval", "apply_approval", "create_approval"]
