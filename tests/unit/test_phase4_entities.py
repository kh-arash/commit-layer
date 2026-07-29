from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from packages.core import Compensation, Receipt, Verification

NOW = datetime(2026, 7, 28, 12, 0, tzinfo=UTC)


def test_phase4_entities_are_immutable_and_verification_is_fail_closed() -> None:
    compensation = Compensation(
        compensation_id="comp-1",
        transaction_id="tx-1",
        external_effect_id="effect-1",
        compensating_action_id="property.reservation.cancel",
        state="PENDING",
        reason="partial failure",
        attempt_no=1,
        idempotency_key="comp-key",
        policy_decision="pending",
        precondition_status="pending",
        verification_status="pending",
        residual_effect=True,
        created_at=NOW,
    )
    verification = Verification(
        verification_id="verification-1",
        transaction_id="tx-1",
        verifier_name="property.outcome",
        verifier_version="0.4.0",
        expectation_digest="sha256:expectation",
        status="passed",
        evidence={"source": {"name": "property"}},
        checked_at=NOW,
        deadline_at=NOW + timedelta(seconds=30),
    )
    receipt = Receipt(
        receipt_id="receipt-1",
        transaction_id="tx-1",
        canonical={"signature": None},
        root_event_hash="sha256:event",
        digest="sha256:receipt",
        issued_at=NOW,
    )

    assert compensation.residual_effect is True
    assert receipt.canonical["signature"] is None
    with pytest.raises(TypeError):
        verification.evidence["source"]["name"] = "tampered"
    with pytest.raises(ValueError, match="status"):
        Verification(
            verification_id="verification-2",
            transaction_id="tx-1",
            verifier_name="property.outcome",
            verifier_version="0.4.0",
            expectation_digest="sha256:expectation",
            status="assumed",
            evidence={},
            checked_at=NOW,
            deadline_at=NOW + timedelta(seconds=30),
        )
