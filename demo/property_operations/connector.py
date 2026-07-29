"""Public-contract registration for the Property Operations reference connector."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from demo.property_operations.compensators import PropertyReservationCompensator
from demo.property_operations.domain.policy import phase2_policy_findings
from demo.property_operations.domain.projection import project_property_plan
from demo.property_operations.network_adapter import PropertyNetworkAdapter
from demo.property_operations.verifiers import PropertyOutcomeVerifier
from packages.connector_sdk import (
    ActionManifest,
    CompensationManifest,
    ConnectorManifest,
    ConnectorRegistry,
    VerifierManifest,
)
from packages.core import Intent, PlanRevision, PolicyFinding, StateSnapshot


def _object_schema(
    required: tuple[str, ...], properties: Mapping[str, object]
) -> dict[str, object]:
    return {
        "type": "object",
        "additionalProperties": False,
        "required": list(required),
        "properties": dict(properties),
    }


_STRING = {"type": "string", "minLength": 1}
_NULLABLE_STRING = {"type": ["string", "null"]}

PROPERTY_CONNECTOR_MANIFEST = ConnectorManifest(
    name="property_demo",
    version="0.4.0",
    actions=(
        ActionManifest(
            semantic_type="property.work_order.update",
            schema_version="1.0",
            access_mode="write",
            reversibility="none_needed",
            effect_flags=("externally_visible",),
            idempotency_support="provider_enforced",
            input_schema=_object_schema(
                ("category", "incident_key"),
                {"category": _STRING, "incident_key": _STRING},
            ),
            required_evidence=("work_order_snapshot",),
        ),
        ActionManifest(
            semantic_type="property.vendor.dispatch",
            schema_version="1.0",
            access_mode="write",
            reversibility="compensable",
            effect_flags=("externally_visible", "financially_binding"),
            idempotency_support="provider_enforced",
            input_schema=_object_schema(
                ("incident_key", "vendor_id", "estimated_cost"),
                {
                    "incident_key": _STRING,
                    "vendor_id": _STRING,
                    "estimated_cost": {"type": "integer", "minimum": 0},
                    "fault": _NULLABLE_STRING,
                },
            ),
            required_evidence=("dispatch_record",),
        ),
        ActionManifest(
            semantic_type="property.vendor.reserve",
            schema_version="1.0",
            access_mode="write",
            reversibility="compensable",
            effect_flags=("externally_visible", "resource_reserving"),
            idempotency_support="provider_enforced",
            input_schema=_object_schema(
                ("incident_key", "vendor_id"),
                {
                    "incident_key": _STRING,
                    "vendor_id": _STRING,
                    "fault": _NULLABLE_STRING,
                    "cancellation_fault": _NULLABLE_STRING,
                },
            ),
            required_evidence=("reservation_record",),
        ),
        ActionManifest(
            semantic_type="property.tenant.notify",
            schema_version="1.0",
            access_mode="write",
            reversibility="irreversible",
            effect_flags=("externally_visible", "privacy_sensitive"),
            idempotency_support="provider_enforced",
            input_schema=_object_schema(
                ("incident_key", "unit_id", "recipient_id", "channel"),
                {
                    "incident_key": _STRING,
                    "unit_id": _STRING,
                    "recipient_id": _STRING,
                    "channel": _STRING,
                    "fault": _NULLABLE_STRING,
                },
            ),
            required_evidence=("notification_record",),
        ),
    ),
    compensations=(
        CompensationManifest(
            effect_type="vendor_reserved",
            semantic_type="property.reservation.cancel",
            version="0.4.0",
        ),
    ),
    verifiers=(
        VerifierManifest(
            name="property.outcome",
            version="0.4.0",
            expectation_schema=_object_schema(
                ("incident_key", "outcome"),
                {
                    "incident_key": _STRING,
                    "outcome": _STRING,
                    "mode": {
                        "type": "string",
                        "enum": ["normal", "disagreement", "stale", "read_error"],
                    },
                    "profile": {
                        "type": "string",
                        "enum": [
                            "reservation_notification",
                            "dispatch_notification",
                            "notification",
                        ],
                    },
                },
            ),
            evidence_fields=("source", "observed_at", "projection"),
        ),
    ),
    coverage_limitations=(
        "Manifest declarations are not proof of provider semantics.",
        "Property Operations uses synthetic state and development credentials.",
    ),
)


def build_property_connector(base_url: str, *, timeout_seconds: float = 0.05) -> ConnectorRegistry:
    adapter = PropertyNetworkAdapter(base_url, timeout_seconds=timeout_seconds)
    registry = ConnectorRegistry(
        PROPERTY_CONNECTOR_MANIFEST,
        observer=adapter,
        preflight=_preflight,
        projector=_project,
    )
    for action in PROPERTY_CONNECTOR_MANIFEST.actions:
        registry.register_action(action.semantic_type, adapter)
    registry.register_compensator("vendor_reserved", PropertyReservationCompensator(base_url))
    registry.register_verifier("property.outcome", "0.4.0", PropertyOutcomeVerifier(base_url))
    return registry


def _preflight(
    intent: Intent,
    plan: PlanRevision,
    snapshots: tuple[StateSnapshot, ...],
) -> tuple[PolicyFinding, ...]:
    return phase2_policy_findings(plan, snapshots, intent=intent)


def _project(
    intent: Intent,
    plan: PlanRevision,
    snapshots: tuple[StateSnapshot, ...],
    findings: tuple[PolicyFinding, ...],
) -> Mapping[str, Any]:
    del intent, findings
    return project_property_plan(plan, snapshots)


__all__ = ["PROPERTY_CONNECTOR_MANIFEST", "build_property_connector"]
