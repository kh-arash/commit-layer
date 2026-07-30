from __future__ import annotations

from commitlayer.connectors import assert_manifest_contract
from demo.it_operations.connector import ItOperationsState, build_it_connector
from demo.it_operations.plans import build_revoke_plan_json, build_rotation_plan_json
from demo.it_operations.preflight import run_it_preflight
from demo.property_operations.connector import build_property_connector


def test_both_verticals_register_against_the_same_unchanged_contract() -> None:
    property_connector = build_property_connector("http://127.0.0.1:1")
    it_connector = build_it_connector(ItOperationsState())

    assert_manifest_contract(property_connector)
    assert_manifest_contract(it_connector)
    assert property_connector.manifest.name == "property_demo"
    assert it_connector.manifest.name == "it_demo"
    assert property_connector.action_types.isdisjoint(it_connector.action_types)


def test_it_rotation_is_two_stages_and_early_revoke_fails_closed() -> None:
    state = ItOperationsState()
    connector = build_it_connector(state)
    rotation = run_it_preflight(
        build_rotation_plan_json(),
        transaction_id="cross-vertical-rotation",
        connector=connector,
    )
    early = run_it_preflight(
        build_revoke_plan_json(early=True),
        transaction_id="cross-vertical-early",
        connector=connector,
    )

    assert rotation.transaction.state == "READY"
    assert all(
        action.reversibility != "irreversible" for action in rotation.executable_plan.actions
    )
    assert early.transaction.state == "BLOCKED"
    assert "OLD_SECRET_REVOCATION_NOT_SAFE" in {
        finding.message_code for finding in early.active_evaluation.findings
    }
    assert state.old_revoked is False


def test_duplicate_restart_creates_visible_plan_revision() -> None:
    result = run_it_preflight(
        build_rotation_plan_json(duplicate_restart=True),
        transaction_id="cross-vertical-duplicate",
        connector=build_it_connector(ItOperationsState()),
    )

    assert result.original_plan.revision == 1
    assert result.executable_plan.revision == 2
    assert result.original_plan.canonical_digest != result.executable_plan.canonical_digest
    assert result.change_set.changes == (
        {
            "operation": "remove_action",
            "action_id": "it_restart_duplicate",
            "reason": "restart once",
        },
    )
    assert result.transaction.state == "READY"
