"""Versioned connector, action, compensation, and verifier contracts."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from types import MappingProxyType
from typing import Any, Literal, Protocol, cast

from packages.core import (
    Action,
    ExternalEffect,
    Intent,
    PlanRevision,
    PolicyFinding,
    StateSnapshot,
)
from packages.core.canonical import digest

HookName = Literal[
    "observe",
    "preflight",
    "project",
    "execute",
    "reconcile",
    "compensate",
    "verify",
]
AccessMode = Literal["read", "write"]
IdempotencySupport = Literal[
    "provider_enforced",
    "reconcile_before_retry",
    "local_only",
    "none",
    "unknown",
]
VerificationStatus = Literal["passed", "failed", "disagreement", "stale", "read_error"]

_VERSION = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")
_SCHEMA_VERSION = re.compile(r"^[0-9]+\.[0-9]+(?:\.[0-9]+)?$")
_HOOK_NAMES: frozenset[str] = frozenset(
    {"observe", "preflight", "project", "execute", "reconcile", "compensate", "verify"}
)


def _freeze(value: Any) -> Any:
    if isinstance(value, Mapping):
        return MappingProxyType({str(key): _freeze(item) for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(_freeze(item) for item in value)
    return value


def _require_version(value: str, label: str) -> None:
    if _VERSION.fullmatch(value) is None:
        raise ValueError(f"{label} must be semantic version x.y.z")


def _require_schema_version(value: str) -> None:
    if _SCHEMA_VERSION.fullmatch(value) is None:
        raise ValueError("action schema version must be x.y or x.y.z")


@dataclass(frozen=True, slots=True)
class ActionManifest:
    semantic_type: str
    schema_version: str
    access_mode: AccessMode
    reversibility: str
    effect_flags: tuple[str, ...]
    idempotency_support: IdempotencySupport
    input_schema: Mapping[str, Any]
    required_evidence: tuple[str, ...]
    hooks: tuple[HookName, ...] = ("execute", "reconcile")

    def __post_init__(self) -> None:
        if not self.semantic_type or "." not in self.semantic_type:
            raise ValueError("semantic type must be namespaced")
        _require_schema_version(self.schema_version)
        unknown_hooks = set(self.hooks) - _HOOK_NAMES
        if unknown_hooks:
            raise ValueError(f"unknown action hooks: {sorted(unknown_hooks)}")
        if len(set(self.hooks)) != len(self.hooks):
            raise ValueError("action hooks must be unique")
        if self.access_mode == "write" and "execute" not in self.hooks:
            raise ValueError("write action manifest requires execute hook")
        if "reconcile" in self.hooks and "execute" not in self.hooks:
            raise ValueError("reconcile hook requires execute hook")
        if self.access_mode == "write" and self.idempotency_support in {"none", "unknown"}:
            raise ValueError("protected write must declare usable idempotency semantics")
        object.__setattr__(
            self, "input_schema", cast(Mapping[str, Any], _freeze(self.input_schema))
        )

    @property
    def schema_digest(self) -> str:
        return digest(self.input_schema)


@dataclass(frozen=True, slots=True)
class VerifierManifest:
    name: str
    version: str
    expectation_schema: Mapping[str, Any]
    evidence_fields: tuple[str, ...]

    def __post_init__(self) -> None:
        if not self.name or "." not in self.name:
            raise ValueError("verifier name must be namespaced")
        _require_version(self.version, "verifier version")
        object.__setattr__(
            self,
            "expectation_schema",
            cast(Mapping[str, Any], _freeze(self.expectation_schema)),
        )

    @property
    def schema_digest(self) -> str:
        return digest(self.expectation_schema)


@dataclass(frozen=True, slots=True)
class CompensationManifest:
    effect_type: str
    semantic_type: str
    version: str

    def __post_init__(self) -> None:
        if not self.effect_type or not self.semantic_type:
            raise ValueError("compensation effect and semantic types are required")
        _require_version(self.version, "compensation version")


@dataclass(frozen=True, slots=True)
class ConnectorManifest:
    name: str
    version: str
    actions: tuple[ActionManifest, ...]
    compensations: tuple[CompensationManifest, ...] = ()
    verifiers: tuple[VerifierManifest, ...] = ()
    enforcement_mode: Literal["enforced", "observe_only"] = "enforced"
    coverage_limitations: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.name:
            raise ValueError("connector name is required")
        _require_version(self.version, "connector version")
        action_types = [action.semantic_type for action in self.actions]
        if len(set(action_types)) != len(action_types):
            raise ValueError("connector action semantic types must be unique")
        verifier_keys = [(verifier.name, verifier.version) for verifier in self.verifiers]
        if len(set(verifier_keys)) != len(verifier_keys):
            raise ValueError("connector verifier registrations must be unique")

    @property
    def canonical_digest(self) -> str:
        return digest(self)


@dataclass(frozen=True, slots=True)
class ProviderEffect:
    external_id: str
    effect_type: str
    observed_version: str | None
    data: dict[str, object]


@dataclass(frozen=True, slots=True)
class ReconciliationResult:
    certainty: Literal["confirmed", "probable", "absent", "unknown"]
    external_id: str | None = None
    effect_type: str = "unknown"
    observed_version: str | None = None
    data: dict[str, object] | None = None


class AmbiguousProviderOutcome(RuntimeError):
    """The provider may have committed an effect although the response was lost."""


class TransientProviderError(RuntimeError):
    """The provider definitely did not accept the write and a bounded retry is safe."""


class StateObserver(Protocol):
    def capture_state_snapshot(
        self,
        resource_ref: str,
        *,
        observed_at: datetime,
        ttl: timedelta = timedelta(minutes=5),
    ) -> StateSnapshot: ...


class PreflightHook(Protocol):
    def __call__(
        self,
        intent: Intent,
        plan: PlanRevision,
        snapshots: tuple[StateSnapshot, ...],
    ) -> tuple[PolicyFinding, ...]: ...


class ProjectionHook(Protocol):
    def __call__(
        self,
        intent: Intent,
        plan: PlanRevision,
        snapshots: tuple[StateSnapshot, ...],
        findings: tuple[PolicyFinding, ...],
    ) -> Mapping[str, Any]: ...


class ActionHandler(Protocol):
    def preconditions_hold(self, action: Action) -> bool: ...

    def execute(self, action: Action, *, idempotency_key: str) -> ProviderEffect: ...

    def reconcile(self, action: Action, *, idempotency_key: str) -> ReconciliationResult: ...


@dataclass(frozen=True, slots=True)
class CompensationPolicyResult:
    allowed: bool
    rule_id: str
    reason: str


@dataclass(frozen=True, slots=True)
class LeasedCompensation:
    compensation_id: str
    workspace_id: str
    transaction_id: str
    effect: ExternalEffect
    compensating_action_id: str
    attempt_no: int
    idempotency_key: str
    lease_owner: str
    mode: Literal["execute", "reconcile"]


@dataclass(frozen=True, slots=True)
class CompensationProviderResult:
    external_id: str
    data: dict[str, object]


class CompensationHandler(Protocol):
    def policy(self, lease: LeasedCompensation) -> CompensationPolicyResult: ...

    def preconditions_hold(self, lease: LeasedCompensation) -> bool: ...

    def compensate(self, lease: LeasedCompensation) -> CompensationProviderResult: ...

    def verify(self, lease: LeasedCompensation) -> tuple[bool, dict[str, object]]: ...


@dataclass(frozen=True, slots=True)
class VerificationRequest:
    workspace_id: str
    transaction_id: str
    verifier_name: str
    verifier_version: str
    expectation: dict[str, object]
    deadline_at: datetime
    idempotency_key: str
    expected_version: int

    @property
    def expectation_digest(self) -> str:
        return digest(self.expectation)


@dataclass(frozen=True, slots=True)
class VerificationResult:
    status: VerificationStatus
    evidence: dict[str, object]
    checked_at: datetime


class OutcomeVerifier(Protocol):
    def verify(self, request: VerificationRequest) -> VerificationResult: ...


__all__ = [
    "AccessMode",
    "ActionHandler",
    "ActionManifest",
    "AmbiguousProviderOutcome",
    "CompensationHandler",
    "CompensationManifest",
    "CompensationPolicyResult",
    "CompensationProviderResult",
    "ConnectorManifest",
    "HookName",
    "IdempotencySupport",
    "LeasedCompensation",
    "OutcomeVerifier",
    "PreflightHook",
    "ProjectionHook",
    "ProviderEffect",
    "ReconciliationResult",
    "StateObserver",
    "TransientProviderError",
    "VerificationRequest",
    "VerificationResult",
    "VerificationStatus",
    "VerifierManifest",
]
