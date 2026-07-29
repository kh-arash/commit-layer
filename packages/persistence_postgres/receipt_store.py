"""Hash-linked audit validation and unsigned receipt persistence for Phase 4."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from packages.application.receipt import receipt_digest, validate_receipt
from packages.core.canonical import digest

from ._common import PersistenceConflict, RepositoryBase, StaleVersion, aware, client_action_id
from .models import (
    ActionRow,
    ApprovalRow,
    AuditEventRow,
    ChangeSetRow,
    CompensationRow,
    ExternalEffectRow,
    IntentRevisionRow,
    ReceiptRow,
    TransactionRow,
    VerificationRow,
)


class ReceiptStore(RepositoryBase):
    def issue_receipt(
        self,
        *,
        workspace_id: str,
        transaction_id: str,
        expected_version: int,
        now: datetime,
    ) -> dict[str, Any]:
        aware(now)
        with self._factory.begin() as session:
            transaction = self._locked_transaction(session, workspace_id, transaction_id)
            existing = session.scalar(
                select(ReceiptRow).where(
                    ReceiptRow.workspace_id == workspace_id,
                    ReceiptRow.transaction_id == transaction_id,
                )
            )
            if existing is not None:
                return _receipt_row_view(existing)
            if transaction.version != expected_version:
                raise StaleVersion(
                    f"expected transaction version {expected_version}, found {transaction.version}"
                )
            if transaction.state not in {"VERIFIED", "COMPENSATED", "MANUAL_REVIEW"}:
                raise PersistenceConflict("receipt requires a terminal Phase 4 outcome")
            summary = self._artifact_summary(session, transaction)
            artifact_digest = digest(summary)
            terminal_event = self._append_event(
                session,
                transaction,
                "RECEIPT_FINALIZED",
                {
                    "artifact_digest": artifact_digest,
                    "signature_present": False,
                    "coverage_limitations_declared": True,
                },
                now,
            )
            canonical = {
                **summary,
                "artifact_digest": artifact_digest,
                "root_event_hash": terminal_event.event_hash,
                "covered_event_count": terminal_event.sequence,
            }
            stored_digest = receipt_digest(canonical)
            receipt = ReceiptRow(
                id=f"{transaction_id}:receipt",
                workspace_id=workspace_id,
                transaction_id=transaction_id,
                canonical_json=canonical,
                root_event_hash=terminal_event.event_hash,
                digest=stored_digest,
                issued_at=now,
            )
            session.add(receipt)
            transaction.updated_at = now
            transaction.version += 1
            session.flush()
            return _receipt_row_view(receipt)

    def receipt_view(self, workspace_id: str, transaction_id: str) -> dict[str, Any]:
        with self._factory() as session:
            row = session.scalar(
                select(ReceiptRow).where(
                    ReceiptRow.workspace_id == workspace_id,
                    ReceiptRow.transaction_id == transaction_id,
                )
            )
            if row is None:
                raise PersistenceConflict("receipt not found in workspace")
            return _receipt_row_view(row)

    def validate_stored_receipt(self, workspace_id: str, transaction_id: str) -> bool:
        with self._factory() as session:
            receipt = session.scalar(
                select(ReceiptRow).where(
                    ReceiptRow.workspace_id == workspace_id,
                    ReceiptRow.transaction_id == transaction_id,
                )
            )
            if receipt is None:
                raise PersistenceConflict("receipt not found in workspace")
            events = _event_views(
                session.scalars(
                    select(AuditEventRow)
                    .where(
                        AuditEventRow.workspace_id == workspace_id,
                        AuditEventRow.transaction_id == transaction_id,
                    )
                    .order_by(AuditEventRow.sequence)
                ).all()
            )
            return validate_receipt(receipt.canonical_json, receipt.digest, events)

    def _artifact_summary(self, session: Session, transaction: TransactionRow) -> dict[str, Any]:
        intent = session.get(IntentRevisionRow, transaction.intent_revision_id)
        change_set = session.scalar(
            select(ChangeSetRow).where(
                ChangeSetRow.workspace_id == transaction.workspace_id,
                ChangeSetRow.transaction_id == transaction.id,
            )
        )
        if intent is None or change_set is None:
            raise PersistenceConflict("receipt artifacts are incomplete")
        actions = session.scalars(
            select(ActionRow)
            .where(
                ActionRow.workspace_id == transaction.workspace_id,
                ActionRow.transaction_id == transaction.id,
            )
            .order_by(ActionRow.client_action_id)
        ).all()
        effects = session.scalars(
            select(ExternalEffectRow)
            .where(
                ExternalEffectRow.workspace_id == transaction.workspace_id,
                ExternalEffectRow.transaction_id == transaction.id,
            )
            .order_by(ExternalEffectRow.id)
        ).all()
        compensations = session.scalars(
            select(CompensationRow)
            .where(
                CompensationRow.workspace_id == transaction.workspace_id,
                CompensationRow.transaction_id == transaction.id,
            )
            .order_by(CompensationRow.sequence_no)
        ).all()
        verifications = session.scalars(
            select(VerificationRow)
            .where(
                VerificationRow.workspace_id == transaction.workspace_id,
                VerificationRow.transaction_id == transaction.id,
            )
            .order_by(VerificationRow.checked_at)
        ).all()
        approvals = session.scalars(
            select(ApprovalRow)
            .where(
                ApprovalRow.workspace_id == transaction.workspace_id,
                ApprovalRow.transaction_id == transaction.id,
            )
            .order_by(ApprovalRow.created_at)
        ).all()
        compensation_by_effect = {row.external_effect_id: row for row in compensations}
        action_by_id = {row.id: row for row in actions}
        residual_effects = []
        for effect in effects:
            action = action_by_id[effect.action_id]
            compensation = compensation_by_effect.get(effect.id)
            residual = effect.certainty in {"probable", "unknown"} or (
                transaction.state == "MANUAL_REVIEW"
                and effect.certainty == "confirmed"
                and (
                    action.reversibility in {"irreversible", "unknown"}
                    or (
                        action.reversibility == "compensable"
                        and (compensation is None or compensation.state != "COMPENSATED")
                    )
                )
            )
            if residual:
                residual_effects.append(
                    {
                        "effect_id": effect.id,
                        "action_id": client_action_id(effect.action_id),
                        "certainty": effect.certainty,
                        "reversibility": action.reversibility,
                        "external_id": effect.external_id,
                    }
                )
        return {
            "schema_version": "1.0",
            "workspace_id": transaction.workspace_id,
            "transaction_id": transaction.id,
            "terminal_state": transaction.state,
            "enforcement_mode": "enforced",
            "intent_digest": intent.canonical_digest,
            "plan_digest": transaction.plan_digest,
            "change_set_digest": transaction.change_set_digest,
            "policy_bundle_digest": change_set.policy_bundle_digest,
            "connector_versions": sorted(
                {f"{row.connector_name}@{row.connector_version}" for row in actions}
            ),
            "approval_digests": [digest(row.approval_json) for row in approvals],
            "effects": [
                {
                    "effect_id": row.id,
                    "action_id": client_action_id(row.action_id),
                    "certainty": row.certainty,
                    "external_id": row.external_id,
                    "effect_type": row.effect_type,
                    "idempotency_key": row.idempotency_key,
                }
                for row in effects
            ],
            "compensations": [
                {
                    "compensation_id": row.id,
                    "external_effect_id": row.external_effect_id,
                    "state": row.state,
                    "policy_decision": row.policy_decision,
                    "precondition_status": row.precondition_status,
                    "verification_status": row.verification_status,
                    "residual_effect": row.residual_effect,
                }
                for row in compensations
            ],
            "verifications": [
                {
                    "verifier_name": row.verifier_name,
                    "verifier_version": row.verifier_version,
                    "expectation_digest": row.expectation_digest,
                    "status": row.status,
                    "evidence_digest": digest(row.evidence_json),
                }
                for row in verifications
            ],
            "residual_effects": residual_effects,
            "integrity": {
                "algorithm": "SHA-256",
                "signature": None,
                "offline_signature_verification": False,
            },
            "coverage_limitations": [
                "The digest is tamper-evident only while an expected digest is retained "
                "outside altered rows.",
                "A privileged administrator can replace both database evidence and this digest.",
                "The chain does not prove that a connector or provider recorded truthful events.",
                "Physical dispatches and notifications may remain irreversible residual effects.",
            ],
        }


def _event_views(rows: Sequence[AuditEventRow]) -> list[dict[str, Any]]:
    return [
        {
            "transaction_id": row.transaction_id,
            "sequence": row.sequence,
            "event_type": row.event_type,
            "payload": row.payload_json,
            "occurred_at": row.occurred_at.isoformat(),
            "actor_id": row.actor_id,
            "previous_hash": row.previous_hash,
            "event_hash": row.event_hash,
        }
        for row in rows
    ]


def _receipt_row_view(row: ReceiptRow) -> dict[str, Any]:
    return {
        "receipt_id": row.id,
        "transaction_id": row.transaction_id,
        "canonical": row.canonical_json,
        "root_event_hash": row.root_event_hash,
        "digest": row.digest,
        "issued_at": row.issued_at.isoformat(),
        "signature": None,
    }


__all__ = ["ReceiptStore"]
