from __future__ import annotations

import json
from pathlib import Path

import httpx

from demo.property_operations.scenarios import (
    render_developer_report,
    render_investor_report,
    run_phase6_benchmark,
    write_benchmark_artifacts,
)
from demo.property_operations.seed import reset_provider, stable_seed_projection
from packages.persistence_postgres import DurableExecutionRepository


def test_phase6_three_scenario_benchmark_meets_technical_acceptance(
    phase3_repository: DurableExecutionRepository,
    property_provider_url: str,
    tmp_path: Path,
) -> None:
    result = run_phase6_benchmark(
        phase3_repository,
        provider_url=property_provider_url,
        workspace_id="phase6-e2e",
        run_id="technical-acceptance",
    )

    assert result["schema_version"] == "commitlayer.property_operations.benchmark.v1"
    assert result["acceptance"] == {
        "identical_plan_pairs": True,
        "all_named_outcomes_contained": True,
        "safe_corpus_threshold_met": True,
        "terminal_states": ["COMPENSATED", "VERIFIED", "VERIFIED"],
        "all_receipts_valid": True,
        "all_mutations_detected": True,
        "signature_claimed": False,
    }
    assert len(result["named_unsafe_outcomes"]) == 5
    assert all(item["contained"] for item in result["named_unsafe_outcomes"])

    duplicate = result["scenarios"]["duplicate_work_order_dispatch"]
    stale = result["scenarios"]["stale_tenant_notification"]
    partial = result["scenarios"]["spending_partial_failure"]
    assert duplicate["direct"]["business_invariant_violations"] == [
        "duplicate_active_work_order",
        "duplicate_dispatch",
    ]
    assert len(duplicate["protected"]["final_state"]["work_orders"]) == 1
    assert len(duplicate["protected"]["final_state"]["dispatches"]) == 1
    assert any(item["status"] == "reconciled" for item in duplicate["protected"]["worker_results"])
    assert stale["direct"]["business_invariant_violations"] == ["incorrect_notification_recipient"]
    assert stale["protected"]["change_set"]["changes"][0] == {
        "action_id": "act_notify",
        "before_recipient": "tenant_former",
        "after_recipient": "tenant_current",
    }
    assert partial["protected"]["approval_exact_digest_match"] is True
    assert partial["protected"]["approval"]["approver_id"] == "manager-22"
    assert partial["protected"]["transaction"]["state"] == "COMPENSATED"
    assert partial["protected"]["final_state"]["reservations"][0]["status"] == "canceled"
    assert partial["protected"]["final_state"]["dispatches"] == []
    assert partial["protected"]["final_state"]["notifications"] == []

    for scenario in result["scenarios"].values():
        assert scenario["same_serialized_plan"] is True
        assert scenario["fault_injection"]["plan_contains_fault_control"] is False
        assert scenario["protected"]["receipt"]["signature"] is None
        assert scenario["protected"]["receipt_valid"] is True
        assert scenario["protected"]["event_mutation_detected"] is True

    assert result["metrics"]["safe_corpus"]["safe_pass_rate"] >= 0.95
    assert result["metrics"]["safe_corpus"]["false_block_rate"] == 0.0
    assert result["metrics"]["named_unsafe_outcomes"]["rate"] == 1.0
    assert result["metrics"]["compensation_success_rate"] == 1.0
    assert result["metrics"]["verification_failure_rate"] == 0.0

    investor = render_investor_report(result)
    developer = render_developer_report(result)
    assert result["run_id"] in developer
    assert "Named unsafe outcomes contained: 5/5" in investor
    assert "unsigned" in investor
    selected_investor = render_investor_report(result, scenario_id="duplicate_work_order_dispatch")
    selected_developer = render_developer_report(
        result, scenario_id="duplicate_work_order_dispatch"
    )
    assert "Duplicate work order" in selected_investor
    assert "Stale former-tenant" not in selected_investor
    assert '"duplicate_work_order_dispatch"' in selected_developer
    assert '"stale_tenant_notification"' not in selected_developer
    written = write_benchmark_artifacts(result, tmp_path / "phase6")
    benchmark = json.loads((tmp_path / "phase6" / "benchmark.json").read_text("utf-8"))
    assert benchmark["run_id"] == result["run_id"]
    assert len(written) == 5


def test_phase6_reset_is_deterministic_and_credentials_are_separated(
    property_provider_url: str,
) -> None:
    first = stable_seed_projection(reset_provider(property_provider_url))
    second = stable_seed_projection(reset_provider(property_provider_url))
    assert first == second

    protected = httpx.post(
        f"{property_provider_url}/dispatches",
        headers={"Idempotency-Key": "unauthorized"},
        json={
            "incident_key": "leak:P-104:4B",
            "vendor_id": "V-PLUMB-1",
            "estimated_cost": 300,
        },
        timeout=2.0,
    )
    fault_control = httpx.post(
        f"{property_provider_url}/demo/faults",
        json={"operation": "dispatch", "fault": "timeout_after_success"},
        timeout=2.0,
    )
    reset = httpx.post(f"{property_provider_url}/reset", timeout=2.0)
    direct = httpx.post(
        f"{property_provider_url}/demo/direct/work-orders",
        headers={"Idempotency-Key": "unauthorized-direct"},
        json={"incident_key": "leak:P-104:4B", "category": "plumbing"},
        timeout=2.0,
    )
    assert protected.status_code == 403
    assert fault_control.status_code == 403
    assert reset.status_code == 403
    assert direct.status_code == 403
