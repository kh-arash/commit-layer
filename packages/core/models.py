"""Immutable core entities exercised through reliable execution."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from types import MappingProxyType
from typing import Any, cast

from .canonical import digest

JsonMap = Mapping[str, Any]


def _freeze_json(value: Any) -> Any:
    if isinstance(value, Mapping):
        return MappingProxyType({str(key): _freeze_json(item) for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(_freeze_json(item) for item in value)
    return value


def _frozen_map(value: Mapping[str, Any]) -> JsonMap:
    return cast(JsonMap, _freeze_json(value))


@dataclass(frozen=True, slots=True)
class Intent:
    schema_version: str
    goal: str
    actor_id: str
    scope: JsonMap
    allowed_effects: tuple[str, ...]
    constraints: JsonMap
    required_outcomes: tuple[str, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "scope", _frozen_map(self.scope))
        object.__setattr__(self, "constraints", _frozen_map(self.constraints))

    @property
    def canonical_digest(self) -> str:
        return digest(self)


@dataclass(frozen=True, slots=True)
class Action:
    action_id: str
    schema_version: str
    semantic_type: str
    connector_name: str
    connector_version: str
    actor_ref: str
    target: JsonMap
    input: JsonMap
    preconditions: tuple[JsonMap, ...] = ()
    declared_effects: tuple[JsonMap, ...] = ()
    risk: str = "medium"
    effect_flags: tuple[str, ...] = ()
    reversibility: str = "unknown"
    idempotency: JsonMap = field(default_factory=dict)
    required_evidence: tuple[str, ...] = ()
    expected_outcome: JsonMap = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "target", _frozen_map(self.target))
        object.__setattr__(self, "input", _frozen_map(self.input))
        object.__setattr__(
            self,
            "preconditions",
            tuple(_frozen_map(item) for item in self.preconditions),
        )
        object.__setattr__(
            self,
            "declared_effects",
            tuple(_frozen_map(item) for item in self.declared_effects),
        )
        object.__setattr__(self, "idempotency", _frozen_map(self.idempotency))
        object.__setattr__(self, "expected_outcome", _frozen_map(self.expected_outcome))


@dataclass(frozen=True, slots=True)
class ActionDependency:
    action_id: str
    depends_on_action_id: str


@dataclass(frozen=True, slots=True)
class PlanRevision:
    transaction_id: str
    revision: int
    actions: tuple[Action, ...]
    dependencies: tuple[ActionDependency, ...]

    @property
    def canonical_digest(self) -> str:
        return digest(
            {
                "revision": self.revision,
                "actions": self.actions,
                "dependencies": self.dependencies,
            }
        )


@dataclass(frozen=True, slots=True)
class Transaction:
    transaction_id: str
    intent: Intent
    current_plan: PlanRevision
    state: str


@dataclass(frozen=True, slots=True)
class PolicyFinding:
    rule_id: str
    severity: str
    outcome: str
    action_ids: tuple[str, ...]
    message_code: str
    facts: JsonMap
    remediation: JsonMap

    def __post_init__(self) -> None:
        object.__setattr__(self, "facts", _frozen_map(self.facts))
        object.__setattr__(self, "remediation", _frozen_map(self.remediation))


@dataclass(frozen=True, slots=True)
class ChangeSet:
    transaction_id: str
    original_plan_digest: str
    replacement_plan_digest: str
    summary: str
    changes: tuple[JsonMap, ...]
    findings: tuple[PolicyFinding, ...]
    intent_digest: str = ""
    policy_bundle_digest: str = ""
    state_snapshot_digests: tuple[str, ...] = ()
    decision: str = "allow"
    risk: str = "low"
    preview: JsonMap = field(default_factory=dict)
    required_approvals: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "changes", tuple(_frozen_map(item) for item in self.changes))
        object.__setattr__(self, "preview", _frozen_map(self.preview))

    @property
    def canonical_digest(self) -> str:
        return digest(self)


@dataclass(frozen=True, slots=True)
class AuditEvent:
    transaction_id: str
    sequence: int
    event_type: str
    payload: JsonMap

    def __post_init__(self) -> None:
        object.__setattr__(self, "payload", _frozen_map(self.payload))


@dataclass(frozen=True, slots=True)
class StateSnapshot:
    snapshot_id: str
    connector_name: str
    resource_ref: JsonMap
    resource_version: str
    observed_at: datetime
    expires_at: datetime
    data: JsonMap
    unprojectable_fields: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.observed_at.tzinfo is None or self.expires_at.tzinfo is None:
            raise ValueError("snapshot timestamps must be timezone-aware")
        if self.expires_at <= self.observed_at:
            raise ValueError("snapshot expiry must follow observation time")
        object.__setattr__(self, "resource_ref", _frozen_map(self.resource_ref))
        object.__setattr__(self, "data", _frozen_map(self.data))

    @property
    def canonical_digest(self) -> str:
        return digest(self)

    def is_fresh(self, at: datetime) -> bool:
        if at.tzinfo is None:
            raise ValueError("freshness check time must be timezone-aware")
        return self.observed_at <= at < self.expires_at


@dataclass(frozen=True, slots=True)
class ExecutionAttempt:
    attempt_id: str
    transaction_id: str
    action_id: str
    attempt_no: int
    state: str
    idempotency_key: str
    lease_owner: str
    started_at: datetime
    ended_at: datetime | None
    request_digest: str
    response_metadata: JsonMap = field(default_factory=dict)
    error_class: str | None = None

    def __post_init__(self) -> None:
        if self.attempt_no < 1:
            raise ValueError("attempt number must be positive")
        if self.started_at.tzinfo is None or (
            self.ended_at is not None and self.ended_at.tzinfo is None
        ):
            raise ValueError("attempt timestamps must be timezone-aware")
        object.__setattr__(self, "response_metadata", _frozen_map(self.response_metadata))


@dataclass(frozen=True, slots=True)
class ExternalEffect:
    effect_id: str
    transaction_id: str
    action_id: str
    attempt_id: str
    connector_name: str
    external_id: str | None
    effect_type: str
    certainty: str
    idempotency_key: str
    observed_version: str | None
    data: JsonMap
    first_seen_at: datetime

    def __post_init__(self) -> None:
        if self.certainty not in {"confirmed", "probable", "absent", "unknown"}:
            raise ValueError("invalid external-effect certainty")
        if self.first_seen_at.tzinfo is None:
            raise ValueError("effect timestamp must be timezone-aware")
        object.__setattr__(self, "data", _frozen_map(self.data))


@dataclass(frozen=True, slots=True)
class Compensation:
    compensation_id: str
    transaction_id: str
    external_effect_id: str
    compensating_action_id: str
    state: str
    reason: str
    attempt_no: int
    idempotency_key: str
    policy_decision: str
    precondition_status: str
    verification_status: str
    residual_effect: bool
    created_at: datetime

    def __post_init__(self) -> None:
        if self.attempt_no < 1:
            raise ValueError("compensation attempt number must be positive")
        if self.created_at.tzinfo is None:
            raise ValueError("compensation timestamp must be timezone-aware")


@dataclass(frozen=True, slots=True)
class Verification:
    verification_id: str
    transaction_id: str
    verifier_name: str
    verifier_version: str
    expectation_digest: str
    status: str
    evidence: JsonMap
    checked_at: datetime
    deadline_at: datetime

    def __post_init__(self) -> None:
        if self.status not in {
            "passed",
            "failed",
            "disagreement",
            "stale",
            "read_error",
        }:
            raise ValueError("invalid verification status")
        if self.checked_at.tzinfo is None or self.deadline_at.tzinfo is None:
            raise ValueError("verification timestamps must be timezone-aware")
        object.__setattr__(self, "evidence", _frozen_map(self.evidence))


@dataclass(frozen=True, slots=True)
class Receipt:
    receipt_id: str
    transaction_id: str
    canonical: JsonMap
    root_event_hash: str
    digest: str
    issued_at: datetime

    def __post_init__(self) -> None:
        if self.issued_at.tzinfo is None:
            raise ValueError("receipt timestamp must be timezone-aware")
        object.__setattr__(self, "canonical", _frozen_map(self.canonical))


@dataclass(frozen=True, slots=True)
class Approval:
    transaction_id: str
    workspace_id: str
    intent_digest: str
    plan_digest: str
    change_set_digest: str
    policy_bundle_digest: str
    state_snapshot_digests: tuple[str, ...]
    approver_id: str
    approver_role: str
    issuer: str
    decision: str
    reason: str
    issued_at: datetime
    expires_at: datetime
    nonce: str

    def __post_init__(self) -> None:
        if self.decision not in {"approved", "rejected"}:
            raise ValueError("approval decision must be approved or rejected")
        if self.issued_at.tzinfo is None or self.expires_at.tzinfo is None:
            raise ValueError("approval timestamps must be timezone-aware")
        if self.expires_at <= self.issued_at:
            raise ValueError("approval expiry must follow issue time")

    @property
    def canonical_digest(self) -> str:
        return digest(self)
