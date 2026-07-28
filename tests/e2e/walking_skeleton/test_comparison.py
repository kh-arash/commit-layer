from demo.property_operations import run_comparison


def test_same_faulty_plan_is_wrong_direct_and_correct_protected() -> None:
    result = run_comparison()

    assert result["same_serialized_faulty_plan"] is True
    assert result["direct"]["plan_digest"] == result["protected"]["original_plan_digest"]
    assert result["direct"]["unsafe_demo_only"] is True
    assert result["direct"]["reported_success"] is True
    assert result["direct"]["business_outcome_correct"] is False
    assert len(result["direct"]["final_state"]["active_work_orders"]) == 2

    assert result["protected"]["reported_success"] is True
    assert result["protected"]["business_outcome_correct"] is True
    assert len(result["protected"]["final_state"]["active_work_orders"]) == 1
    assert len(result["protected"]["final_state"]["dispatches"]) == 1
    assert result["protected"]["transaction_state"] == "VERIFIED"
    assert (
        result["protected"]["safe_change_set"]["original_plan_digest"]
        != result["protected"]["safe_change_set"]["replacement_plan_digest"]
    )
    assert [event["event_type"] for event in result["protected"]["timeline"]] == [
        "INTENT_CONFIRMED",
        "PLAN_SUBMITTED",
        "POLICY_EVALUATED",
        "PLAN_REMEDIATION_PROPOSED",
        "PLAN_REVISION_ACCEPTED",
        "ACTIONS_EXECUTED",
        "EXPECTED_OUTCOMES_CHECKED",
    ]
