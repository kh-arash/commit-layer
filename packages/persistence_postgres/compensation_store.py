"""Durable reverse-order compensation state for Phase 4."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from packages.application.compensation import (
    CompensationPolicyResult,
    CompensationProviderResult,
    LeasedCompensation,
    reverse_compensation_order,
)
from packages.core import ActionDependency, ExternalEffect
from packages.core.canonical import digest

from ._common import LogicalRetryConflict, PersistenceConflict, RepositoryBase, StaleVersion, aware
from .models import (
    ActionDependencyRow,
    ActionRow,
    CompensationRow,
    ExternalEffectRow,
    TransactionRow,
)


class CompensationStore(RepositoryBase):
    def request_compensation(
        self,
        *,
        workspace_id: str,
        transaction_id: str,
        idempotency_key: str,
        expected_version: int,
        compensators: dict[str, str],
        reason: str,
        now: datetime,
    ) -> int:
        aware(now)
        if not idempotency_key or not reason:
            raise PersistenceConflict("compensation idempotency key and reason are required")
        with self._factory.begin() as session:
            transaction = self._locked_transaction(session, workspace_id, transaction_id)
            if transaction.compensation_idempotency_key is not None:
                if transaction.compensation_idempotency_key != idempotency_key:
                    raise LogicalRetryConflict(
                        "logical compensation retry used a different idempotency key"
                    )
                return len(
                    session.scalars(
                        select(CompensationRow).where(
                            CompensationRow.workspace_id == workspace_id,
                            CompensationRow.transaction_id == transaction_id,
                        )
                    ).all()
                )
            if transaction.version != expected_version:
                raise StaleVersion(
                    f"expected transaction version {expected_version}, found {transaction.version}"
                )
            if transaction.state not in {"MANUAL_REVIEW", "VERIFICATION_FAILED"}:
                raise PersistenceConflict(
                    "compensation requires a contained partial failure or failed verification"
                )
            pairs = session.execute(
                select(ExternalEffectRow, ActionRow)
                .join(ActionRow, ActionRow.id == ExternalEffectRow.action_id)
                .where(
                    ExternalEffectRow.workspace_id == workspace_id,
                    ExternalEffectRow.transaction_id == transaction_id,
                    ExternalEffectRow.certainty == "confirmed",
                )
            ).all()
            candidate_by_action = {
                action.id: (effect, action, compensators[effect.effect_type])
                for effect, action in pairs
                if action.reversibility == "compensable" and effect.effect_type in compensators
            }
            dependencies = tuple(
                ActionDependency(
                    action_id=row.action_id,
                    depends_on_action_id=row.depends_on_action_id,
                )
                for row in session.scalars(
                    select(ActionDependencyRow).where(
                        ActionDependencyRow.workspace_id == workspace_id,
                        ActionDependencyRow.transaction_id == transaction_id,
                    )
                ).all()
            )
            ordered_action_ids = reverse_compensation_order(
                tuple(candidate_by_action), dependencies
            )
            for sequence_no, action_id in enumerate(ordered_action_ids, start=1):
                effect, _action, compensating_action_id = candidate_by_action[action_id]
                stable_key = digest(
                    {
                        "workspace_id": workspace_id,
                        "external_effect_id": effect.id,
                        "compensating_action_id": compensating_action_id,
                    }
                )
                session.add(
                    CompensationRow(
                        id=f"{effect.id}:compensation:1",
                        workspace_id=workspace_id,
                        transaction_id=transaction_id,
                        external_effect_id=effect.id,
                        compensating_action_id=compensating_action_id,
                        sequence_no=sequence_no,
                        attempt_no=1,
                        state="PENDING",
                        reason=reason,
                        idempotency_key=stable_key,
                        policy_decision="pending",
                        precondition_status="pending",
                        provider_external_id=None,
                        verification_status="pending",
                        verification_evidence_json={},
                        residual_effect=True,
                        lease_owner=None,
                        lease_expires_at=None,
                        created_at=now,
                        updated_at=now,
                        version=1,
                    )
                )
            transaction.compensation_idempotency_key = idempotency_key
            transaction.state = "COMPENSATING" if ordered_action_ids else "MANUAL_REVIEW"
            transaction.updated_at = now
            transaction.version += 1
            self._append_event(
                session,
                transaction,
                "COMPENSATION_REQUESTED",
                {
                    "candidate_count": len(ordered_action_ids),
                    "reason": reason,
                    "residual_effects_visible": True,
                },
                now,
            )
            return len(ordered_action_ids)

    def lease_next_compensation(
        self,
        *,
        workspace_id: str,
        transaction_id: str,
        worker_id: str,
        now: datetime,
        lease_for: timedelta,
    ) -> LeasedCompensation | None:
        aware(now)
        if not worker_id or lease_for <= timedelta(0):
            raise ValueError("compensation worker and positive lease are required")
        with self._factory.begin() as session:
            transaction = self._locked_transaction(session, workspace_id, transaction_id)
            if transaction.state != "COMPENSATING":
                return None
            row = session.scalar(
                select(CompensationRow)
                .where(
                    CompensationRow.workspace_id == workspace_id,
                    CompensationRow.transaction_id == transaction_id,
                    CompensationRow.state != "COMPENSATED",
                )
                .order_by(CompensationRow.sequence_no)
                .with_for_update()
                .limit(1)
            )
            if row is None or row.state == "MANUAL_REVIEW":
                return None
            mode: Literal["execute", "reconcile"] = "execute"
            if row.state == "STARTED":
                if row.lease_expires_at is not None and row.lease_expires_at > now:
                    return None
                mode = "reconcile"
            elif row.state != "PENDING":
                raise PersistenceConflict("compensation row has an invalid leasable state")
            row.state = "STARTED"
            row.lease_owner = worker_id
            row.lease_expires_at = now + lease_for
            row.updated_at = now
            row.version += 1
            effect = session.get(ExternalEffectRow, row.external_effect_id)
            if effect is None:
                raise PersistenceConflict("compensation external effect is missing")
            return LeasedCompensation(
                compensation_id=row.id,
                workspace_id=workspace_id,
                transaction_id=transaction_id,
                effect=_effect_from_row(effect),
                compensating_action_id=row.compensating_action_id,
                attempt_no=row.attempt_no,
                idempotency_key=row.idempotency_key,
                lease_owner=worker_id,
                mode=mode,
            )

    def record_compensation_policy_denied(
        self,
        lease: LeasedCompensation,
        policy: CompensationPolicyResult,
        *,
        now: datetime,
    ) -> int:
        with self._factory.begin() as session:
            row, transaction = self._locked_compensation(session, lease)
            row.policy_decision = "denied"
            return self._record_compensation_manual(
                session,
                row,
                transaction,
                event_type="COMPENSATION_POLICY_DENIED",
                reason=f"{policy.rule_id}: {policy.reason}",
                now=now,
            )

    def record_compensation_precondition_failed(
        self, lease: LeasedCompensation, *, now: datetime
    ) -> int:
        with self._factory.begin() as session:
            row, transaction = self._locked_compensation(session, lease)
            row.policy_decision = "allow"
            row.precondition_status = "failed"
            return self._record_compensation_manual(
                session,
                row,
                transaction,
                event_type="COMPENSATION_PRECONDITION_FAILED",
                reason="current provider state makes cancellation unsafe",
                now=now,
            )

    def record_compensation_failed(
        self, lease: LeasedCompensation, error: Exception, *, now: datetime
    ) -> int:
        with self._factory.begin() as session:
            row, transaction = self._locked_compensation(session, lease)
            row.policy_decision = "allow"
            row.precondition_status = "passed"
            row.verification_status = "failed"
            return self._record_compensation_manual(
                session,
                row,
                transaction,
                event_type="COMPENSATION_FAILED",
                reason=type(error).__name__,
                now=now,
            )

    def record_compensation_succeeded(
        self,
        lease: LeasedCompensation,
        provider_result: CompensationProviderResult,
        evidence: dict[str, object],
        *,
        now: datetime,
    ) -> tuple[str, int]:
        with self._factory.begin() as session:
            row, transaction = self._locked_compensation(session, lease)
            row.state = "COMPENSATED"
            row.policy_decision = "allow"
            row.precondition_status = "passed"
            row.provider_external_id = provider_result.external_id
            row.verification_status = "passed"
            row.verification_evidence_json = evidence
            row.residual_effect = False
            row.lease_owner = None
            row.lease_expires_at = None
            row.updated_at = now
            row.version += 1
            self._append_event(
                session,
                transaction,
                "EXTERNAL_EFFECT_COMPENSATED",
                {
                    "compensation_id": row.id,
                    "external_effect_id": row.external_effect_id,
                    "compensating_action_id": row.compensating_action_id,
                    "verified_separately": True,
                },
                now,
            )
            remaining = session.scalar(
                select(CompensationRow.id)
                .where(
                    CompensationRow.workspace_id == lease.workspace_id,
                    CompensationRow.transaction_id == lease.transaction_id,
                    CompensationRow.state != "COMPENSATED",
                )
                .limit(1)
            )
            residuals = self._residual_count(session, lease.workspace_id, lease.transaction_id)
            if remaining is None:
                transaction.state = "COMPENSATED" if residuals == 0 else "MANUAL_REVIEW"
                self._append_event(
                    session,
                    transaction,
                    "COMPENSATION_COMPLETED",
                    {
                        "residual_effect_count": residuals,
                        "fully_rolled_back": False,
                        "business_mitigation_complete": residuals == 0,
                    },
                    now,
                )
            transaction.updated_at = now
            transaction.version += 1
            return transaction.state, residuals

    def _locked_compensation(
        self, session: Session, lease: LeasedCompensation
    ) -> tuple[CompensationRow, TransactionRow]:
        row = session.scalar(
            select(CompensationRow)
            .where(
                CompensationRow.workspace_id == lease.workspace_id,
                CompensationRow.id == lease.compensation_id,
            )
            .with_for_update()
        )
        transaction = self._locked_transaction(session, lease.workspace_id, lease.transaction_id)
        if row is None:
            raise PersistenceConflict("compensation row is missing")
        if row.lease_owner != lease.lease_owner:
            raise PersistenceConflict("compensation lease is stale")
        return row, transaction

    def _record_compensation_manual(
        self,
        session: Session,
        row: CompensationRow,
        transaction: TransactionRow,
        *,
        event_type: str,
        reason: str,
        now: datetime,
    ) -> int:
        row.state = "MANUAL_REVIEW"
        row.reason = reason
        row.residual_effect = True
        row.lease_owner = None
        row.lease_expires_at = None
        row.updated_at = now
        row.version += 1
        transaction.state = "MANUAL_REVIEW"
        transaction.updated_at = now
        transaction.version += 1
        residuals = self._residual_count(session, row.workspace_id, row.transaction_id)
        self._append_event(
            session,
            transaction,
            event_type,
            {
                "compensation_id": row.id,
                "reason": reason,
                "residual_effect_count": residuals,
            },
            now,
        )
        return residuals

    @staticmethod
    def _residual_count(session: Session, workspace_id: str, transaction_id: str) -> int:
        pairs = session.execute(
            select(ExternalEffectRow, ActionRow)
            .join(ActionRow, ActionRow.id == ExternalEffectRow.action_id)
            .where(
                ExternalEffectRow.workspace_id == workspace_id,
                ExternalEffectRow.transaction_id == transaction_id,
                ExternalEffectRow.certainty.in_(("confirmed", "probable", "unknown")),
            )
        ).all()
        compensation_by_effect = {
            row.external_effect_id: row
            for row in session.scalars(
                select(CompensationRow).where(
                    CompensationRow.workspace_id == workspace_id,
                    CompensationRow.transaction_id == transaction_id,
                )
            ).all()
        }
        residuals = 0
        for effect, action in pairs:
            if effect.certainty != "confirmed" or action.reversibility in {
                "irreversible",
                "unknown",
            }:
                residuals += 1
            elif action.reversibility == "compensable":
                compensation = compensation_by_effect.get(effect.id)
                if compensation is None or compensation.state != "COMPENSATED":
                    residuals += 1
        return residuals


def _effect_from_row(row: ExternalEffectRow) -> ExternalEffect:
    return ExternalEffect(
        effect_id=row.id,
        transaction_id=row.transaction_id,
        action_id=row.action_id.split(":action:", 1)[1],
        attempt_id=row.attempt_id,
        connector_name=row.connector_name,
        external_id=row.external_id,
        effect_type=row.effect_type,
        certainty=row.certainty,
        idempotency_key=row.idempotency_key,
        observed_version=row.observed_version,
        data=row.effect_json,
        first_seen_at=row.first_seen_at,
    )


__all__ = ["CompensationStore"]
