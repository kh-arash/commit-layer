from datetime import UTC, datetime

import pytest

from packages.core import ExecutionAttempt, ExternalEffect

NOW = datetime(2026, 7, 28, 12, 0, tzinfo=UTC)


def test_phase3_attempt_and_effect_are_immutable_and_validate_certainty() -> None:
    attempt = ExecutionAttempt(
        attempt_id="attempt-1",
        transaction_id="transaction-1",
        action_id="action-1",
        attempt_no=1,
        state="STARTED",
        idempotency_key="stable-key",
        lease_owner="worker-1",
        started_at=NOW,
        ended_at=None,
        request_digest="sha256:request",
        response_metadata={"nested": {"provider": "property"}},
    )
    effect = ExternalEffect(
        effect_id="effect-1",
        transaction_id="transaction-1",
        action_id="action-1",
        attempt_id=attempt.attempt_id,
        connector_name="property_demo",
        external_id="D-1",
        effect_type="vendor_dispatched",
        certainty="confirmed",
        idempotency_key=attempt.idempotency_key,
        observed_version="1",
        data={"nested": {"dispatch": "D-1"}},
        first_seen_at=NOW,
    )

    with pytest.raises(TypeError):
        attempt.response_metadata["nested"]["provider"] = "tampered"
    with pytest.raises(TypeError):
        effect.data["nested"]["dispatch"] = "tampered"
    with pytest.raises(ValueError, match="certainty"):
        ExternalEffect(
            effect_id="effect-2",
            transaction_id="transaction-1",
            action_id="action-1",
            attempt_id=attempt.attempt_id,
            connector_name="property_demo",
            external_id=None,
            effect_type="vendor_dispatched",
            certainty="guessed",
            idempotency_key=attempt.idempotency_key,
            observed_version=None,
            data={},
            first_seen_at=NOW,
        )
