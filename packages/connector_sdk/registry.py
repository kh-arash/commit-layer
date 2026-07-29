"""Connector registration and dispatch without persistence or credential ownership."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime, timedelta
from typing import Any, TypeVar, cast

from packages.core import Action, Intent, PlanRevision, PolicyFinding, StateSnapshot

from .contracts import (
    ActionHandler,
    AmbiguousProviderOutcome,
    CompensationHandler,
    ConnectorManifest,
    OutcomeVerifier,
    PreflightHook,
    ProjectionHook,
    ProviderEffect,
    ReconciliationResult,
    StateObserver,
    TransientProviderError,
)

RegisteredT = TypeVar("RegisteredT")


class RegistrationError(ValueError):
    """A connector registration disagrees with its immutable manifest."""


class ConnectorRegistry:
    """Runtime registry for only the hook kinds exercised through Phase 4."""

    def __init__(
        self,
        manifest: ConnectorManifest,
        *,
        observer: StateObserver | None = None,
        preflight: PreflightHook | None = None,
        projector: ProjectionHook | None = None,
    ) -> None:
        self.manifest = manifest
        self._observer = observer
        self._preflight = preflight
        self._projector = projector
        self._actions: dict[str, ActionHandler] = {}
        self._compensators: dict[str, CompensationHandler] = {}
        self._verifiers: dict[tuple[str, str], OutcomeVerifier] = {}

    @property
    def action_types(self) -> frozenset[str]:
        return frozenset(self._actions)

    @property
    def compensation_effect_types(self) -> frozenset[str]:
        return frozenset(self._compensators)

    @property
    def verifier_keys(self) -> frozenset[tuple[str, str]]:
        return frozenset(self._verifiers)

    def register_action(self, semantic_type: str, handler: ActionHandler) -> None:
        manifest = next(
            (item for item in self.manifest.actions if item.semantic_type == semantic_type), None
        )
        if manifest is None:
            raise RegistrationError(f"action is absent from manifest: {semantic_type}")
        if semantic_type in self._actions:
            raise RegistrationError(f"action is already registered: {semantic_type}")
        for hook in ("preconditions_hold", "execute", "reconcile"):
            if not callable(getattr(handler, hook, None)):
                raise RegistrationError(f"action handler lacks {hook}: {semantic_type}")
        self._actions[semantic_type] = handler

    def action(self, semantic_type: str) -> Callable[[RegisteredT], RegisteredT]:
        """Registration sugar; the manifest remains the authoritative contract."""

        def register(handler: RegisteredT) -> RegisteredT:
            candidate = handler() if isinstance(handler, type) else handler
            self.register_action(semantic_type, cast(ActionHandler, candidate))
            return handler

        return register

    def register_compensator(self, effect_type: str, handler: CompensationHandler) -> None:
        if effect_type not in {item.effect_type for item in self.manifest.compensations}:
            raise RegistrationError(f"compensation is absent from manifest: {effect_type}")
        if effect_type in self._compensators:
            raise RegistrationError(f"compensator is already registered: {effect_type}")
        self._compensators[effect_type] = handler

    def register_verifier(self, name: str, version: str, verifier: OutcomeVerifier) -> None:
        key = (name, version)
        if key not in {(item.name, item.version) for item in self.manifest.verifiers}:
            raise RegistrationError(f"verifier is absent from manifest: {name}@{version}")
        if key in self._verifiers:
            raise RegistrationError(f"verifier is already registered: {name}@{version}")
        self._verifiers[key] = verifier

    def compensation_handler(self, effect_type: str) -> CompensationHandler:
        try:
            return self._compensators[effect_type]
        except KeyError as error:
            raise RegistrationError(f"no compensator for effect: {effect_type}") from error

    def outcome_verifier(self, name: str, version: str) -> OutcomeVerifier:
        try:
            return self._verifiers[(name, version)]
        except KeyError as error:
            raise RegistrationError(f"no verifier: {name}@{version}") from error

    def capture_state_snapshot(
        self,
        resource_ref: str,
        *,
        observed_at: datetime,
        ttl: timedelta = timedelta(minutes=5),
    ) -> StateSnapshot:
        if self._observer is None:
            raise RegistrationError("connector has no observe hook")
        return self._observer.capture_state_snapshot(
            resource_ref,
            observed_at=observed_at,
            ttl=ttl,
        )

    def preflight(
        self,
        intent: Intent,
        plan: PlanRevision,
        snapshots: tuple[StateSnapshot, ...],
    ) -> tuple[PolicyFinding, ...]:
        if self._preflight is None:
            raise RegistrationError("connector has no preflight hook")
        return self._preflight(intent, plan, snapshots)

    def project(
        self,
        intent: Intent,
        plan: PlanRevision,
        snapshots: tuple[StateSnapshot, ...],
        findings: tuple[PolicyFinding, ...],
    ) -> Mapping[str, Any]:
        if self._projector is None:
            raise RegistrationError("connector has no project hook")
        return self._projector(intent, plan, snapshots, findings)

    def preconditions_hold(self, action: Action) -> bool:
        return self._handler(action).preconditions_hold(action)

    def execute(self, action: Action, *, idempotency_key: str) -> ProviderEffect:
        return self._handler(action).execute(action, idempotency_key=idempotency_key)

    def reconcile(self, action: Action, *, idempotency_key: str) -> ReconciliationResult:
        return self._handler(action).reconcile(action, idempotency_key=idempotency_key)

    def _handler(self, action: Action) -> ActionHandler:
        if action.connector_name != self.manifest.name:
            raise RegistrationError(
                f"action connector {action.connector_name} does not match {self.manifest.name}"
            )
        if action.connector_version != self.manifest.version:
            raise RegistrationError(
                f"action connector version {action.connector_version} does not match "
                f"{self.manifest.version}"
            )
        manifest = next(
            (
                candidate
                for candidate in self.manifest.actions
                if candidate.semantic_type == action.semantic_type
            ),
            None,
        )
        if manifest is None:
            raise RegistrationError(f"no action manifest: {action.semantic_type}")
        if action.schema_version != manifest.schema_version:
            raise RegistrationError("action schema version does not match manifest")
        if action.reversibility != manifest.reversibility:
            raise RegistrationError("action reversibility does not match manifest")
        if set(action.effect_flags) != set(manifest.effect_flags):
            raise RegistrationError("action effect flags do not match manifest")
        if action.required_evidence != manifest.required_evidence:
            raise RegistrationError("action evidence requirements do not match manifest")
        _validate_input(action.input, manifest.input_schema)
        try:
            return self._actions[action.semantic_type]
        except KeyError as error:
            raise RegistrationError(
                f"no registered action handler: {action.semantic_type}"
            ) from error


def _validate_input(value: Mapping[str, Any], schema: Mapping[str, Any]) -> None:
    required = schema.get("required", ())
    if isinstance(required, (list, tuple)):
        missing = [name for name in required if name not in value]
        if missing:
            raise RegistrationError(f"action input lacks required fields: {missing}")
    properties = schema.get("properties", {})
    if not isinstance(properties, Mapping):
        raise RegistrationError("manifest properties must be an object")
    if schema.get("additionalProperties") is False:
        unknown = sorted(set(value) - set(properties))
        if unknown:
            raise RegistrationError(f"action input contains unknown fields: {unknown}")
    for name, raw_property in properties.items():
        if name not in value or not isinstance(raw_property, Mapping):
            continue
        expected = raw_property.get("type")
        actual = value[name]
        allowed = expected if isinstance(expected, tuple) else (expected,)
        if actual is None and "null" in allowed:
            continue
        valid = (
            ("string" in allowed and isinstance(actual, str))
            or ("integer" in allowed and isinstance(actual, int) and not isinstance(actual, bool))
            or (
                "number" in allowed
                and isinstance(actual, (int, float))
                and not isinstance(actual, bool)
            )
            or ("boolean" in allowed and isinstance(actual, bool))
            or ("object" in allowed and isinstance(actual, Mapping))
        )
        if not valid:
            raise RegistrationError(f"action input field has wrong type: {name}")
        if (
            isinstance(actual, str)
            and isinstance(raw_property.get("minLength"), int)
            and len(actual) < raw_property["minLength"]
        ):
            raise RegistrationError(f"action input field is too short: {name}")
        if (
            isinstance(actual, (int, float))
            and not isinstance(actual, bool)
            and isinstance(raw_property.get("minimum"), (int, float))
            and actual < raw_property["minimum"]
        ):
            raise RegistrationError(f"action input field is below minimum: {name}")
        allowed_values = raw_property.get("enum")
        if isinstance(allowed_values, tuple) and actual not in allowed_values:
            raise RegistrationError(f"action input field is outside enum: {name}")


__all__ = [
    "AmbiguousProviderOutcome",
    "ConnectorRegistry",
    "RegistrationError",
    "TransientProviderError",
]
