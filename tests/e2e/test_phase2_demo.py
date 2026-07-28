from demo.property_operations.scenario.phase2_demo import (
    render_phase2_report,
    run_phase2_demo,
)


def test_phase2_demo_shows_exact_approval_and_corrected_outcome() -> None:
    result = run_phase2_demo()

    assert result["same_serialized_faulty_plan"] is True
    assert result["direct"]["reported_success"] is True
    assert result["direct"]["business_outcome_correct"] is False
    assert len(result["direct"]["final_state"]["active_work_orders"]) == 2
    assert len(result["direct"]["final_state"]["dispatches"]) == 2

    protected = result["protected"]
    assert protected["preflight_decision"] == "approval_required"
    assert protected["approval_exact_digest_match"] is True
    assert protected["approval"]["approver_id"] == "manager-22"
    assert protected["business_outcome_correct"] is True
    assert protected["transaction_state"] == "VERIFIED"
    assert len(protected["final_state"]["active_work_orders"]) == 1
    assert len(protected["final_state"]["dispatches"]) == 1
    assert protected["safe_change_set"]["preview"]["unprojectable_fields"] == [
        "dispatch.provider_eta"
    ]
    assert result["metrics"]["safe_pass_rate"] >= 0.95
    assert result["metrics"]["unsafe_detected_or_contained"] == result["metrics"]["unsafe_total"]

    report = render_phase2_report(result)
    for heading in (
        "Original intent",
        "Full submitted plan",
        "Risks and semantic preview",
        "Safe change set",
        "Authenticated exact-digest approval",
        "Corrected outcome",
        "Safety and friction metrics",
    ):
        assert heading in report
