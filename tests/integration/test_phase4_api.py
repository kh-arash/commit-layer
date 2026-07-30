from __future__ import annotations

from datetime import UTC, datetime

from fastapi.testclient import TestClient

from apps.property_operations_api import create_property_operations_app
from demo.property_operations.scenario.phase4_demo import (
    drive_execution,
    prepare_phase4_transaction,
)
from demo.property_operations.seed import reset_provider
from packages.persistence_postgres import DurableExecutionRepository

NOW = datetime(2026, 7, 28, 18, 0, tzinfo=UTC)


def test_phase4_api_triggers_verification_and_reads_unsigned_receipt(
    phase3_repository: DurableExecutionRepository,
    property_provider_url: str,
) -> None:
    reset_provider(property_provider_url)
    workspace = "phase4-api"
    transaction = "phase4-api:transaction"
    prepare_phase4_transaction(
        phase3_repository,
        workspace_id=workspace,
        transaction_id=transaction,
        now=NOW,
    )
    view = drive_execution(
        phase3_repository,
        provider_url=property_provider_url,
        workspace_id=workspace,
        transaction_id=transaction,
        now=NOW,
    )
    client = TestClient(
        create_property_operations_app(phase3_repository, provider_url=property_provider_url)
    )
    response = client.post(
        f"/v1/transactions/{transaction}/verifications",
        headers={
            "X-Workspace-ID": workspace,
            "X-Actor-ID": "manager-14",
            "Idempotency-Key": "phase4-api-verification",
            "If-Match": str(view["version"]),
        },
        json={"mode": "normal"},
    )
    receipt = client.get(
        f"/v1/transactions/{transaction}/receipt",
        headers={"X-Workspace-ID": workspace, "X-Actor-ID": "manager-14"},
    )

    assert response.status_code == 200
    assert response.json()["state"] == "VERIFIED"
    assert receipt.status_code == 200
    assert receipt.json()["signature"] is None
