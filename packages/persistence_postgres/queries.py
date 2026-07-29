"""Workspace-scoped callback inbox and read models through Phase 4."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import func, select

from packages.core.canonical import digest

from ._common import (
    LogicalRetryConflict,
    PersistenceConflict,
    RepositoryBase,
    aware,
    client_action_id,
)
from .models import (
    ActionRow,
    AuditEventRow,
    CallbackInboxRow,
    CompensationRow,
    ExecutionAttemptRow,
    ExternalEffectRow,
    VerificationRow,
)


class QueryStore(RepositoryBase):
    def record_callback(
        self,
        *,
        workspace_id: str,
        connector_name: str,
        provider_event_id: str,
        transaction_id: str,
        action_id: str,
        idempotency_key: str,
        payload: dict[str, Any],
        signature_valid: bool,
        received_at: datetime,
    ) -> bool:
        aware(received_at)
        if not signature_valid:
            raise PersistenceConflict("callback signature is invalid")
        with self._factory.begin() as session:
            action = session.scalar(
                select(ActionRow).where(
                    ActionRow.workspace_id == workspace_id,
                    ActionRow.connector_name == connector_name,
                    ActionRow.transaction_id == transaction_id,
                    ActionRow.client_action_id == action_id,
                )
            )
            if action is None:
                raise PersistenceConflict("callback action was not found in the workspace")
            if action.idempotency_key != idempotency_key:
                raise LogicalRetryConflict("callback/retry key does not match the logical action")
            existing = session.scalar(
                select(CallbackInboxRow).where(
                    CallbackInboxRow.workspace_id == workspace_id,
                    CallbackInboxRow.connector_name == connector_name,
                    CallbackInboxRow.provider_event_id == provider_event_id,
                )
            )
            if existing is not None:
                return False
            session.add(
                CallbackInboxRow(
                    workspace_id=workspace_id,
                    connector_name=connector_name,
                    provider_event_id=provider_event_id,
                    signature_valid=True,
                    received_at=received_at,
                    payload_digest=digest(payload),
                    processed_at=received_at,
                )
            )
            transaction = self._locked_transaction(session, workspace_id, action.transaction_id)
            self._append_event(
                session,
                transaction,
                "CONNECTOR_CALLBACK_RECORDED",
                {
                    "provider_event_id": provider_event_id,
                    "action_id": action_id,
                    "callback_is_evidence_only": True,
                },
                received_at,
            )
            return True

    def transaction_view(self, workspace_id: str, transaction_id: str) -> dict[str, Any]:
        with self._factory() as session:
            transaction = self._require_transaction(session, workspace_id, transaction_id)
            actions = session.scalars(
                select(ActionRow)
                .where(
                    ActionRow.workspace_id == workspace_id,
                    ActionRow.transaction_id == transaction_id,
                )
                .order_by(ActionRow.client_action_id)
            ).all()
            attempts = session.scalars(
                select(ExecutionAttemptRow)
                .where(
                    ExecutionAttemptRow.workspace_id == workspace_id,
                    ExecutionAttemptRow.transaction_id == transaction_id,
                )
                .order_by(ExecutionAttemptRow.action_id, ExecutionAttemptRow.attempt_no)
            ).all()
            effects = session.scalars(
                select(ExternalEffectRow)
                .where(
                    ExternalEffectRow.workspace_id == workspace_id,
                    ExternalEffectRow.transaction_id == transaction_id,
                )
                .order_by(ExternalEffectRow.first_seen_at, ExternalEffectRow.id)
            ).all()
            compensations = session.scalars(
                select(CompensationRow)
                .where(
                    CompensationRow.workspace_id == workspace_id,
                    CompensationRow.transaction_id == transaction_id,
                )
                .order_by(CompensationRow.sequence_no)
            ).all()
            verifications = session.scalars(
                select(VerificationRow)
                .where(
                    VerificationRow.workspace_id == workspace_id,
                    VerificationRow.transaction_id == transaction_id,
                )
                .order_by(VerificationRow.checked_at)
            ).all()
            action_by_id = {action.id: action for action in actions}
            compensation_by_effect = {
                compensation.external_effect_id: compensation for compensation in compensations
            }
            residual_effects = []
            for effect in effects:
                action = action_by_id[effect.action_id]
                compensation = compensation_by_effect.get(effect.id)
                residual = effect.certainty in {"probable", "unknown"} or (
                    transaction.state in {"MANUAL_REVIEW", "COMPENSATING", "VERIFICATION_FAILED"}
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
                    residual_effects.append(effect.id)
            return {
                "transaction_id": transaction.id,
                "workspace_id": transaction.workspace_id,
                "state": transaction.state,
                "version": transaction.version,
                "plan_digest": transaction.plan_digest,
                "change_set_digest": transaction.change_set_digest,
                "actions": [
                    {
                        "action_id": action.client_action_id,
                        "state": action.state,
                        "idempotency_key": action.idempotency_key,
                    }
                    for action in actions
                ],
                "attempts": [
                    {
                        "attempt_id": attempt.id,
                        "action_id": client_action_id(attempt.action_id),
                        "attempt_no": attempt.attempt_no,
                        "state": attempt.state,
                        "idempotency_key": attempt.idempotency_key,
                        "error_class": attempt.error_class,
                    }
                    for attempt in attempts
                ],
                "effects": [
                    {
                        "effect_id": effect.id,
                        "action_id": client_action_id(effect.action_id),
                        "external_id": effect.external_id,
                        "certainty": effect.certainty,
                        "idempotency_key": effect.idempotency_key,
                        "reversibility": action_by_id[effect.action_id].reversibility,
                        "compensation_state": (
                            compensation_by_effect[effect.id].state
                            if effect.id in compensation_by_effect
                            else None
                        ),
                        "residual": effect.id in residual_effects,
                    }
                    for effect in effects
                ],
                "compensations": [
                    {
                        "compensation_id": row.id,
                        "external_effect_id": row.external_effect_id,
                        "compensating_action_id": row.compensating_action_id,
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
                        "verification_id": row.id,
                        "verifier_name": row.verifier_name,
                        "verifier_version": row.verifier_version,
                        "status": row.status,
                        "expectation_digest": row.expectation_digest,
                    }
                    for row in verifications
                ],
                "residual_effects": residual_effects,
            }

    def timeline(self, workspace_id: str, transaction_id: str) -> list[dict[str, Any]]:
        with self._factory() as session:
            self._require_transaction(session, workspace_id, transaction_id)
            rows = session.scalars(
                select(AuditEventRow)
                .where(
                    AuditEventRow.workspace_id == workspace_id,
                    AuditEventRow.transaction_id == transaction_id,
                )
                .order_by(AuditEventRow.sequence)
            ).all()
            return [
                {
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

    def reliability_metrics(self, workspace_id: str) -> dict[str, float | int]:
        with self._factory() as session:
            attempts = int(
                session.scalar(
                    select(func.count())
                    .select_from(ExecutionAttemptRow)
                    .where(ExecutionAttemptRow.workspace_id == workspace_id)
                )
                or 0
            )
            effects = session.scalars(
                select(ExternalEffectRow).where(ExternalEffectRow.workspace_id == workspace_id)
            ).all()
            uncertain = [
                effect for effect in effects if effect.certainty in {"probable", "unknown"}
            ]
            reconciled = int(
                session.scalar(
                    select(func.count())
                    .select_from(ExecutionAttemptRow)
                    .where(
                        ExecutionAttemptRow.workspace_id == workspace_id,
                        ExecutionAttemptRow.response_metadata_json["reconciled"]
                        .as_boolean()
                        .is_(True),
                    )
                )
                or 0
            )
            return {
                "attempts": attempts,
                "effects": len(effects),
                "confirmed_effects": sum(
                    1 for effect in effects if effect.certainty == "confirmed"
                ),
                "unknown_effects": len(uncertain),
                "unknown_effect_rate": len(uncertain) / len(effects) if effects else 0.0,
                "reconciliation_successes": reconciled,
            }

    def phase4_metrics(self, workspace_id: str) -> dict[str, float | int]:
        with self._factory() as session:
            compensations = session.scalars(
                select(CompensationRow).where(CompensationRow.workspace_id == workspace_id)
            ).all()
            verifications = session.scalars(
                select(VerificationRow).where(VerificationRow.workspace_id == workspace_id)
            ).all()
            successful_compensations = sum(1 for row in compensations if row.state == "COMPENSATED")
            failed_verifications = sum(1 for row in verifications if row.status != "passed")
            return {
                "compensations": len(compensations),
                "successful_compensations": successful_compensations,
                "compensation_success_rate": (
                    successful_compensations / len(compensations) if compensations else 0.0
                ),
                "verifications": len(verifications),
                "failed_verifications": failed_verifications,
                "verification_failure_rate": (
                    failed_verifications / len(verifications) if verifications else 0.0
                ),
            }

    def approval_binding(self, workspace_id: str, transaction_id: str) -> dict[str, Any]:
        from .models import ChangeSetRow, IntentRevisionRow, StateSnapshotRow

        with self._factory() as session:
            transaction = self._require_transaction(session, workspace_id, transaction_id)
            change_set = session.scalar(
                select(ChangeSetRow).where(
                    ChangeSetRow.workspace_id == workspace_id,
                    ChangeSetRow.transaction_id == transaction_id,
                )
            )
            intent = session.get(IntentRevisionRow, transaction.intent_revision_id)
            snapshots = session.scalars(
                select(StateSnapshotRow).where(
                    StateSnapshotRow.workspace_id == workspace_id,
                    StateSnapshotRow.transaction_id == transaction_id,
                )
            ).all()
            if change_set is None or intent is None:
                raise PersistenceConflict("approval artifacts are incomplete")
            return {
                "state": transaction.state,
                "version": transaction.version,
                "intent_digest": intent.canonical_digest,
                "plan_digest": transaction.plan_digest,
                "change_set_digest": transaction.change_set_digest,
                "policy_bundle_digest": change_set.policy_bundle_digest,
                "snapshot_digests": tuple(row.canonical_digest for row in snapshots),
                "required_approvals": tuple(
                    str(item) for item in change_set.change_set_json.get("required_approvals", [])
                ),
                "proposer_id": str(intent.contract_json["actor_id"]),
            }

    def change_set_view(self, workspace_id: str, transaction_id: str) -> dict[str, Any]:
        from .models import ChangeSetRow

        with self._factory() as session:
            row = session.scalar(
                select(ChangeSetRow).where(
                    ChangeSetRow.workspace_id == workspace_id,
                    ChangeSetRow.transaction_id == transaction_id,
                )
            )
            if row is None:
                raise PersistenceConflict("change set not found in workspace")
            return row.change_set_json


__all__ = ["QueryStore"]
