"""Immutable Phase 2 semantic change-set construction."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from packages.core import ChangeSet, Intent, PlanRevision, PolicyFinding, StateSnapshot
from packages.policy_python import PolicyEvaluation


def create_change_set(
    *,
    intent: Intent,
    original_plan: PlanRevision,
    replacement_plan: PlanRevision,
    policy_bundle_digest: str,
    snapshots: tuple[StateSnapshot, ...],
    summary: str,
    changes: Sequence[Mapping[str, Any]],
    visible_findings: tuple[PolicyFinding, ...],
    active_evaluation: PolicyEvaluation,
    preview: Mapping[str, Any],
) -> ChangeSet:
    if not policy_bundle_digest:
        raise ValueError("policy bundle digest is required")
    return ChangeSet(
        transaction_id=original_plan.transaction_id,
        original_plan_digest=original_plan.canonical_digest,
        replacement_plan_digest=replacement_plan.canonical_digest,
        summary=summary,
        changes=tuple(changes),
        findings=visible_findings,
        intent_digest=intent.canonical_digest,
        policy_bundle_digest=policy_bundle_digest,
        state_snapshot_digests=tuple(snapshot.canonical_digest for snapshot in snapshots),
        decision=active_evaluation.decision,
        risk=active_evaluation.risk,
        preview=preview,
        required_approvals=active_evaluation.required_approvals,
    )


__all__ = ["create_change_set"]
