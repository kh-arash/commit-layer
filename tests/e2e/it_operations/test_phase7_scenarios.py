from __future__ import annotations

from demo.it_operations.scenario import run_phase7_scenarios
from packages.persistence_postgres import DurableExecutionRepository


def test_phase7_it_rotation_scenarios_meet_acceptance(
    phase3_repository: DurableExecutionRepository,
) -> None:
    result = run_phase7_scenarios(
        phase3_repository,
        workspace_id="phase7-e2e",
        run_id="technical-acceptance",
    )

    assert result["phase"] == 7
    assert result["acceptance"] == {
        "safe_rotation_verified": True,
        "early_revocation_blocked": True,
        "wrong_ordering_blocked": True,
        "duplicate_restart_idempotent": True,
        "health_failure_prevented_revoke": True,
        "unknown_deployment_blocked_dependents": True,
        "all_receipts_valid": True,
        "generic_contract_changes": 0,
        "property_regression_required": True,
    }
    safe = result["scenarios"]["safe_rotation"]
    assert safe["state_before_revoke"][-1] == "health_verified:secret-v2"
    assert safe["provider_state"]["event_log"][-1] == "revoked:secret-v1"
    duplicate = result["scenarios"]["duplicate_restart"]
    assert duplicate["original_decision"] == "deny"
    assert duplicate["active_decision"] == "allow"
    assert duplicate["provider_state"]["restart_count"] == 1
    health = result["scenarios"]["deployment_success_health_failure"]
    assert health["verification"] == "failed"
    assert health["provider_state"]["old_revoked"] is False
    partial = result["scenarios"]["partial_unknown_deployment"]
    restart = next(
        action
        for action in partial["transaction"]["actions"]
        if action["action_id"] == "it_restart"
    )
    assert restart["state"] == "PENDING"
    assert partial["provider_state"]["old_revoked"] is False
    assert result["contract_change_ledger"]["generic_contract_changes"] == []
    assert "limited to two synthetic verticals" in result["generality_claim"]
