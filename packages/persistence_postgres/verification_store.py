"""Durable synchronous verifier results for Phase 4."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select

from packages.application.verification import VerificationRequest, VerificationResult

from ._common import (
    LogicalRetryConflict,
    PersistenceConflict,
    RepositoryBase,
    StaleVersion,
    aware,
)
from .models import VerificationRow


class VerificationStore(RepositoryBase):
    def record_verification(
        self,
        request: VerificationRequest,
        result: VerificationResult,
        *,
        now: datetime,
    ) -> str:
        aware(now)
        with self._factory.begin() as session:
            transaction = self._locked_transaction(
                session, request.workspace_id, request.transaction_id
            )
            row_id = (
                f"{request.transaction_id}:verification:"
                f"{request.verifier_name}:{request.verifier_version}:"
                f"{request.expectation_digest}"
            )
            key_existing = session.scalar(
                select(VerificationRow).where(
                    VerificationRow.workspace_id == request.workspace_id,
                    VerificationRow.idempotency_key == request.idempotency_key,
                )
            )
            if key_existing is not None:
                if key_existing.id != row_id:
                    raise LogicalRetryConflict(
                        "verification key was reused for a different expectation"
                    )
                return key_existing.status
            existing = session.get(VerificationRow, row_id)
            if existing is not None:
                if existing.idempotency_key != request.idempotency_key:
                    raise PersistenceConflict(
                        "logical verification retry used a different idempotency key"
                    )
                return existing.status
            if transaction.version != request.expected_version:
                raise StaleVersion(
                    f"expected transaction version {request.expected_version}, "
                    f"found {transaction.version}"
                )
            if transaction.state != "VERIFYING":
                raise PersistenceConflict("verification requires a VERIFYING transaction")
            if result.checked_at > request.deadline_at and result.status != "stale":
                raise PersistenceConflict("verifier result exceeded its deadline")
            session.add(
                VerificationRow(
                    id=row_id,
                    workspace_id=request.workspace_id,
                    transaction_id=request.transaction_id,
                    verifier_name=request.verifier_name,
                    verifier_version=request.verifier_version,
                    expectation_digest=request.expectation_digest,
                    idempotency_key=request.idempotency_key,
                    status=result.status,
                    evidence_json=result.evidence,
                    checked_at=result.checked_at,
                    deadline_at=request.deadline_at,
                    created_at=now,
                )
            )
            if result.status == "passed":
                transaction.state = "VERIFIED"
                event_type = "OUTCOME_VERIFIED"
            else:
                transaction.state = "VERIFICATION_FAILED"
                event_type = "OUTCOME_VERIFICATION_FAILED"
            transaction.updated_at = now
            transaction.version += 1
            self._append_event(
                session,
                transaction,
                event_type,
                {
                    "verifier_name": request.verifier_name,
                    "verifier_version": request.verifier_version,
                    "expectation_digest": request.expectation_digest,
                    "status": result.status,
                    "evidence_is_independent_of_execute_response": True,
                    "request_idempotency_key": request.idempotency_key,
                },
                now,
            )
            return result.status


__all__ = ["VerificationStore"]
