from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta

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
from demo.it_operations.connector import (
    VERIFIER_NAME,
    VERIFIER_VERSION,
    ItOperationsState,
    build_it_connector,
)
from demo.it_operations.plans import build_rotation_plan_json
from demo.it_operations.preflight import it_rotation_intent
from packages.application import deserialize_plan

NOW = datetime(2026, 7, 29, 9, 0, tzinfo=UTC)


def test_it_manifest_and_restart_idempotency_conform() -> None:
    state = ItOperationsState()
    connector = build_it_connector(state)
    assert_manifest_contract(connector)
    plan = deserialize_plan(build_rotation_plan_json(), transaction_id="it-conformance")
    snapshots = (
        connector.capture_state_snapshot("payments-api", observed_at=NOW, ttl=timedelta(minutes=5)),
    )
    intent = it_rotation_intent()
    findings = assert_preflight_determinism(connector, intent, plan, snapshots)
    projection = connector.project(intent, plan, snapshots, findings)
    assert findings == ()
    assert projection["connector"] == "it_demo@0.7.0"
    create, configure, restart = plan.actions
    connector.execute(create, idempotency_key="it-conformance:create")
    connector.execute(configure, idempotency_key="it-conformance:configure")

    assert_action_idempotency(connector, restart, idempotency_key="it-conformance:restart")
    assert state.restart_count == 1


def test_it_ambiguous_success_reconciles_without_duplicate_deployment() -> None:
    state = ItOperationsState()
    connector = build_it_connector(state)
    plan = deserialize_plan(build_rotation_plan_json(), transaction_id="it-ambiguous")
    create, configure, _restart = plan.actions
    connector.execute(create, idempotency_key="it-ambiguous:create")
    configure = replace(
        configure,
        input={**dict(configure.input), "fault": "timeout_after_success"},
    )

    assert_ambiguous_write_reconciles(
        connector,
        configure,
        idempotency_key="it-ambiguous:configure",
    )
    assert state.config_version == state.new_version
    assert state.event_log.count(f"configured:{state.new_version}") == 1


def test_it_compensation_and_independent_health_verifier_conform() -> None:
    state = ItOperationsState()
    connector = build_it_connector(state)
    plan = deserialize_plan(build_rotation_plan_json(), transaction_id="it-outcome")
    create, configure, restart = plan.actions
    created = connector.execute(create, idempotency_key="it-comp:create")
    effect = ExternalEffect(
        effect_id="effect:create",
        transaction_id="it-comp",
        action_id=create.action_id,
        attempt_id="attempt:create",
        connector_name="it_demo",
        external_id=created.external_id,
        effect_type=created.effect_type,
        certainty="confirmed",
        idempotency_key="it-comp:create",
        observed_version=created.observed_version,
        data=created.data,
        first_seen_at=NOW,
    )
    lease = LeasedCompensation(
        compensation_id="compensation:create",
        workspace_id="conformance",
        transaction_id="it-comp",
        effect=effect,
        compensating_action_id="it.secret.disable_version",
        attempt_no=1,
        idempotency_key="it-comp:disable",
        lease_owner="conformance-worker",
        mode="execute",
    )
    assert_compensation(connector.compensation_handler("secret_version_created"), lease)

    state = ItOperationsState()
    connector = build_it_connector(state)
    connector.execute(create, idempotency_key="it-verify:create")
    connector.execute(configure, idempotency_key="it-verify:configure")
    connector.execute(restart, idempotency_key="it-verify:restart")
    assert_verifier(
        connector.outcome_verifier(VERIFIER_NAME, VERIFIER_VERSION),
        VerificationRequest(
            workspace_id="conformance",
            transaction_id="it-outcome",
            verifier_name=VERIFIER_NAME,
            verifier_version=VERIFIER_VERSION,
            expectation={
                "profile": "service_health",
                "service_id": state.service_id,
                "new_version": state.new_version,
                "old_version": state.old_version,
            },
            deadline_at=NOW + timedelta(seconds=30),
            idempotency_key="it-verify:health",
            expected_version=1,
        ),
        expected_status="passed",
    )
