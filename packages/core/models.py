"""Exactly the eight domain entities required by Phase 1."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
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

    def __post_init__(self) -> None:
        object.__setattr__(self, "changes", tuple(_frozen_map(item) for item in self.changes))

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
