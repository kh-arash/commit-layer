from __future__ import annotations

import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import httpx

from commitlayer.connectors import (
    LeasedCompensation,
    VerificationRequest,
    assert_action_idempotency,
    assert_ambiguous_write_reconciles,
    assert_compensation,
    assert_manifest_contract,
    assert_preflight_determinism,
    assert_verifier,
)
from commitlayer.core import ExternalEffect
from demo.property_operations.connector import build_property_connector
from demo.property_operations.domain.phase3_plans import build_phase3_plan_json
from demo.property_operations.domain.phase4_plans import build_phase4_plan_json
from demo.property_operations.scenario.phase2_demo import phase2_intent
from demo.property_operations.seed import reset_provider
from packages.application import deserialize_plan
from packages.core.canonical import to_primitive

NOW = datetime(2026, 7, 29, 9, 0, tzinfo=UTC)


def _reset(provider_url: str) -> None:
    reset_provider(provider_url)


def test_property_manifest_registration_preflight_and_projection_conform(
    property_provider_url: str,
) -> None:
    _reset(property_provider_url)
    connector = build_property_connector(property_provider_url)
    assert_manifest_contract(connector)
    plan = deserialize_plan(build_phase4_plan_json(), transaction_id="conformance-preflight")
    snapshots = (
        connector.capture_state_snapshot(
            "leak:P-104:4B", observed_at=NOW, ttl=timedelta(minutes=5)
        ),
    )
    findings = assert_preflight_determinism(connector, phase2_intent(), plan, snapshots)
    projection = connector.project(phase2_intent(), plan, snapshots, findings)

    assert findings == ()
    assert projection["state_snapshots"][0]["resource_version"] == "1"
    assert connector.manifest.canonical_digest.startswith("sha256:")
    assert {item.semantic_type for item in connector.manifest.actions} == {
        "property.work_order.update",
        "property.vendor.dispatch",
        "property.vendor.reserve",
        "property.tenant.notify",
    }


def test_property_execute_idempotency_and_timeout_reconciliation_conform(
    property_provider_url: str,
) -> None:
    _reset(property_provider_url)
    connector = build_property_connector(property_provider_url)
    phase4 = deserialize_plan(build_phase4_plan_json(), transaction_id="conformance-actions")
    update = phase4.actions[0]
    assert_action_idempotency(connector, update, idempotency_key="conformance:update")

    phase3 = deserialize_plan(
        build_phase3_plan_json(fault="timeout_after_success"),
        transaction_id="conformance-timeout",
    )
    dispatch = next(
        action for action in phase3.actions if action.semantic_type == "property.vendor.dispatch"
    )
    dispatch = replace(dispatch, connector_version="0.4.0")
    assert_ambiguous_write_reconciles(
        connector,
        dispatch,
        idempotency_key="conformance:dispatch-timeout",
    )
    state = httpx.get(f"{property_provider_url}/state", timeout=2).json()
    assert len(state["dispatches"]) == 1


def test_property_compensation_and_independent_verifier_conform(
    property_provider_url: str,
) -> None:
    _reset(property_provider_url)
    connector = build_property_connector(property_provider_url)
    plan = deserialize_plan(build_phase4_plan_json(), transaction_id="conformance-outcome")
    effects = {}
    for action in plan.actions:
        effects[action.action_id] = connector.execute(
            action,
            idempotency_key=f"conformance:{action.action_id}",
        )
    assert_verifier(
        connector.outcome_verifier("property.outcome", "0.4.0"),
        VerificationRequest(
            workspace_id="conformance",
            transaction_id="conformance-outcome",
            verifier_name="property.outcome",
            verifier_version="0.4.0",
            expectation={
                "incident_key": "leak:P-104:4B",
                "outcome": "one active work order, active reservation, current tenant notified",
                "mode": "normal",
            },
            deadline_at=datetime.now(UTC) + timedelta(seconds=30),
            idempotency_key="conformance:verify",
            expected_version=1,
        ),
        expected_status="passed",
    )

    _reset(property_provider_url)
    reservation_action = plan.actions[1]
    reservation_effect = connector.execute(
        reservation_action,
        idempotency_key="conformance:reservation",
    )
    effect = ExternalEffect(
        effect_id="effect:reservation",
        transaction_id="conformance-compensation",
        action_id=reservation_action.action_id,
        attempt_id="attempt:reservation",
        connector_name="property_demo",
        external_id=reservation_effect.external_id,
        effect_type=reservation_effect.effect_type,
        certainty="confirmed",
        idempotency_key="conformance:reservation",
        observed_version=reservation_effect.observed_version,
        data=reservation_effect.data,
        first_seen_at=NOW,
    )
    lease = LeasedCompensation(
        compensation_id="compensation:reservation",
        workspace_id="conformance",
        transaction_id="conformance-compensation",
        effect=effect,
        compensating_action_id="property.reservation.cancel",
        attempt_no=1,
        idempotency_key="conformance:cancel-reservation",
        lease_owner="conformance-worker",
        mode="execute",
    )
    assert_compensation(connector.compensation_handler("vendor_reserved"), lease)
    state = httpx.get(f"{property_provider_url}/state", timeout=2).json()
    assert state["reservations"][0]["status"] == "canceled"


def test_manifest_input_schemas_are_strict_json_objects() -> None:
    connector = build_property_connector("http://127.0.0.1:1")
    for action in connector.manifest.actions:
        schema = json.loads(json.dumps(to_primitive(action.input_schema)))
        assert schema["type"] == "object"
        assert schema["additionalProperties"] is False
        assert schema["required"]
