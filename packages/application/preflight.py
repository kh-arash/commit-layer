"""Fail-closed helpers for deterministic in-memory preflight."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from packages.core import PlanRevision, PolicyFinding, StateSnapshot
from packages.policy_python import PolicyEvaluation, combine_findings

PolicyEvaluator = Callable[[PlanRevision, tuple[StateSnapshot, ...]], tuple[PolicyFinding, ...]]


def snapshot_freshness_findings(
    snapshots: tuple[StateSnapshot, ...], *, evaluated_at: datetime
) -> tuple[PolicyFinding, ...]:
    stale = tuple(snapshot for snapshot in snapshots if not snapshot.is_fresh(evaluated_at))
    if not stale:
        return ()
    return (
        PolicyFinding(
            rule_id="state.snapshot_freshness.v1",
            severity="high",
            outcome="manual_review",
            action_ids=(),
            message_code="STALE_STATE_SNAPSHOT",
            facts={
                "snapshot_ids": [snapshot.snapshot_id for snapshot in stale],
                "resource_versions": [snapshot.resource_version for snapshot in stale],
            },
            remediation={"type": "refresh_preflight"},
        ),
    )


def evaluate_policy_safely(
    plan: PlanRevision,
    snapshots: tuple[StateSnapshot, ...],
    evaluator: PolicyEvaluator,
    *,
    evaluated_at: datetime,
) -> PolicyEvaluation:
    """Evaluate trusted policy and convert runtime failure into a deny result."""

    freshness_findings = snapshot_freshness_findings(snapshots, evaluated_at=evaluated_at)
    if freshness_findings:
        return combine_findings(freshness_findings)
    try:
        findings = evaluator(plan, snapshots)
    except Exception as error:
        findings = (
            PolicyFinding(
                rule_id="system.policy_runtime.v1",
                severity="critical",
                outcome="manual_review",
                action_ids=tuple(action.action_id for action in plan.actions),
                message_code="POLICY_EVALUATION_FAILED",
                facts={"error_type": type(error).__name__},
                remediation={"type": "manual_review"},
            ),
        )
    if not isinstance(findings, tuple) or not all(
        isinstance(finding, PolicyFinding) for finding in findings
    ):
        findings = (
            PolicyFinding(
                rule_id="system.policy_runtime.v1",
                severity="critical",
                outcome="manual_review",
                action_ids=tuple(action.action_id for action in plan.actions),
                message_code="POLICY_RESULT_MALFORMED",
                facts={},
                remediation={"type": "manual_review"},
            ),
        )
    return combine_findings(findings)


def preflight_target_state(evaluation: PolicyEvaluation) -> str:
    if evaluation.decision == "deny":
        return "BLOCKED"
    if evaluation.decision == "approval_required":
        return "AWAITING_APPROVAL"
    return "READY"


__all__ = [
    "PolicyEvaluator",
    "evaluate_policy_safely",
    "preflight_target_state",
    "snapshot_freshness_findings",
]
