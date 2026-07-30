"""SQLAlchemy rows used by the Phase 4 PostgreSQL execution slice."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class WorkspaceRow(Base):
    __tablename__ = "workspaces"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    slug: Mapped[str] = mapped_column(String(128), unique=True)
    status: Mapped[str] = mapped_column(String(32), default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = mapped_column(BigInteger, default=1)


class WorkspaceQuotaRow(Base):
    __tablename__ = "workspace_quotas"
    __table_args__ = (
        CheckConstraint("max_actions_per_plan BETWEEN 1 AND 1000"),
        CheckConstraint("max_open_transactions BETWEEN 1 AND 100000"),
        CheckConstraint("max_request_bytes BETWEEN 1024 AND 10485760"),
    )

    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), primary_key=True)
    max_actions_per_plan: Mapped[int] = mapped_column(Integer, default=100)
    max_open_transactions: Mapped[int] = mapped_column(Integer, default=1000)
    max_request_bytes: Mapped[int] = mapped_column(Integer, default=1_048_576)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ActorRow(Base):
    __tablename__ = "actors"
    __table_args__ = (UniqueConstraint("workspace_id", "issuer", "subject"),)

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    subject_type: Mapped[str] = mapped_column(String(32))
    issuer: Mapped[str] = mapped_column(String(256))
    subject: Mapped[str] = mapped_column(String(256))
    attributes_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = mapped_column(BigInteger, default=1)


class IntentRow(Base):
    __tablename__ = "intents"
    __table_args__ = (UniqueConstraint("workspace_id", "client_intent_id"),)

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    client_intent_id: Mapped[str] = mapped_column(String(128))
    created_by_actor_id: Mapped[str] = mapped_column(ForeignKey("actors.id"))
    current_revision: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = mapped_column(BigInteger, default=1)


class IntentRevisionRow(Base):
    __tablename__ = "intent_revisions"
    __table_args__ = (UniqueConstraint("intent_id", "revision"),)

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    intent_id: Mapped[str] = mapped_column(ForeignKey("intents.id"))
    revision: Mapped[int] = mapped_column(Integer)
    contract_json: Mapped[dict[str, Any]] = mapped_column(JSON)
    canonical_digest: Mapped[str] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class TransactionRow(Base):
    __tablename__ = "transactions"
    __table_args__ = (
        UniqueConstraint("workspace_id", "client_request_id"),
        CheckConstraint("version > 0", name="ck_transactions_positive_version"),
    )

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    intent_revision_id: Mapped[str] = mapped_column(ForeignKey("intent_revisions.id"))
    client_request_id: Mapped[str] = mapped_column(String(128))
    state: Mapped[str] = mapped_column(String(32), index=True)
    current_plan_revision: Mapped[int] = mapped_column(Integer)
    plan_digest: Mapped[str] = mapped_column(String(80))
    change_set_digest: Mapped[str] = mapped_column(String(80))
    commit_idempotency_key: Mapped[str | None] = mapped_column(String(256), nullable=True)
    compensation_idempotency_key: Mapped[str | None] = mapped_column(String(256), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = mapped_column(BigInteger, default=1)


class PlanRevisionRow(Base):
    __tablename__ = "plan_revisions"
    __table_args__ = (UniqueConstraint("transaction_id", "revision"),)

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    transaction_id: Mapped[str] = mapped_column(ForeignKey("transactions.id"))
    revision: Mapped[int] = mapped_column(Integer)
    plan_json: Mapped[dict[str, Any]] = mapped_column(JSON)
    canonical_digest: Mapped[str] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ActionRow(Base):
    __tablename__ = "actions"
    __table_args__ = (
        UniqueConstraint("plan_revision_id", "client_action_id"),
        UniqueConstraint("workspace_id", "transaction_id", "client_action_id"),
    )

    id: Mapped[str] = mapped_column(String(160), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    transaction_id: Mapped[str] = mapped_column(ForeignKey("transactions.id"), index=True)
    plan_revision_id: Mapped[str] = mapped_column(ForeignKey("plan_revisions.id"))
    client_action_id: Mapped[str] = mapped_column(String(128))
    semantic_type: Mapped[str] = mapped_column(String(160))
    schema_version: Mapped[str] = mapped_column(String(32))
    connector_name: Mapped[str] = mapped_column(String(128))
    connector_version: Mapped[str] = mapped_column(String(32))
    target_json: Mapped[dict[str, Any]] = mapped_column(JSON)
    input_json: Mapped[dict[str, Any]] = mapped_column(JSON)
    action_json: Mapped[dict[str, Any]] = mapped_column(JSON)
    risk: Mapped[str] = mapped_column(String(32))
    reversibility: Mapped[str] = mapped_column(String(32))
    effect_flags_json: Mapped[list[str]] = mapped_column(JSON)
    idempotency_key: Mapped[str] = mapped_column(String(256))
    state: Mapped[str] = mapped_column(String(32), default="PENDING", index=True)
    lease_owner: Mapped[str | None] = mapped_column(String(128), nullable=True)
    lease_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = mapped_column(BigInteger, default=1)


class ActionDependencyRow(Base):
    __tablename__ = "action_dependencies"

    action_id: Mapped[str] = mapped_column(ForeignKey("actions.id"), primary_key=True)
    depends_on_action_id: Mapped[str] = mapped_column(ForeignKey("actions.id"), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    transaction_id: Mapped[str] = mapped_column(ForeignKey("transactions.id"), index=True)


class StateSnapshotRow(Base):
    __tablename__ = "state_snapshots"

    id: Mapped[str] = mapped_column(String(256), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    transaction_id: Mapped[str] = mapped_column(ForeignKey("transactions.id"), index=True)
    connector_name: Mapped[str] = mapped_column(String(128))
    resource_ref_json: Mapped[dict[str, Any]] = mapped_column(JSON)
    resource_version: Mapped[str] = mapped_column(String(128))
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSON)
    canonical_digest: Mapped[str] = mapped_column(String(80))


class ChangeSetRow(Base):
    __tablename__ = "change_sets"
    __table_args__ = (UniqueConstraint("workspace_id", "canonical_digest"),)

    id: Mapped[str] = mapped_column(String(160), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    transaction_id: Mapped[str] = mapped_column(ForeignKey("transactions.id"), unique=True)
    plan_revision_id: Mapped[str] = mapped_column(ForeignKey("plan_revisions.id"))
    intent_revision_id: Mapped[str] = mapped_column(ForeignKey("intent_revisions.id"))
    policy_bundle_digest: Mapped[str] = mapped_column(String(80))
    change_set_json: Mapped[dict[str, Any]] = mapped_column(JSON)
    canonical_digest: Mapped[str] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ApprovalRow(Base):
    __tablename__ = "approvals"
    __table_args__ = (UniqueConstraint("workspace_id", "nonce"),)

    id: Mapped[str] = mapped_column(String(160), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    transaction_id: Mapped[str] = mapped_column(ForeignKey("transactions.id"), index=True)
    change_set_id: Mapped[str] = mapped_column(ForeignKey("change_sets.id"))
    approver_actor_id: Mapped[str] = mapped_column(String(128))
    nonce: Mapped[str] = mapped_column(String(256))
    decision: Mapped[str] = mapped_column(String(32))
    reason: Mapped[str] = mapped_column(Text)
    approval_json: Mapped[dict[str, Any]] = mapped_column(JSON)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class AuditEventRow(Base):
    __tablename__ = "audit_events"
    __table_args__ = (UniqueConstraint("transaction_id", "sequence"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    transaction_id: Mapped[str] = mapped_column(ForeignKey("transactions.id"), index=True)
    sequence: Mapped[int] = mapped_column(Integer)
    event_type: Mapped[str] = mapped_column(String(128))
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSON)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    actor_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    previous_hash: Mapped[str | None] = mapped_column(String(80), nullable=True)
    event_hash: Mapped[str] = mapped_column(String(80))


class ExecutionAttemptRow(Base):
    __tablename__ = "execution_attempts"
    __table_args__ = (UniqueConstraint("action_id", "attempt_no"),)

    id: Mapped[str] = mapped_column(String(180), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    transaction_id: Mapped[str] = mapped_column(ForeignKey("transactions.id"), index=True)
    action_id: Mapped[str] = mapped_column(ForeignKey("actions.id"), index=True)
    attempt_no: Mapped[int] = mapped_column(Integer)
    state: Mapped[str] = mapped_column(String(32), index=True)
    idempotency_key: Mapped[str] = mapped_column(String(256))
    lease_owner: Mapped[str] = mapped_column(String(128))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    request_digest: Mapped[str] = mapped_column(String(80))
    response_metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    error_class: Mapped[str | None] = mapped_column(String(128), nullable=True)


class ExternalEffectRow(Base):
    __tablename__ = "external_effects"
    __table_args__ = (
        CheckConstraint(
            "certainty IN ('confirmed', 'probable', 'absent', 'unknown')",
            name="ck_external_effect_certainty",
        ),
        Index(
            "uq_external_effect_confirmed_key",
            "workspace_id",
            "connector_name",
            "idempotency_key",
            unique=True,
            postgresql_where=text("certainty = 'confirmed'"),
        ),
    )

    id: Mapped[str] = mapped_column(String(180), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    transaction_id: Mapped[str] = mapped_column(ForeignKey("transactions.id"), index=True)
    action_id: Mapped[str] = mapped_column(ForeignKey("actions.id"), index=True)
    attempt_id: Mapped[str] = mapped_column(ForeignKey("execution_attempts.id"), index=True)
    connector_name: Mapped[str] = mapped_column(String(128))
    external_id: Mapped[str | None] = mapped_column(String(256), nullable=True)
    effect_type: Mapped[str] = mapped_column(String(128))
    certainty: Mapped[str] = mapped_column(String(32))
    idempotency_key: Mapped[str] = mapped_column(String(256))
    observed_version: Mapped[str | None] = mapped_column(String(128), nullable=True)
    effect_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class CompensationRow(Base):
    __tablename__ = "compensations"
    __table_args__ = (
        UniqueConstraint("workspace_id", "external_effect_id", "attempt_no"),
        UniqueConstraint("workspace_id", "idempotency_key"),
    )

    id: Mapped[str] = mapped_column(String(200), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    transaction_id: Mapped[str] = mapped_column(ForeignKey("transactions.id"), index=True)
    external_effect_id: Mapped[str] = mapped_column(ForeignKey("external_effects.id"), index=True)
    compensating_action_id: Mapped[str] = mapped_column(String(160))
    sequence_no: Mapped[int] = mapped_column(Integer)
    attempt_no: Mapped[int] = mapped_column(Integer)
    state: Mapped[str] = mapped_column(String(32), index=True)
    reason: Mapped[str] = mapped_column(Text)
    idempotency_key: Mapped[str] = mapped_column(String(256))
    policy_decision: Mapped[str] = mapped_column(String(32))
    precondition_status: Mapped[str] = mapped_column(String(32))
    provider_external_id: Mapped[str | None] = mapped_column(String(256), nullable=True)
    verification_status: Mapped[str] = mapped_column(String(32))
    verification_evidence_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    residual_effect: Mapped[bool] = mapped_column(Boolean, default=True)
    lease_owner: Mapped[str | None] = mapped_column(String(128), nullable=True)
    lease_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = mapped_column(BigInteger, default=1)


class VerificationRow(Base):
    __tablename__ = "verifications"
    __table_args__ = (
        UniqueConstraint(
            "workspace_id",
            "transaction_id",
            "verifier_name",
            "verifier_version",
            "expectation_digest",
        ),
        UniqueConstraint("workspace_id", "idempotency_key"),
    )

    id: Mapped[str] = mapped_column(String(200), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    transaction_id: Mapped[str] = mapped_column(ForeignKey("transactions.id"), index=True)
    verifier_name: Mapped[str] = mapped_column(String(160))
    verifier_version: Mapped[str] = mapped_column(String(32))
    expectation_digest: Mapped[str] = mapped_column(String(80))
    idempotency_key: Mapped[str] = mapped_column(String(256))
    status: Mapped[str] = mapped_column(String(32), index=True)
    evidence_json: Mapped[dict[str, Any]] = mapped_column(JSON)
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    deadline_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ReceiptRow(Base):
    __tablename__ = "receipts"
    __table_args__ = (UniqueConstraint("workspace_id", "transaction_id"),)

    id: Mapped[str] = mapped_column(String(200), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    transaction_id: Mapped[str] = mapped_column(ForeignKey("transactions.id"), index=True)
    canonical_json: Mapped[dict[str, Any]] = mapped_column(JSON)
    root_event_hash: Mapped[str] = mapped_column(String(80))
    digest: Mapped[str] = mapped_column(String(80))
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class OutboxRow(Base):
    __tablename__ = "outbox"
    __table_args__ = (UniqueConstraint("workspace_id", "event_type", "dedupe_key"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    aggregate_type: Mapped[str] = mapped_column(String(64))
    aggregate_id: Mapped[str] = mapped_column(String(160), index=True)
    event_type: Mapped[str] = mapped_column(String(128), index=True)
    dedupe_key: Mapped[str] = mapped_column(String(256))
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSON)
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    lease_owner: Mapped[str | None] = mapped_column(String(128), nullable=True)
    lease_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)


class CallbackInboxRow(Base):
    __tablename__ = "callback_inbox"
    __table_args__ = (UniqueConstraint("workspace_id", "connector_name", "provider_event_id"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    connector_name: Mapped[str] = mapped_column(String(128))
    provider_event_id: Mapped[str] = mapped_column(String(256))
    signature_valid: Mapped[bool] = mapped_column(Boolean)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    payload_digest: Mapped[str] = mapped_column(String(80))
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


__all__ = [
    "ActionDependencyRow",
    "ActionRow",
    "ActorRow",
    "ApprovalRow",
    "AuditEventRow",
    "Base",
    "CallbackInboxRow",
    "ChangeSetRow",
    "CompensationRow",
    "ExecutionAttemptRow",
    "ExternalEffectRow",
    "IntentRevisionRow",
    "IntentRow",
    "OutboxRow",
    "PlanRevisionRow",
    "ReceiptRow",
    "StateSnapshotRow",
    "TransactionRow",
    "VerificationRow",
    "WorkspaceRow",
    "WorkspaceQuotaRow",
]
