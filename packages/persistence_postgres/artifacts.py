"""Persistence of exact preflight/approval artifacts and idempotent commit requests."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select

from packages.core import Approval, AuditEvent, ChangeSet, StateSnapshot, Transaction
from packages.core.canonical import digest, to_primitive

from ._common import (
    LogicalRetryConflict,
    PersistenceConflict,
    RepositoryBase,
    StaleVersion,
    aware,
)
from .models import (
    ActionDependencyRow,
    ActionRow,
    ActorRow,
    ApprovalRow,
    ChangeSetRow,
    IntentRevisionRow,
    IntentRow,
    OutboxRow,
    PlanRevisionRow,
    StateSnapshotRow,
    TransactionRow,
    WorkspaceQuotaRow,
)


class ArtifactStore(RepositoryBase):
    def persist_preflight(
        self,
        *,
        workspace_id: str,
        client_request_id: str,
        transaction: Transaction,
        change_set: ChangeSet,
        snapshots: tuple[StateSnapshot, ...],
        timeline: tuple[AuditEvent, ...],
        now: datetime,
    ) -> bool:
        """Persist the exact Phase 2 artifacts once under a workspace request key."""

        aware(now)
        with self._factory.begin() as session:
            existing = session.scalar(
                select(TransactionRow).where(
                    TransactionRow.workspace_id == workspace_id,
                    TransactionRow.client_request_id == client_request_id,
                )
            )
            if existing is not None:
                if existing.id != transaction.transaction_id:
                    raise PersistenceConflict("client request ID is already bound")
                return False
            self._ensure_workspace(session, workspace_id, now)
            session.flush()
            quota = session.get(WorkspaceQuotaRow, workspace_id)
            if quota is None:
                quota = WorkspaceQuotaRow(
                    workspace_id=workspace_id,
                    max_actions_per_plan=100,
                    max_open_transactions=1000,
                    max_request_bytes=1_048_576,
                    updated_at=now,
                )
                session.add(quota)
                session.flush()
            action_count = len(transaction.current_plan.actions)
            if action_count > quota.max_actions_per_plan:
                raise PersistenceConflict(
                    f"plan action quota exceeded: {action_count}/{quota.max_actions_per_plan}"
                )
            open_count = session.scalar(
                select(func.count(TransactionRow.id)).where(
                    TransactionRow.workspace_id == workspace_id,
                    TransactionRow.state.not_in(
                        ("VERIFIED", "COMPENSATED", "BLOCKED", "MANUAL_REVIEW")
                    ),
                )
            )
            if (open_count or 0) >= quota.max_open_transactions:
                raise PersistenceConflict("workspace open transaction quota exceeded")
            actor_id = f"{workspace_id}:actor:{transaction.intent.actor_id}"
            if session.get(ActorRow, actor_id) is None:
                session.add(
                    ActorRow(
                        id=actor_id,
                        workspace_id=workspace_id,
                        subject_type="human",
                        issuer="trusted-development-context",
                        subject=transaction.intent.actor_id,
                        attributes_json={},
                        created_at=now,
                        updated_at=now,
                        version=1,
                    )
                )
            session.flush()
            intent_id = f"{transaction.transaction_id}:intent"
            intent_revision_id = f"{intent_id}:1"
            session.add(
                IntentRow(
                    id=intent_id,
                    workspace_id=workspace_id,
                    client_intent_id=f"{client_request_id}:intent",
                    created_by_actor_id=actor_id,
                    current_revision=1,
                    created_at=now,
                    updated_at=now,
                    version=1,
                )
            )
            session.flush()
            session.add(
                IntentRevisionRow(
                    id=intent_revision_id,
                    workspace_id=workspace_id,
                    intent_id=intent_id,
                    revision=1,
                    contract_json=to_primitive(transaction.intent),
                    canonical_digest=transaction.intent.canonical_digest,
                    created_at=now,
                )
            )
            session.flush()
            session.add(
                TransactionRow(
                    id=transaction.transaction_id,
                    workspace_id=workspace_id,
                    intent_revision_id=intent_revision_id,
                    client_request_id=client_request_id,
                    state=transaction.state,
                    current_plan_revision=transaction.current_plan.revision,
                    plan_digest=transaction.current_plan.canonical_digest,
                    change_set_digest=change_set.canonical_digest,
                    commit_idempotency_key=None,
                    compensation_idempotency_key=None,
                    created_at=now,
                    updated_at=now,
                    version=1,
                )
            )
            session.flush()
            plan_id = f"{transaction.transaction_id}:plan:{transaction.current_plan.revision}"
            session.add(
                PlanRevisionRow(
                    id=plan_id,
                    workspace_id=workspace_id,
                    transaction_id=transaction.transaction_id,
                    revision=transaction.current_plan.revision,
                    plan_json=to_primitive(transaction.current_plan),
                    canonical_digest=transaction.current_plan.canonical_digest,
                    created_at=now,
                )
            )
            session.flush()
            for action in transaction.current_plan.actions:
                key = action.idempotency.get("key")
                if not isinstance(key, str) or not key:
                    raise PersistenceConflict(
                        f"action {action.action_id} requires a stable idempotency key"
                    )
                provider_key = digest(
                    {
                        "workspace_id": workspace_id,
                        "connector": action.connector_name,
                        "semantic_type": action.semantic_type,
                        "scope": action.idempotency.get("scope"),
                        "logical_key": key,
                    }
                )
                session.add(
                    ActionRow(
                        id=self._action_row_id(transaction.transaction_id, action.action_id),
                        workspace_id=workspace_id,
                        transaction_id=transaction.transaction_id,
                        plan_revision_id=plan_id,
                        client_action_id=action.action_id,
                        semantic_type=action.semantic_type,
                        schema_version=action.schema_version,
                        connector_name=action.connector_name,
                        connector_version=action.connector_version,
                        target_json=to_primitive(action.target),
                        input_json=to_primitive(action.input),
                        action_json=to_primitive(action),
                        risk=action.risk,
                        reversibility=action.reversibility,
                        effect_flags_json=list(action.effect_flags),
                        idempotency_key=provider_key,
                        state="PENDING",
                        lease_owner=None,
                        lease_expires_at=None,
                        created_at=now,
                        updated_at=now,
                        version=1,
                    )
                )
            session.flush()
            for dependency in transaction.current_plan.dependencies:
                session.add(
                    ActionDependencyRow(
                        action_id=self._action_row_id(
                            transaction.transaction_id, dependency.action_id
                        ),
                        depends_on_action_id=self._action_row_id(
                            transaction.transaction_id, dependency.depends_on_action_id
                        ),
                        workspace_id=workspace_id,
                        transaction_id=transaction.transaction_id,
                    )
                )
            for snapshot in snapshots:
                session.add(
                    StateSnapshotRow(
                        id=f"{transaction.transaction_id}:{snapshot.snapshot_id}",
                        workspace_id=workspace_id,
                        transaction_id=transaction.transaction_id,
                        connector_name=snapshot.connector_name,
                        resource_ref_json=to_primitive(snapshot.resource_ref),
                        resource_version=snapshot.resource_version,
                        observed_at=snapshot.observed_at,
                        expires_at=snapshot.expires_at,
                        snapshot_json=to_primitive(snapshot),
                        canonical_digest=snapshot.canonical_digest,
                    )
                )
            session.add(
                ChangeSetRow(
                    id=f"{transaction.transaction_id}:change-set",
                    workspace_id=workspace_id,
                    transaction_id=transaction.transaction_id,
                    plan_revision_id=plan_id,
                    intent_revision_id=intent_revision_id,
                    policy_bundle_digest=change_set.policy_bundle_digest,
                    change_set_json=to_primitive(change_set),
                    canonical_digest=change_set.canonical_digest,
                    created_at=now,
                )
            )
            persisted_transaction = session.get(TransactionRow, transaction.transaction_id)
            if persisted_transaction is None:
                raise PersistenceConflict("persisted transaction disappeared")
            for event in timeline:
                self._append_event(
                    session,
                    persisted_transaction,
                    event.event_type,
                    to_primitive(event.payload),
                    now,
                    actor_id=transaction.intent.actor_id,
                )
        return True

    def record_approval(
        self,
        *,
        workspace_id: str,
        approval: Approval,
        expected_version: int,
        now: datetime,
    ) -> int:
        aware(now)
        with self._factory.begin() as session:
            row = self._locked_transaction(session, workspace_id, approval.transaction_id)
            if row.change_set_digest != approval.change_set_digest:
                raise PersistenceConflict("approval does not bind the persisted change set")
            if row.plan_digest != approval.plan_digest:
                raise PersistenceConflict("approval does not bind the persisted plan")
            if approval.workspace_id != workspace_id or approval.decision != "approved":
                raise PersistenceConflict("approval workspace or decision is invalid")
            change_set = session.get(ChangeSetRow, f"{approval.transaction_id}:change-set")
            intent = session.get(IntentRevisionRow, row.intent_revision_id)
            snapshot_digests = tuple(
                session.scalars(
                    select(StateSnapshotRow.canonical_digest).where(
                        StateSnapshotRow.workspace_id == workspace_id,
                        StateSnapshotRow.transaction_id == approval.transaction_id,
                    )
                ).all()
            )
            exact_checks = {
                "intent": intent is not None and intent.canonical_digest == approval.intent_digest,
                "policy": change_set is not None
                and change_set.policy_bundle_digest == approval.policy_bundle_digest,
                "snapshots": snapshot_digests == approval.state_snapshot_digests,
                "expiry": approval.issued_at <= now < approval.expires_at,
            }
            failed = sorted(name for name, passed in exact_checks.items() if not passed)
            if failed:
                raise PersistenceConflict(f"approval binding failed: {failed}")
            existing = session.get(
                ApprovalRow,
                f"{approval.transaction_id}:approval:{approval.nonce}",
            )
            if existing is not None:
                return row.version
            if row.version != expected_version:
                raise StaleVersion(
                    f"expected transaction version {expected_version}, found {row.version}"
                )
            if row.state != "AWAITING_APPROVAL":
                raise PersistenceConflict("approval cannot transition the persisted transaction")
            session.add(
                ApprovalRow(
                    id=f"{approval.transaction_id}:approval:{approval.nonce}",
                    workspace_id=workspace_id,
                    transaction_id=approval.transaction_id,
                    change_set_id=f"{approval.transaction_id}:change-set",
                    approver_actor_id=approval.approver_id,
                    nonce=approval.nonce,
                    decision=approval.decision,
                    reason=approval.reason,
                    approval_json=to_primitive(approval),
                    expires_at=approval.expires_at,
                    created_at=now,
                )
            )
            row.state = "READY"
            row.updated_at = now
            row.version += 1
            self._append_event(
                session,
                row,
                "APPROVAL_RECORDED",
                {
                    "approval_digest": approval.canonical_digest,
                    "approver_id": approval.approver_id,
                    "decision": approval.decision,
                },
                now,
            )
            return row.version

    def request_commit(
        self,
        *,
        workspace_id: str,
        transaction_id: str,
        idempotency_key: str,
        expected_version: int,
        expected_plan_digest: str,
        now: datetime,
    ) -> int:
        aware(now)
        if not idempotency_key:
            raise PersistenceConflict("commit idempotency key is required")
        with self._factory.begin() as session:
            row = self._locked_transaction(session, workspace_id, transaction_id)
            if row.commit_idempotency_key is not None:
                if row.commit_idempotency_key != idempotency_key:
                    raise LogicalRetryConflict(
                        "logical commit retry used a different idempotency key"
                    )
                return row.version
            if row.version != expected_version:
                raise StaleVersion(
                    f"expected transaction version {expected_version}, found {row.version}"
                )
            if row.state != "READY":
                raise PersistenceConflict("only a READY transaction can be committed")
            if row.plan_digest != expected_plan_digest:
                raise PersistenceConflict("commit plan digest does not match persisted approval")
            row.commit_idempotency_key = idempotency_key
            row.state = "EXECUTING"
            row.updated_at = now
            row.version += 1
            root_actions = session.scalars(
                select(ActionRow)
                .where(
                    ActionRow.workspace_id == workspace_id,
                    ActionRow.transaction_id == transaction_id,
                    ~ActionRow.id.in_(
                        select(ActionDependencyRow.action_id).where(
                            ActionDependencyRow.workspace_id == workspace_id,
                            ActionDependencyRow.transaction_id == transaction_id,
                        )
                    ),
                )
                .order_by(ActionRow.client_action_id)
            ).all()
            for action in root_actions:
                session.add(
                    OutboxRow(
                        workspace_id=workspace_id,
                        aggregate_type="action",
                        aggregate_id=action.id,
                        event_type="EXECUTE_ACTION",
                        dedupe_key=action.id,
                        payload_json={
                            "transaction_id": transaction_id,
                            "action_id": action.client_action_id,
                        },
                        available_at=now,
                        lease_owner=None,
                        lease_expires_at=None,
                        processed_at=None,
                        attempts=0,
                    )
                )
            self._append_event(
                session,
                row,
                "COMMIT_REQUESTED",
                {"plan_digest": row.plan_digest, "transaction_version": row.version},
                now,
            )
            return row.version


__all__ = ["ArtifactStore"]
