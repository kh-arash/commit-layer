"""Small durable-worker application boundary for Phase 3."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Literal, Protocol

from packages.core import Action, ExecutionAttempt


class AmbiguousProviderOutcome(RuntimeError):
    """The provider may have committed an effect although the response was lost."""


class TransientProviderError(RuntimeError):
    """The provider definitely did not accept the write and a bounded retry is safe."""


class WorkerCrash(RuntimeError):
    """Deterministic crash injection used by the Phase 3 reliability suite."""


@dataclass(frozen=True, slots=True)
class ProviderEffect:
    external_id: str
    effect_type: str
    observed_version: str | None
    data: dict[str, object]


@dataclass(frozen=True, slots=True)
class ReconciliationResult:
    certainty: Literal["confirmed", "probable", "absent", "unknown"]
    external_id: str | None = None
    effect_type: str = "unknown"
    observed_version: str | None = None
    data: dict[str, object] | None = None


@dataclass(frozen=True, slots=True)
class LeasedAction:
    outbox_id: int
    workspace_id: str
    transaction_id: str
    action: Action
    attempt: ExecutionAttempt
    mode: Literal["execute", "reconcile"]


class ActionHandler(Protocol):
    def preconditions_hold(self, action: Action) -> bool: ...

    def execute(self, action: Action, *, idempotency_key: str) -> ProviderEffect: ...

    def reconcile(self, action: Action, *, idempotency_key: str) -> ReconciliationResult: ...


class ExecutionStore(Protocol):
    def lease_next(
        self, *, worker_id: str, now: datetime, lease_for: timedelta
    ) -> LeasedAction | None: ...

    def record_confirmed(
        self, lease: LeasedAction, effect: ProviderEffect, *, now: datetime
    ) -> Literal["confirmed", "manual_review"]: ...

    def record_absent_and_retry(
        self, lease: LeasedAction, result: ReconciliationResult, *, now: datetime
    ) -> bool: ...

    def record_unknown(
        self, lease: LeasedAction, result: ReconciliationResult, *, now: datetime
    ) -> None: ...

    def record_precondition_failure(self, lease: LeasedAction, *, now: datetime) -> None: ...

    def schedule_transient_retry(
        self, lease: LeasedAction, error: Exception, *, now: datetime
    ) -> None: ...


@dataclass(frozen=True, slots=True)
class WorkerResult:
    status: str
    transaction_id: str | None = None
    action_id: str | None = None
    certainty: str | None = None


def run_worker_once(
    store: ExecutionStore,
    handler: ActionHandler,
    *,
    worker_id: str,
    now: datetime,
    lease_for: timedelta = timedelta(seconds=30),
    crash_at: str | None = None,
) -> WorkerResult:
    """Lease and process one action without ever blindly retrying ambiguity."""

    if now.tzinfo is None:
        raise ValueError("worker time must be timezone-aware")
    lease = store.lease_next(worker_id=worker_id, now=now, lease_for=lease_for)
    if lease is None:
        return WorkerResult("idle")
    if crash_at == "before_provider_call":
        raise WorkerCrash("injected crash before provider call")
    if lease.mode == "reconcile":
        return _reconcile(store, handler, lease, now=now)
    if not handler.preconditions_hold(lease.action):
        store.record_precondition_failure(lease, now=now)
        return WorkerResult("manual_review", lease.transaction_id, lease.action.action_id, "absent")
    try:
        effect = handler.execute(
            lease.action,
            idempotency_key=lease.attempt.idempotency_key,
        )
    except AmbiguousProviderOutcome:
        return _reconcile(store, handler, lease, now=now)
    except TransientProviderError as error:
        store.schedule_transient_retry(lease, error, now=now)
        return WorkerResult("retry_scheduled", lease.transaction_id, lease.action.action_id)
    if crash_at == "after_provider_call":
        raise WorkerCrash("injected crash after provider call")
    completion = store.record_confirmed(lease, effect, now=now)
    if crash_at == "after_local_commit":
        raise WorkerCrash("injected crash after local commit")
    return WorkerResult(
        completion,
        lease.transaction_id,
        lease.action.action_id,
        "confirmed" if completion == "confirmed" else "probable",
    )


def _reconcile(
    store: ExecutionStore,
    handler: ActionHandler,
    lease: LeasedAction,
    *,
    now: datetime,
) -> WorkerResult:
    result = handler.reconcile(
        lease.action,
        idempotency_key=lease.attempt.idempotency_key,
    )
    if result.certainty == "confirmed" and result.external_id is not None:
        completion = store.record_confirmed(
            replace(lease, mode="reconcile"),
            ProviderEffect(
                external_id=result.external_id,
                effect_type=result.effect_type,
                observed_version=result.observed_version,
                data=result.data or {},
            ),
            now=now,
        )
        return WorkerResult(
            "reconciled" if completion == "confirmed" else "manual_review",
            lease.transaction_id,
            lease.action.action_id,
            "confirmed" if completion == "confirmed" else "probable",
        )
    if result.certainty == "absent":
        retry_scheduled = store.record_absent_and_retry(lease, result, now=now)
        return WorkerResult(
            "retry_scheduled" if retry_scheduled else "manual_review",
            lease.transaction_id,
            lease.action.action_id,
            "absent",
        )
    store.record_unknown(lease, result, now=now)
    return WorkerResult(
        "manual_review", lease.transaction_id, lease.action.action_id, result.certainty
    )


__all__ = [
    "ActionHandler",
    "AmbiguousProviderOutcome",
    "ExecutionStore",
    "LeasedAction",
    "ProviderEffect",
    "ReconciliationResult",
    "TransientProviderError",
    "WorkerCrash",
    "WorkerResult",
    "run_worker_once",
]
