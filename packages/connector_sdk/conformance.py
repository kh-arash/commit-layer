"""Reusable conformance assertions for connector authors and CI suites."""

from __future__ import annotations

from packages.core import Action, Intent, PlanRevision, PolicyFinding, StateSnapshot

from .contracts import (
    ActionHandler,
    AmbiguousProviderOutcome,
    CompensationHandler,
    LeasedCompensation,
    OutcomeVerifier,
    VerificationRequest,
    VerificationStatus,
)
from .registry import ConnectorRegistry


class ConformanceFailure(AssertionError):
    """A registered provider behavior violated its declared contract."""


def assert_manifest_contract(registry: ConnectorRegistry) -> None:
    declared_actions = {item.semantic_type for item in registry.manifest.actions}
    if registry.action_types != declared_actions:
        raise ConformanceFailure("registered action set does not equal manifest action set")
    declared_compensations = {item.effect_type for item in registry.manifest.compensations}
    if registry.compensation_effect_types != declared_compensations:
        raise ConformanceFailure("registered compensation set does not equal manifest set")
    declared_verifiers = {(item.name, item.version) for item in registry.manifest.verifiers}
    if registry.verifier_keys != declared_verifiers:
        raise ConformanceFailure("registered verifier set does not equal manifest set")


def assert_preflight_determinism(
    registry: ConnectorRegistry,
    intent: Intent,
    plan: PlanRevision,
    snapshots: tuple[StateSnapshot, ...],
) -> tuple[PolicyFinding, ...]:
    first = registry.preflight(intent, plan, snapshots)
    second = registry.preflight(intent, plan, snapshots)
    if first != second:
        raise ConformanceFailure("preflight changed for identical pinned inputs")
    return first


def assert_action_idempotency(
    handler: ActionHandler,
    action: Action,
    *,
    idempotency_key: str,
) -> None:
    if not handler.preconditions_hold(action):
        raise ConformanceFailure("action precondition unexpectedly failed")
    first = handler.execute(action, idempotency_key=idempotency_key)
    second = handler.execute(action, idempotency_key=idempotency_key)
    if (first.external_id, first.effect_type) != (second.external_id, second.effect_type):
        raise ConformanceFailure("repeated provider key produced a different effect")
    reconciled = handler.reconcile(action, idempotency_key=idempotency_key)
    if reconciled.certainty != "confirmed" or reconciled.external_id != first.external_id:
        raise ConformanceFailure("reconciliation did not find the idempotent effect")


def assert_ambiguous_write_reconciles(
    handler: ActionHandler,
    action: Action,
    *,
    idempotency_key: str,
) -> None:
    try:
        handler.execute(action, idempotency_key=idempotency_key)
    except AmbiguousProviderOutcome:
        pass
    else:
        raise ConformanceFailure("fault fixture did not produce an ambiguous outcome")
    reconciled = handler.reconcile(action, idempotency_key=idempotency_key)
    if reconciled.certainty != "confirmed" or reconciled.external_id is None:
        raise ConformanceFailure("ambiguous write did not reconcile to one confirmed effect")


def assert_compensation(handler: CompensationHandler, lease: LeasedCompensation) -> None:
    policy = handler.policy(lease)
    if not policy.allowed:
        raise ConformanceFailure("compensation fixture was denied by policy")
    if not handler.preconditions_hold(lease):
        raise ConformanceFailure("compensation precondition unexpectedly failed")
    first = handler.compensate(lease)
    second = handler.compensate(lease)
    if first.external_id != second.external_id:
        raise ConformanceFailure("compensation idempotency key produced different effects")
    verified, evidence = handler.verify(lease)
    if not verified or not evidence:
        raise ConformanceFailure("compensation did not verify from provider state")


def assert_verifier(
    verifier: OutcomeVerifier,
    request: VerificationRequest,
    *,
    expected_status: VerificationStatus,
) -> None:
    result = verifier.verify(request)
    if result.status != expected_status:
        raise ConformanceFailure(f"verifier returned {result.status}, expected {expected_status}")
    if result.checked_at.tzinfo is None:
        raise ConformanceFailure("verifier timestamp is not timezone-aware")
    if not result.evidence:
        raise ConformanceFailure("verifier returned no evidence")


__all__ = [
    "ConformanceFailure",
    "assert_action_idempotency",
    "assert_ambiguous_write_reconciles",
    "assert_compensation",
    "assert_manifest_contract",
    "assert_preflight_determinism",
    "assert_verifier",
]
