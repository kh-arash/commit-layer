from __future__ import annotations

from datetime import UTC, datetime

import pytest

from demo.property_operations.scenario.phase4_demo import (
    drive_execution,
    prepare_phase4_transaction,
    verify_outcome,
)
from demo.property_operations.seed import reset_provider
from packages.persistence_postgres import DurableExecutionRepository

NOW = datetime(2026, 7, 28, 17, 0, tzinfo=UTC)


@pytest.mark.parametrize(
    ("mode", "expected"),
    (
        ("normal", "passed"),
        ("disagreement", "disagreement"),
        ("stale", "stale"),
        ("read_error", "read_error"),
    ),
)
def test_connector_verifier_persists_explicit_outcomes(
    phase3_repository: DurableExecutionRepository,
    property_provider_url: str,
    mode: str,
    expected: str,
) -> None:
    reset_provider(property_provider_url)
    workspace = f"phase4-verifier-{mode}"
    transaction = f"{workspace}:transaction"
    prepare_phase4_transaction(
        phase3_repository,
        workspace_id=workspace,
        transaction_id=transaction,
        now=NOW,
    )
    executed = drive_execution(
        phase3_repository,
        provider_url=property_provider_url,
        workspace_id=workspace,
        transaction_id=transaction,
        now=NOW,
    )
    assert executed["state"] == "VERIFYING"

    result = verify_outcome(
        phase3_repository,
        provider_url=property_provider_url,
        workspace_id=workspace,
        transaction_id=transaction,
        mode=mode,
    )
    view = phase3_repository.transaction_view(workspace, transaction)

    assert result == expected
    assert view["verifications"][0]["status"] == expected
    assert view["state"] == ("VERIFIED" if expected == "passed" else "VERIFICATION_FAILED")
