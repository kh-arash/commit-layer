"""In-memory IT Operations connector proving reuse of the public contracts."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from packages.connector_sdk import (
    ActionManifest,
    AmbiguousProviderOutcome,
    CompensationManifest,
    CompensationPolicyResult,
    CompensationProviderResult,
    ConnectorManifest,
    ConnectorRegistry,
    LeasedCompensation,
    ProviderEffect,
    ReconciliationResult,
    VerificationRequest,
    VerificationResult,
    VerifierManifest,
)
from packages.core import Action, Intent, PlanRevision, PolicyFinding, StateSnapshot

CONNECTOR_NAME = "it_demo"
CONNECTOR_VERSION = "0.7.0"
VERIFIER_NAME = "it.rotation_outcome"
VERIFIER_VERSION = "0.7.0"


def _schema(required: tuple[str, ...], properties: dict[str, object]) -> dict[str, object]:
    return {
        "type": "object",
        "additionalProperties": False,
        "required": list(required),
        "properties": properties,
    }


_STRING = {"type": "string", "minLength": 1}

IT_CONNECTOR_MANIFEST = ConnectorManifest(
    name=CONNECTOR_NAME,
    version=CONNECTOR_VERSION,
    actions=(
        ActionManifest(
            semantic_type="it.secret.create_version",
            schema_version="1.0",
            access_mode="write",
            reversibility="compensable",
            effect_flags=("security_sensitive",),
            idempotency_support="provider_enforced",
            input_schema=_schema(
                ("secret_id", "new_version"), {"secret_id": _STRING, "new_version": _STRING}
            ),
            required_evidence=("secret_version_metadata",),
        ),
        ActionManifest(
            semantic_type="it.config.update",
            schema_version="1.0",
            access_mode="write",
            reversibility="compensable",
            effect_flags=("service_affecting",),
            idempotency_support="reconcile_before_retry",
            input_schema=_schema(
                ("service_id", "secret_version"),
                {
                    "service_id": _STRING,
                    "secret_version": _STRING,
                    "fault": {"type": ["string", "null"]},
                },
            ),
            required_evidence=("deployment_record",),
        ),
        ActionManifest(
            semantic_type="it.service.restart",
            schema_version="1.0",
            access_mode="write",
            reversibility="none_needed",
            effect_flags=("service_affecting",),
            idempotency_support="provider_enforced",
            input_schema=_schema(("service_id",), {"service_id": _STRING}),
            required_evidence=("restart_record",),
        ),
        ActionManifest(
            semantic_type="it.secret.revoke",
            schema_version="1.0",
            access_mode="write",
            reversibility="irreversible",
            effect_flags=("security_sensitive", "irreversible"),
            idempotency_support="provider_enforced",
            input_schema=_schema(
                ("secret_id", "old_version", "replacement_version"),
                {"secret_id": _STRING, "old_version": _STRING, "replacement_version": _STRING},
            ),
            required_evidence=("revocation_record",),
        ),
    ),
    compensations=(
        CompensationManifest(
            effect_type="secret_version_created",
            semantic_type="it.secret.disable_version",
            version=CONNECTOR_VERSION,
        ),
    ),
    verifiers=(
        VerifierManifest(
            name=VERIFIER_NAME,
            version=VERIFIER_VERSION,
            expectation_schema=_schema(
                ("profile", "service_id", "new_version"),
                {
                    "profile": {"type": "string", "enum": ["service_health", "old_revoked"]},
                    "service_id": _STRING,
                    "new_version": _STRING,
                    "old_version": _STRING,
                },
            ),
            evidence_fields=("source", "observed_at", "projection"),
        ),
    ),
    coverage_limitations=(
        "The provider is deterministic in-memory state and contains no real secrets.",
        "Contract reuse is demonstrated only for this bounded rotation workflow.",
    ),
)


@dataclass(slots=True)
class ItOperationsState:
    """Fake provider state: identifiers only, never secret material."""

    secret_id: str = "payments-api-credential"
    service_id: str = "payments-api"
    old_version: str = "secret-v1"
    new_version: str = "secret-v2"
    versions: set[str] = field(default_factory=lambda: {"secret-v1"})
    disabled_versions: set[str] = field(default_factory=set)
    config_version: str = "secret-v1"
    runtime_version: str = "secret-v1"
    healthy: bool = True
    old_revoked: bool = False
    restart_count: int = 0
    verified_health_version: str | None = None
    fault: str | None = None
    resource_version: int = 1
    effects: dict[str, ProviderEffect] = field(default_factory=dict)
    uncertain_keys: set[str] = field(default_factory=set)
    event_log: list[str] = field(default_factory=list)

    def projection(self) -> dict[str, object]:
        return {
            "secret_id": self.secret_id,
            "service_id": self.service_id,
            "versions": sorted(self.versions),
            "disabled_versions": sorted(self.disabled_versions),
            "config_version": self.config_version,
            "runtime_version": self.runtime_version,
            "healthy": self.healthy,
            "old_revoked": self.old_revoked,
            "restart_count": self.restart_count,
            "verified_health_version": self.verified_health_version,
            "event_log": list(self.event_log),
        }

    def mark_health_verified(self, version: str) -> None:
        if self.config_version != version or self.runtime_version != version or not self.healthy:
            raise ValueError("health cannot be marked verified for the current provider state")
        self.verified_health_version = version
        self.resource_version += 1
        self.event_log.append(f"health_verified:{version}")


class ItOperationsAdapter:
    def __init__(self, state: ItOperationsState) -> None:
        self.state = state

    def capture_state_snapshot(
        self,
        resource_ref: str,
        *,
        observed_at: datetime,
        ttl: timedelta = timedelta(minutes=5),
    ) -> StateSnapshot:
        return StateSnapshot(
            snapshot_id=f"it-snapshot-{self.state.resource_version}",
            connector_name=CONNECTOR_NAME,
            resource_ref={"service_id": resource_ref},
            resource_version=str(self.state.resource_version),
            observed_at=observed_at,
            expires_at=observed_at + ttl,
            data=self.state.projection(),
        )

    def preconditions_hold(self, action: Action) -> bool:
        kind = action.semantic_type
        if kind == "it.secret.create_version":
            return not self.state.old_revoked
        if kind == "it.config.update":
            return str(action.input["secret_version"]) in self.state.versions
        if kind == "it.service.restart":
            return self.state.config_version == self.state.new_version
        if kind == "it.secret.revoke":
            replacement = str(action.input["replacement_version"])
            return (
                self.state.config_version == replacement
                and self.state.runtime_version == replacement
                and self.state.healthy
                and self.state.verified_health_version == replacement
            )
        return False

    def execute(self, action: Action, *, idempotency_key: str) -> ProviderEffect:
        existing = self.state.effects.get(idempotency_key)
        if existing is not None:
            return existing
        kind = action.semantic_type
        if kind == "it.secret.create_version":
            version = str(action.input["new_version"])
            self.state.versions.add(version)
            effect = self._effect(idempotency_key, "secret_version_created", version)
            self.state.event_log.append(f"created:{version}")
        elif kind == "it.config.update":
            version = str(action.input["secret_version"])
            self.state.config_version = version
            self.state.resource_version += 1
            self.state.event_log.append(f"configured:{version}")
            fault = action.input.get("fault")
            if fault == "unknown_after_apply":
                self.state.uncertain_keys.add(idempotency_key)
                raise AmbiguousProviderOutcome("configuration response lost; outcome unknown")
            effect = self._effect(idempotency_key, "service_config_updated", version)
            if fault == "timeout_after_success":
                self.state.effects[idempotency_key] = effect
                raise AmbiguousProviderOutcome("configuration response lost after success")
        elif kind == "it.service.restart":
            self.state.runtime_version = self.state.config_version
            self.state.restart_count += 1
            self.state.healthy = self.state.fault != "health_failure"
            self.state.resource_version += 1
            self.state.event_log.append(f"restarted:{self.state.runtime_version}")
            effect = self._effect(idempotency_key, "service_restarted", self.state.runtime_version)
        elif kind == "it.secret.revoke":
            version = str(action.input["old_version"])
            self.state.old_revoked = True
            self.state.disabled_versions.add(version)
            self.state.resource_version += 1
            self.state.event_log.append(f"revoked:{version}")
            effect = self._effect(idempotency_key, "secret_version_revoked", version)
        else:
            raise ValueError(f"unsupported IT action: {kind}")
        self.state.effects[idempotency_key] = effect
        return effect

    def reconcile(self, action: Action, *, idempotency_key: str) -> ReconciliationResult:
        effect = self.state.effects.get(idempotency_key)
        if effect is not None:
            return ReconciliationResult(
                certainty="confirmed",
                external_id=effect.external_id,
                effect_type=effect.effect_type,
                observed_version=effect.observed_version,
                data=effect.data,
            )
        if idempotency_key in self.state.uncertain_keys:
            return ReconciliationResult(
                certainty="unknown",
                effect_type="service_config_updated",
                observed_version=str(self.state.resource_version),
                data={"reason": "provider cannot correlate the deployment"},
            )
        return ReconciliationResult(certainty="absent")

    def _effect(self, key: str, effect_type: str, value: str) -> ProviderEffect:
        self.state.resource_version += 1
        return ProviderEffect(
            external_id=f"it:{effect_type}:{value}",
            effect_type=effect_type,
            observed_version=str(self.state.resource_version),
            data={"provider": CONNECTOR_NAME, "value": value, "idempotency_key": key},
        )


class ItSecretVersionCompensator:
    def __init__(self, state: ItOperationsState) -> None:
        self.state = state

    def policy(self, lease: LeasedCompensation) -> CompensationPolicyResult:
        return CompensationPolicyResult(
            True, "it.compensation.disable_unused.v1", "unused new version may be disabled"
        )

    def preconditions_hold(self, lease: LeasedCompensation) -> bool:
        del lease
        return (
            self.state.config_version == self.state.old_version
            and self.state.runtime_version == self.state.old_version
            and not self.state.old_revoked
        )

    def compensate(self, lease: LeasedCompensation) -> CompensationProviderResult:
        self.state.disabled_versions.add(self.state.new_version)
        self.state.resource_version += 1
        self.state.event_log.append(f"disabled:{self.state.new_version}")
        return CompensationProviderResult(
            external_id=f"it:secret_version_disabled:{self.state.new_version}",
            data={"compensation_id": lease.compensation_id},
        )

    def verify(self, lease: LeasedCompensation) -> tuple[bool, dict[str, object]]:
        del lease
        disabled = self.state.new_version in self.state.disabled_versions
        return disabled, {"source": "independent_secret_metadata", "disabled": disabled}


class ItRotationVerifier:
    def __init__(self, state: ItOperationsState) -> None:
        self.state = state

    def verify(self, request: VerificationRequest) -> VerificationResult:
        profile = str(request.expectation["profile"])
        new_version = str(request.expectation["new_version"])
        if profile == "service_health":
            passed = (
                self.state.config_version == new_version
                and self.state.runtime_version == new_version
                and self.state.healthy
            )
        elif profile == "old_revoked":
            passed = (
                self.state.old_revoked
                and self.state.verified_health_version == new_version
                and self.state.runtime_version == new_version
                and self.state.healthy
            )
        else:
            passed = False
        return VerificationResult(
            status="passed" if passed else "failed",
            evidence={
                "source": "independent_it_state_read",
                "observed_at": datetime.now(UTC).isoformat(),
                "projection": self.state.projection(),
                "execute_response_used": False,
            },
            checked_at=datetime.now(UTC),
        )


def _preflight(
    intent: Intent,
    plan: PlanRevision,
    snapshots: tuple[StateSnapshot, ...],
) -> tuple[PolicyFinding, ...]:
    del intent
    from .preflight import it_policy_findings

    return it_policy_findings(plan, snapshots)


def _project(
    intent: Intent,
    plan: PlanRevision,
    snapshots: tuple[StateSnapshot, ...],
    findings: tuple[PolicyFinding, ...],
) -> dict[str, object]:
    del intent, findings
    return {
        "connector": f"{CONNECTOR_NAME}@{CONNECTOR_VERSION}",
        "action_order": [action.action_id for action in plan.actions],
        "irreversible_actions": [
            action.action_id for action in plan.actions if action.reversibility == "irreversible"
        ],
        "state_version": snapshots[0].resource_version,
    }


def build_it_connector(state: ItOperationsState) -> ConnectorRegistry:
    adapter = ItOperationsAdapter(state)
    registry = ConnectorRegistry(
        IT_CONNECTOR_MANIFEST,
        observer=adapter,
        preflight=_preflight,
        projector=_project,
    )
    for manifest in IT_CONNECTOR_MANIFEST.actions:
        registry.register_action(manifest.semantic_type, adapter)
    registry.register_compensator("secret_version_created", ItSecretVersionCompensator(state))
    registry.register_verifier(VERIFIER_NAME, VERIFIER_VERSION, ItRotationVerifier(state))
    return registry


__all__ = [
    "CONNECTOR_NAME",
    "CONNECTOR_VERSION",
    "IT_CONNECTOR_MANIFEST",
    "ItOperationsAdapter",
    "ItOperationsState",
    "VERIFIER_NAME",
    "VERIFIER_VERSION",
    "build_it_connector",
]
