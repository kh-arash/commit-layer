from __future__ import annotations

from datetime import UTC, datetime

import httpx

from demo.property_operations.compensators import PropertyReservationCompensator
from demo.property_operations.scenario.phase4_demo import (
    compensate_transaction,
    drive_execution,
    prepare_phase4_transaction,
    run_phase4_demo,
)
from packages.application.compensation import run_compensation_once
from packages.persistence_postgres import DurableExecutionRepository

NOW = datetime(2026, 7, 28, 16, 0, tzinfo=UTC)


def test_phase4_demo_reaches_verified_compensated_and_residual_manual_review(
    phase3_repository: DurableExecutionRepository,
    property_provider_url: str,
) -> None:
    result = run_phase4_demo(
        phase3_repository,
        provider_url=property_provider_url,
        workspace_id="phase4-acceptance",
    )

    verified = result["verified"]
    assert verified["verification"] == "passed"
    assert verified["transaction"]["state"] == "VERIFIED"
    assert verified["transaction"]["residual_effects"] == []
    assert verified["receipt_valid"] is True
    assert verified["receipt"]["signature"] is None

    compensated = result["compensated_before_irreversible"]
    assert compensated["failure_state"] == "MANUAL_REVIEW"
    assert compensated["transaction"]["state"] == "COMPENSATED"
    assert compensated["transaction"]["residual_effects"] == []
    assert compensated["receipt_valid"] is True
    assert compensated["receipt"]["canonical"]["coverage_limitations"]

    residual = result["residual_after_irreversible"]
    assert residual["verification"] == "failed"
    assert residual["transaction"]["state"] == "MANUAL_REVIEW"
    assert len(residual["transaction"]["residual_effects"]) == 1
    assert residual["receipt_valid"] is True


def test_irreversible_notification_is_blocked_without_reservation_gate(
    phase3_repository: DurableExecutionRepository,
    property_provider_url: str,
) -> None:
    httpx.post(f"{property_provider_url}/reset", timeout=2).raise_for_status()
    result = prepare_phase4_transaction(
        phase3_repository,
        workspace_id="phase4-gate",
        transaction_id="phase4-gate:transaction",
        omit_irreversible_gate=True,
        now=NOW,
    )
    state = httpx.get(f"{property_provider_url}/state", timeout=2).json()

    assert result["state"] == "BLOCKED"
    assert state["notifications"] == []


def test_failed_compensation_and_unsafe_race_are_durable_manual_review(
    phase3_repository: DurableExecutionRepository,
    property_provider_url: str,
) -> None:
    httpx.post(f"{property_provider_url}/reset", timeout=2).raise_for_status()
    failed_workspace = "phase4-cancel-failure"
    failed_tx = "phase4-cancel-failure:transaction"
    prepare_phase4_transaction(
        phase3_repository,
        workspace_id=failed_workspace,
        transaction_id=failed_tx,
        notification_fault="fail_before_effect",
        cancellation_fault="fail",
        now=NOW,
    )
    drive_execution(
        phase3_repository,
        provider_url=property_provider_url,
        workspace_id=failed_workspace,
        transaction_id=failed_tx,
        now=NOW,
    )
    failed = compensate_transaction(
        phase3_repository,
        provider_url=property_provider_url,
        workspace_id=failed_workspace,
        transaction_id=failed_tx,
    )
    assert failed["state"] == "MANUAL_REVIEW"
    assert failed["compensations"][0]["state"] == "MANUAL_REVIEW"
    assert failed["compensations"][0]["residual_effect"] is True

    httpx.post(f"{property_provider_url}/reset", timeout=2).raise_for_status()
    race_workspace = "phase4-cancel-race"
    race_tx = "phase4-cancel-race:transaction"
    prepare_phase4_transaction(
        phase3_repository,
        workspace_id=race_workspace,
        transaction_id=race_tx,
        notification_fault="fail_before_effect",
        now=NOW,
    )
    drive_execution(
        phase3_repository,
        provider_url=property_provider_url,
        workspace_id=race_workspace,
        transaction_id=race_tx,
        now=NOW,
    )
    view = phase3_repository.transaction_view(race_workspace, race_tx)
    phase3_repository.request_compensation(
        workspace_id=race_workspace,
        transaction_id=race_tx,
        idempotency_key="race-compensation",
        expected_version=int(view["version"]),
        compensators={"vendor_reserved": "property.reservation.cancel"},
        reason="race fixture",
        now=NOW,
    )
    reservation_id = httpx.get(f"{property_provider_url}/state", timeout=2).json()["reservations"][
        0
    ]["reservation_id"]
    httpx.post(
        f"{property_provider_url}/reservations/{reservation_id}/consume", timeout=2
    ).raise_for_status()
    result = run_compensation_once(
        phase3_repository,
        PropertyReservationCompensator(property_provider_url),
        workspace_id=race_workspace,
        transaction_id=race_tx,
        worker_id="race-worker",
        now=NOW,
    )
    race = phase3_repository.transaction_view(race_workspace, race_tx)
    assert result.status == "manual_review"
    assert race["compensations"][0]["precondition_status"] == "failed"
    assert race["residual_effects"]
