"""Shared repository guards and row conversion."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from packages.application.receipt import hash_event
from packages.core import Action, ExecutionAttempt

from .models import (
    AuditEventRow,
    ExecutionAttemptRow,
    TransactionRow,
    WorkspaceRow,
)
from .tenant import current_workspace


class PersistenceConflict(ValueError):
    """A durable idempotency, workspace, or optimistic-version guard failed."""


class StaleVersion(PersistenceConflict):
    pass


class LogicalRetryConflict(PersistenceConflict):
    pass


class RepositoryBase:
    def __init__(self, factory: sessionmaker[Session], *, max_attempts: int = 3) -> None:
        if max_attempts < 1:
            raise ValueError("max_attempts must be positive")
        self._factory = factory
        self._max_attempts = max_attempts

    def _ensure_workspace(self, session: Session, workspace_id: str, now: datetime) -> None:
        self._assert_workspace_context(workspace_id)
        if not workspace_id:
            raise PersistenceConflict("trusted workspace context is required")
        if session.get(WorkspaceRow, workspace_id) is None:
            session.add(
                WorkspaceRow(
                    id=workspace_id,
                    slug=workspace_id,
                    status="active",
                    created_at=now,
                    updated_at=now,
                    version=1,
                )
            )

    def _locked_transaction(
        self, session: Session, workspace_id: str, transaction_id: str
    ) -> TransactionRow:
        self._assert_workspace_context(workspace_id)
        row = session.scalar(
            select(TransactionRow)
            .where(
                TransactionRow.workspace_id == workspace_id,
                TransactionRow.id == transaction_id,
            )
            .with_for_update()
        )
        if row is None:
            raise PersistenceConflict("transaction not found in workspace")
        return row

    def _require_transaction(
        self, session: Session, workspace_id: str, transaction_id: str
    ) -> TransactionRow:
        self._assert_workspace_context(workspace_id)
        row = session.scalar(
            select(TransactionRow).where(
                TransactionRow.workspace_id == workspace_id,
                TransactionRow.id == transaction_id,
            )
        )
        if row is None:
            raise PersistenceConflict("transaction not found in workspace")
        return row

    @staticmethod
    def _assert_workspace_context(workspace_id: str) -> None:
        trusted = current_workspace()
        if trusted is not None and trusted != workspace_id:
            raise PersistenceConflict("requested workspace differs from trusted context")

    def _append_event(
        self,
        session: Session,
        transaction: TransactionRow,
        event_type: str,
        payload: dict[str, Any],
        occurred_at: datetime,
        *,
        actor_id: str | None = None,
    ) -> AuditEventRow:
        previous = session.scalar(
            select(AuditEventRow)
            .where(
                AuditEventRow.workspace_id == transaction.workspace_id,
                AuditEventRow.transaction_id == transaction.id,
            )
            .order_by(AuditEventRow.sequence.desc())
            .limit(1)
        )
        sequence = 1 if previous is None else previous.sequence + 1
        previous_hash = None if previous is None else previous.event_hash
        material = {
            "transaction_id": transaction.id,
            "sequence": sequence,
            "event_type": event_type,
            "payload": payload,
            "occurred_at": occurred_at.isoformat(),
            "actor_id": actor_id,
        }
        row = AuditEventRow(
            workspace_id=transaction.workspace_id,
            transaction_id=transaction.id,
            sequence=sequence,
            event_type=event_type,
            payload_json=payload,
            occurred_at=occurred_at,
            actor_id=actor_id,
            previous_hash=previous_hash,
            event_hash=hash_event(previous_hash, material),
        )
        session.add(row)
        session.flush()
        return row

    @staticmethod
    def _action_row_id(transaction_id: str, action_id: str) -> str:
        return f"{transaction_id}:action:{action_id}"


def action_from_json(raw: dict[str, Any]) -> Action:
    return Action(
        action_id=str(raw["action_id"]),
        schema_version=str(raw["schema_version"]),
        semantic_type=str(raw["semantic_type"]),
        connector_name=str(raw["connector_name"]),
        connector_version=str(raw["connector_version"]),
        actor_ref=str(raw["actor_ref"]),
        target=dict(raw["target"]),
        input=dict(raw["input"]),
        preconditions=tuple(dict(item) for item in raw.get("preconditions", [])),
        declared_effects=tuple(dict(item) for item in raw.get("declared_effects", [])),
        risk=str(raw.get("risk", "medium")),
        effect_flags=tuple(str(item) for item in raw.get("effect_flags", [])),
        reversibility=str(raw.get("reversibility", "unknown")),
        idempotency=dict(raw.get("idempotency", {})),
        required_evidence=tuple(str(item) for item in raw.get("required_evidence", [])),
        expected_outcome=dict(raw.get("expected_outcome", {})),
    )


def attempt_from_row(row: ExecutionAttemptRow) -> ExecutionAttempt:
    return ExecutionAttempt(
        attempt_id=row.id,
        transaction_id=row.transaction_id,
        action_id=client_action_id(row.action_id),
        attempt_no=row.attempt_no,
        state=row.state,
        idempotency_key=row.idempotency_key,
        lease_owner=row.lease_owner,
        started_at=row.started_at,
        ended_at=row.ended_at,
        request_digest=row.request_digest,
        response_metadata=row.response_metadata_json,
        error_class=row.error_class,
    )


def client_action_id(action_row_id: str) -> str:
    return action_row_id.split(":action:", 1)[1]


def aware(value: datetime) -> None:
    if value.tzinfo is None:
        raise ValueError("persistence timestamps must be timezone-aware")


__all__ = [
    "LogicalRetryConflict",
    "PersistenceConflict",
    "RepositoryBase",
    "StaleVersion",
    "action_from_json",
    "attempt_from_row",
    "aware",
    "client_action_id",
]
