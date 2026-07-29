"""PostgreSQL leased outbox, attempts, and external-effect ledger."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from packages.application.execution import LeasedAction, ProviderEffect, ReconciliationResult
from packages.core.canonical import digest

from ._common import (
    PersistenceConflict,
    RepositoryBase,
    action_from_json,
    attempt_from_row,
    aware,
)
from .models import (
    ActionDependencyRow,
    ActionRow,
    ExecutionAttemptRow,
    ExternalEffectRow,
    OutboxRow,
    TransactionRow,
)


class WorkerStore(RepositoryBase):
    def lease_next(
        self, *, worker_id: str, now: datetime, lease_for: timedelta
    ) -> LeasedAction | None:
        aware(now)
        if not worker_id or lease_for <= timedelta(0):
            raise ValueError("worker ID and positive lease are required")
        with self._factory.begin() as session:
            outbox = session.scalar(
                select(OutboxRow)
                .where(
                    OutboxRow.event_type == "EXECUTE_ACTION",
                    OutboxRow.processed_at.is_(None),
                    OutboxRow.available_at <= now,
                    or_(
                        OutboxRow.lease_expires_at.is_(None),
                        OutboxRow.lease_expires_at <= now,
                    ),
                )
                .order_by(OutboxRow.id)
                .with_for_update(skip_locked=True)
                .limit(1)
            )
            if outbox is None:
                return None
            action = session.scalar(
                select(ActionRow)
                .where(
                    ActionRow.id == outbox.aggregate_id,
                    ActionRow.workspace_id == outbox.workspace_id,
                )
                .with_for_update()
            )
            if action is None:
                raise PersistenceConflict("outbox action is missing")
            if action.state in {"CONFIRMED", "MANUAL_REVIEW"}:
                outbox.processed_at = now
                outbox.lease_owner = None
                outbox.lease_expires_at = None
                return None
            previous = session.scalar(
                select(ExecutionAttemptRow)
                .where(ExecutionAttemptRow.action_id == action.id)
                .order_by(ExecutionAttemptRow.attempt_no.desc())
                .limit(1)
            )
            mode: Literal["execute", "reconcile"] = "execute"
            if action.state == "EXECUTING" and previous is not None and previous.ended_at is None:
                attempt = previous
                attempt.state = "RECONCILING"
                attempt.lease_owner = worker_id
                mode = "reconcile"
            else:
                attempt_no = 1 if previous is None else previous.attempt_no + 1
                attempt = ExecutionAttemptRow(
                    id=f"{action.id}:attempt:{attempt_no}",
                    workspace_id=action.workspace_id,
                    transaction_id=action.transaction_id,
                    action_id=action.id,
                    attempt_no=attempt_no,
                    state="STARTED",
                    idempotency_key=action.idempotency_key,
                    lease_owner=worker_id,
                    started_at=now,
                    ended_at=None,
                    request_digest=digest(action.action_json),
                    response_metadata_json={},
                    error_class=None,
                )
                session.add(attempt)
            action.state = "EXECUTING"
            action.lease_owner = worker_id
            action.lease_expires_at = now + lease_for
            action.updated_at = now
            action.version += 1
            outbox.lease_owner = worker_id
            outbox.lease_expires_at = now + lease_for
            outbox.attempts += 1
            session.flush()
            return LeasedAction(
                outbox_id=outbox.id,
                workspace_id=action.workspace_id,
                transaction_id=action.transaction_id,
                action=action_from_json(action.action_json),
                attempt=attempt_from_row(attempt),
                mode=mode,
            )

    def record_confirmed(
        self, lease: LeasedAction, effect: ProviderEffect, *, now: datetime
    ) -> Literal["confirmed", "manual_review"]:
        aware(now)
        with self._factory.begin() as session:
            action, attempt, outbox, transaction = self._locked_execution_rows(session, lease)
            existing = self._confirmed_effect(session, action)
            if existing is not None:
                self._record_confirmed_collision(
                    session,
                    action,
                    attempt,
                    outbox,
                    transaction,
                    effect,
                    existing,
                    now,
                )
                return "manual_review"
            candidate = ExternalEffectRow(
                id=f"{attempt.id}:effect:confirmed",
                workspace_id=lease.workspace_id,
                transaction_id=lease.transaction_id,
                action_id=action.id,
                attempt_id=attempt.id,
                connector_name=action.connector_name,
                external_id=effect.external_id,
                effect_type=effect.effect_type,
                certainty="confirmed",
                idempotency_key=action.idempotency_key,
                observed_version=effect.observed_version,
                effect_json=effect.data,
                first_seen_at=now,
            )
            try:
                with session.begin_nested():
                    session.add(candidate)
                    session.flush()
            except IntegrityError:
                existing = self._confirmed_effect(session, action)
                if existing is None:
                    raise
                self._record_confirmed_collision(
                    session,
                    action,
                    attempt,
                    outbox,
                    transaction,
                    effect,
                    existing,
                    now,
                )
                return "manual_review"
            attempt.state = "CONFIRMED"
            attempt.ended_at = now
            attempt.response_metadata_json = {
                "external_id": effect.external_id,
                "effect_type": effect.effect_type,
                "reconciled": lease.mode == "reconcile",
            }
            action.state = "CONFIRMED"
            self._clear_action_lease(action, now)
            outbox.processed_at = now
            outbox.lease_owner = None
            outbox.lease_expires_at = None
            self._append_event(
                session,
                transaction,
                "EXTERNAL_EFFECT_CONFIRMED",
                {
                    "action_id": action.client_action_id,
                    "attempt_id": attempt.id,
                    "external_id": effect.external_id,
                    "idempotency_key": action.idempotency_key,
                    "reconciled": lease.mode == "reconcile",
                },
                now,
            )
            self._schedule_ready_dependents(session, action, now)
            remaining = int(
                session.scalar(
                    select(func.count())
                    .select_from(ActionRow)
                    .where(
                        ActionRow.workspace_id == lease.workspace_id,
                        ActionRow.transaction_id == lease.transaction_id,
                        ActionRow.state != "CONFIRMED",
                    )
                )
                or 0
            )
            if remaining == 0:
                transaction.state = "VERIFYING"
                self._append_event(
                    session,
                    transaction,
                    "PLAN_EXECUTION_COMPLETED",
                    {"formal_verification": "deferred_to_phase_4"},
                    now,
                )
            transaction.updated_at = now
            transaction.version += 1
            return "confirmed"

    def record_absent_and_retry(
        self, lease: LeasedAction, result: ReconciliationResult, *, now: datetime
    ) -> bool:
        aware(now)
        with self._factory.begin() as session:
            action, attempt, outbox, transaction = self._locked_execution_rows(session, lease)
            self._add_effect(session, action, attempt, result, "absent", now)
            attempt.state = "RECONCILED_ABSENT"
            attempt.ended_at = now
            attempt.response_metadata_json = {
                "certainty": "absent",
                "reconciled": True,
            }
            retry_scheduled = attempt.attempt_no < self._max_attempts
            if retry_scheduled:
                action.state = "PENDING"
                outbox.available_at = now
                event_type = "EXTERNAL_EFFECT_ABSENT_RETRY_SCHEDULED"
            else:
                action.state = "MANUAL_REVIEW"
                outbox.processed_at = now
                transaction.state = "MANUAL_REVIEW"
                event_type = "ABSENT_RETRY_LIMIT_REACHED"
            self._clear_action_lease(action, now)
            outbox.lease_owner = None
            outbox.lease_expires_at = None
            transaction.updated_at = now
            transaction.version += 1
            self._append_event(
                session,
                transaction,
                event_type,
                {
                    "action_id": action.client_action_id,
                    "attempt_id": attempt.id,
                    "attempt_no": attempt.attempt_no,
                },
                now,
            )
        return retry_scheduled

    def record_unknown(
        self, lease: LeasedAction, result: ReconciliationResult, *, now: datetime
    ) -> None:
        aware(now)
        certainty = result.certainty if result.certainty in {"probable", "unknown"} else "unknown"
        with self._factory.begin() as session:
            action, attempt, outbox, transaction = self._locked_execution_rows(session, lease)
            self._add_effect(session, action, attempt, result, certainty, now)
            attempt.state = "MANUAL_REVIEW"
            attempt.ended_at = now
            action.state = "MANUAL_REVIEW"
            self._clear_action_lease(action, now)
            outbox.processed_at = now
            outbox.lease_owner = None
            outbox.lease_expires_at = None
            transaction.state = "MANUAL_REVIEW"
            transaction.updated_at = now
            transaction.version += 1
            self._append_event(
                session,
                transaction,
                "EXTERNAL_EFFECT_UNKNOWN",
                {
                    "action_id": action.client_action_id,
                    "attempt_id": attempt.id,
                    "certainty": certainty,
                    "dependents_blocked": True,
                },
                now,
            )

    def record_precondition_failure(self, lease: LeasedAction, *, now: datetime) -> None:
        aware(now)
        with self._factory.begin() as session:
            action, attempt, outbox, transaction = self._locked_execution_rows(session, lease)
            attempt.state = "PRECONDITION_FAILED"
            attempt.ended_at = now
            action.state = "MANUAL_REVIEW"
            self._clear_action_lease(action, now)
            outbox.processed_at = now
            outbox.lease_owner = None
            outbox.lease_expires_at = None
            transaction.state = "MANUAL_REVIEW"
            transaction.updated_at = now
            transaction.version += 1
            self._append_event(
                session,
                transaction,
                "COMMIT_PRECONDITION_FAILED",
                {"action_id": action.client_action_id, "provider_called": False},
                now,
            )

    def schedule_transient_retry(
        self, lease: LeasedAction, error: Exception, *, now: datetime
    ) -> None:
        aware(now)
        with self._factory.begin() as session:
            action, attempt, outbox, transaction = self._locked_execution_rows(session, lease)
            attempt.state = "FAILED_TRANSIENT"
            attempt.ended_at = now
            attempt.error_class = type(error).__name__
            self._clear_action_lease(action, now)
            outbox.lease_owner = None
            outbox.lease_expires_at = None
            if attempt.attempt_no >= self._max_attempts:
                action.state = "MANUAL_REVIEW"
                outbox.processed_at = now
                transaction.state = "MANUAL_REVIEW"
                event_type = "RETRY_LIMIT_REACHED"
            else:
                action.state = "PENDING"
                outbox.available_at = now + timedelta(milliseconds=10)
                event_type = "TRANSIENT_RETRY_SCHEDULED"
            transaction.updated_at = now
            transaction.version += 1
            self._append_event(
                session,
                transaction,
                event_type,
                {
                    "action_id": action.client_action_id,
                    "attempt_no": attempt.attempt_no,
                    "error_class": type(error).__name__,
                },
                now,
            )

    @staticmethod
    def _confirmed_effect(session: Session, action: ActionRow) -> ExternalEffectRow | None:
        return session.scalar(
            select(ExternalEffectRow).where(
                ExternalEffectRow.workspace_id == action.workspace_id,
                ExternalEffectRow.connector_name == action.connector_name,
                ExternalEffectRow.idempotency_key == action.idempotency_key,
                ExternalEffectRow.certainty == "confirmed",
            )
        )

    def _record_confirmed_collision(
        self,
        session: Session,
        action: ActionRow,
        attempt: ExecutionAttemptRow,
        outbox: OutboxRow,
        transaction: TransactionRow,
        effect: ProviderEffect,
        existing: ExternalEffectRow | None,
        now: datetime,
    ) -> None:
        self._add_effect(
            session,
            action,
            attempt,
            ReconciliationResult(
                "probable",
                external_id=effect.external_id,
                effect_type=effect.effect_type,
                observed_version=effect.observed_version,
                data=effect.data,
            ),
            "probable",
            now,
        )
        attempt.state = "MANUAL_REVIEW"
        attempt.ended_at = now
        attempt.error_class = "ConfirmedEffectCollision"
        attempt.response_metadata_json = {
            "external_id": effect.external_id,
            "effect_type": effect.effect_type,
            "confirmed_key_collision": True,
            "winner_effect_id": None if existing is None else existing.id,
        }
        action.state = "MANUAL_REVIEW"
        self._clear_action_lease(action, now)
        outbox.processed_at = now
        outbox.lease_owner = None
        outbox.lease_expires_at = None
        transaction.state = "MANUAL_REVIEW"
        transaction.updated_at = now
        transaction.version += 1
        self._append_event(
            session,
            transaction,
            "CONFIRMED_EFFECT_COLLISION",
            {
                "action_id": action.client_action_id,
                "attempt_id": attempt.id,
                "idempotency_key": action.idempotency_key,
                "winner_effect_id": None if existing is None else existing.id,
                "dependents_blocked": True,
            },
            now,
        )

    def _locked_execution_rows(
        self, session: Session, lease: LeasedAction
    ) -> tuple[ActionRow, ExecutionAttemptRow, OutboxRow, TransactionRow]:
        action = session.scalar(
            select(ActionRow)
            .where(
                ActionRow.workspace_id == lease.workspace_id,
                ActionRow.id == self._action_row_id(lease.transaction_id, lease.action.action_id),
            )
            .with_for_update()
        )
        attempt = session.scalar(
            select(ExecutionAttemptRow)
            .where(
                ExecutionAttemptRow.workspace_id == lease.workspace_id,
                ExecutionAttemptRow.id == lease.attempt.attempt_id,
            )
            .with_for_update()
        )
        outbox = session.scalar(
            select(OutboxRow)
            .where(
                OutboxRow.workspace_id == lease.workspace_id,
                OutboxRow.id == lease.outbox_id,
            )
            .with_for_update()
        )
        transaction = self._locked_transaction(session, lease.workspace_id, lease.transaction_id)
        if action is None or attempt is None or outbox is None:
            raise PersistenceConflict("leased execution rows no longer exist")
        expected_owner = lease.attempt.lease_owner
        if (
            action.lease_owner != expected_owner
            or attempt.lease_owner != expected_owner
            or outbox.lease_owner != expected_owner
        ):
            raise PersistenceConflict("execution lease is stale or owned by another worker")
        return action, attempt, outbox, transaction

    def _schedule_ready_dependents(
        self, session: Session, completed: ActionRow, now: datetime
    ) -> None:
        dependent_ids = session.scalars(
            select(ActionDependencyRow.action_id).where(
                ActionDependencyRow.workspace_id == completed.workspace_id,
                ActionDependencyRow.depends_on_action_id == completed.id,
            )
        ).all()
        for dependent_id in dependent_ids:
            parent_states = session.scalars(
                select(ActionRow.state)
                .join(
                    ActionDependencyRow,
                    ActionDependencyRow.depends_on_action_id == ActionRow.id,
                )
                .where(
                    ActionDependencyRow.workspace_id == completed.workspace_id,
                    ActionDependencyRow.action_id == dependent_id,
                )
            ).all()
            if parent_states and all(state == "CONFIRMED" for state in parent_states):
                dependent = session.get(ActionRow, dependent_id)
                if dependent is not None:
                    self._enqueue_action(session, dependent, now)

    def _enqueue_action(self, session: Session, action: ActionRow, now: datetime) -> None:
        existing = session.scalar(
            select(OutboxRow).where(
                OutboxRow.workspace_id == action.workspace_id,
                OutboxRow.event_type == "EXECUTE_ACTION",
                OutboxRow.dedupe_key == action.id,
            )
        )
        if existing is None:
            session.add(
                OutboxRow(
                    workspace_id=action.workspace_id,
                    aggregate_type="action",
                    aggregate_id=action.id,
                    event_type="EXECUTE_ACTION",
                    dedupe_key=action.id,
                    payload_json={
                        "transaction_id": action.transaction_id,
                        "action_id": action.client_action_id,
                    },
                    available_at=now,
                    lease_owner=None,
                    lease_expires_at=None,
                    processed_at=None,
                    attempts=0,
                )
            )

    @staticmethod
    def _clear_action_lease(action: ActionRow, now: datetime) -> None:
        action.lease_owner = None
        action.lease_expires_at = None
        action.updated_at = now
        action.version += 1

    @staticmethod
    def _add_effect(
        session: Session,
        action: ActionRow,
        attempt: ExecutionAttemptRow,
        result: ReconciliationResult,
        certainty: str,
        now: datetime,
    ) -> None:
        session.add(
            ExternalEffectRow(
                id=f"{attempt.id}:effect:{certainty}",
                workspace_id=action.workspace_id,
                transaction_id=action.transaction_id,
                action_id=action.id,
                attempt_id=attempt.id,
                connector_name=action.connector_name,
                external_id=result.external_id,
                effect_type=result.effect_type,
                certainty=certainty,
                idempotency_key=action.idempotency_key,
                observed_version=result.observed_version,
                effect_json=result.data or {},
                first_seen_at=now,
            )
        )


__all__ = ["WorkerStore"]
