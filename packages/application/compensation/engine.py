"""Narrow Phase 4 compensation boundary exercised by Property Operations."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal, Protocol

from packages.core import ActionDependency, ExternalEffect


@dataclass(frozen=True, slots=True)
class CompensationPolicyResult:
    allowed: bool
    rule_id: str
    reason: str


@dataclass(frozen=True, slots=True)
class LeasedCompensation:
    compensation_id: str
    workspace_id: str
    transaction_id: str
    effect: ExternalEffect
    compensating_action_id: str
    attempt_no: int
    idempotency_key: str
    lease_owner: str
    mode: Literal["execute", "reconcile"]


@dataclass(frozen=True, slots=True)
class CompensationProviderResult:
    external_id: str
    data: dict[str, object]


@dataclass(frozen=True, slots=True)
class CompensationRunResult:
    status: str
    transaction_id: str | None = None
    compensation_id: str | None = None
    residual_effects: int = 0


class CompensationHandler(Protocol):
    def policy(self, lease: LeasedCompensation) -> CompensationPolicyResult: ...

    def preconditions_hold(self, lease: LeasedCompensation) -> bool: ...

    def compensate(self, lease: LeasedCompensation) -> CompensationProviderResult: ...

    def verify(self, lease: LeasedCompensation) -> tuple[bool, dict[str, object]]: ...


class CompensationStore(Protocol):
    def lease_next_compensation(
        self,
        *,
        workspace_id: str,
        transaction_id: str,
        worker_id: str,
        now: datetime,
        lease_for: timedelta,
    ) -> LeasedCompensation | None: ...

    def record_compensation_policy_denied(
        self,
        lease: LeasedCompensation,
        policy: CompensationPolicyResult,
        *,
        now: datetime,
    ) -> int: ...

    def record_compensation_precondition_failed(
        self, lease: LeasedCompensation, *, now: datetime
    ) -> int: ...

    def record_compensation_failed(
        self, lease: LeasedCompensation, error: Exception, *, now: datetime
    ) -> int: ...

    def record_compensation_succeeded(
        self,
        lease: LeasedCompensation,
        provider_result: CompensationProviderResult,
        evidence: dict[str, object],
        *,
        now: datetime,
    ) -> tuple[str, int]: ...


def reverse_compensation_order(
    action_ids: tuple[str, ...],
    dependencies: tuple[ActionDependency, ...],
) -> tuple[str, ...]:
    """Return reverse topological order for the compensable action subset."""

    selected = set(action_ids)
    nodes = selected | {
        action_id
        for dependency in dependencies
        for action_id in (dependency.action_id, dependency.depends_on_action_id)
    }
    parents: dict[str, set[str]] = {action_id: set() for action_id in nodes}
    children: dict[str, set[str]] = {action_id: set() for action_id in nodes}
    for dependency in dependencies:
        parents[dependency.action_id].add(dependency.depends_on_action_id)
        children[dependency.depends_on_action_id].add(dependency.action_id)
    ready = sorted(action_id for action_id, values in parents.items() if not values)
    ordered: list[str] = []
    while ready:
        current = ready.pop(0)
        ordered.append(current)
        for child in sorted(children[current]):
            parents[child].discard(current)
            if not parents[child] and child not in ordered and child not in ready:
                ready.append(child)
                ready.sort()
    if len(ordered) != len(nodes):
        raise ValueError("compensation dependency graph contains a cycle")
    return tuple(action_id for action_id in reversed(ordered) if action_id in selected)


def run_compensation_once(
    store: CompensationStore,
    handler: CompensationHandler,
    *,
    workspace_id: str,
    transaction_id: str,
    worker_id: str,
    now: datetime,
    lease_for: timedelta = timedelta(seconds=30),
) -> CompensationRunResult:
    if now.tzinfo is None:
        raise ValueError("compensation time must be timezone-aware")
    lease = store.lease_next_compensation(
        workspace_id=workspace_id,
        transaction_id=transaction_id,
        worker_id=worker_id,
        now=now,
        lease_for=lease_for,
    )
    if lease is None:
        return CompensationRunResult("idle", transaction_id)
    policy = handler.policy(lease)
    if not policy.allowed:
        residuals = store.record_compensation_policy_denied(lease, policy, now=now)
        return CompensationRunResult(
            "manual_review", transaction_id, lease.compensation_id, residuals
        )
    if not handler.preconditions_hold(lease):
        residuals = store.record_compensation_precondition_failed(lease, now=now)
        return CompensationRunResult(
            "manual_review", transaction_id, lease.compensation_id, residuals
        )
    try:
        if lease.mode == "reconcile":
            verified, evidence = handler.verify(lease)
            if verified:
                provider_result = CompensationProviderResult(
                    external_id=lease.effect.external_id or lease.compensation_id,
                    data={"reconciled": True},
                )
            else:
                provider_result = handler.compensate(lease)
                verified, evidence = handler.verify(lease)
        else:
            provider_result = handler.compensate(lease)
            verified, evidence = handler.verify(lease)
    except Exception as error:
        residuals = store.record_compensation_failed(lease, error, now=now)
        return CompensationRunResult(
            "manual_review", transaction_id, lease.compensation_id, residuals
        )
    if not verified:
        residuals = store.record_compensation_failed(
            lease,
            RuntimeError("compensation outcome verification failed"),
            now=now,
        )
        return CompensationRunResult(
            "manual_review", transaction_id, lease.compensation_id, residuals
        )
    state, residuals = store.record_compensation_succeeded(
        lease,
        provider_result,
        evidence,
        now=now,
    )
    return CompensationRunResult(state.lower(), transaction_id, lease.compensation_id, residuals)


__all__ = [
    "CompensationHandler",
    "CompensationPolicyResult",
    "CompensationProviderResult",
    "CompensationRunResult",
    "CompensationStore",
    "LeasedCompensation",
    "reverse_compensation_order",
    "run_compensation_once",
]
