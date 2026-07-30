from __future__ import annotations

import hashlib
import hmac
import time
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from apps.property_operations_api import create_property_operations_app
from demo.property_operations.domain.plans import build_phase2_safe_plan_json
from demo.property_operations.network_adapter import PropertyNetworkAdapter
from demo.property_operations.seed import reset_provider
from packages.application.execution import run_worker_once
from packages.persistence_postgres import DurableExecutionRepository

_HEADERS = {
    "X-Workspace-ID": "api-workspace",
    "X-Actor-ID": "manager-14",
}


def test_property_callback_operation_id_remains_stable(
    phase3_repository: DurableExecutionRepository,
) -> None:
    schema = create_property_operations_app(
        phase3_repository, provider_url="http://provider.invalid"
    ).openapi()
    operation = schema["paths"]["/v1/connectors/property_demo/callbacks/effects"]["post"]
    assert operation["operationId"] == "receivePropertyEffectCallback"


def test_api_preflight_fails_closed_when_provider_observation_is_unavailable(
    phase3_repository: DurableExecutionRepository,
) -> None:
    client = TestClient(
        create_property_operations_app(phase3_repository, provider_url="http://127.0.0.1:1")
    )
    response = client.post(
        "/v1/transactions",
        headers={**_HEADERS, "Idempotency-Key": "unavailable-provider-request"},
        json={
            "transaction_id": "unavailable-provider-transaction",
            "client_request_id": "unavailable-provider-request",
            "plan": __import__("json").loads(build_phase2_safe_plan_json(estimated_cost=300)),
        },
    )

    assert response.status_code == 503
    assert response.json()["detail"] == "Property Operations state observation failed closed"


def test_api_enforces_workspace_version_exact_plan_and_duplicate_callback(
    phase3_repository: DurableExecutionRepository,
    property_provider_url: str,
) -> None:
    reset_provider(property_provider_url)
    client = TestClient(
        create_property_operations_app(phase3_repository, provider_url=property_provider_url)
    )
    plan = __import__("json").loads(build_phase2_safe_plan_json(estimated_cost=300))
    created = client.post(
        "/v1/transactions",
        headers={**_HEADERS, "Idempotency-Key": "api-request-1"},
        json={
            "transaction_id": "api-transaction-1",
            "client_request_id": "api-request-1",
            "plan": plan,
        },
    )
    assert created.status_code == 201
    created_body = created.json()
    assert created_body["state"] == "READY"

    stale = client.post(
        "/v1/transactions/api-transaction-1/commit",
        headers={
            **_HEADERS,
            "Idempotency-Key": "api-commit-1",
            "If-Match": "99",
        },
        json={"expected_plan_digest": created_body["plan_digest"]},
    )
    assert stale.status_code == 409

    committed = client.post(
        "/v1/transactions/api-transaction-1/commit",
        headers={
            **_HEADERS,
            "Idempotency-Key": "api-commit-1",
            "If-Match": "1",
        },
        json={"expected_plan_digest": created_body["plan_digest"]},
    )
    assert committed.status_code == 202
    dispatch = next(
        action for action in committed.json()["actions"] if action["action_id"] == "act_dispatch"
    )
    payload = {
        "transaction_id": "api-transaction-1",
        "action_id": "act_dispatch",
        "idempotency_key": dispatch["idempotency_key"],
    }
    timestamp = str(time.time())
    raw = __import__("json").dumps(payload, separators=(",", ":")).encode()
    signature = hmac.new(
        b"phase3-development-secret",
        timestamp.encode() + b"." + b"api-workspace" + b"." + raw,
        hashlib.sha256,
    ).hexdigest()
    callback_headers = {
        "X-Workspace-ID": "api-workspace",
        "X-Provider-Event-ID": "provider-event-1",
        "X-Callback-Timestamp": timestamp,
        "X-Callback-Signature": signature,
        "Content-Type": "application/json",
    }
    invalid_signature = client.post(
        "/v1/connectors/property_demo/callbacks/effects",
        headers={
            **callback_headers,
            "X-Provider-Event-ID": "provider-event-invalid",
            "X-Callback-Signature": "invalid",
        },
        content=raw,
    )
    stale_timestamp = str(time.time() - 301)
    stale_signature = hmac.new(
        b"phase3-development-secret",
        stale_timestamp.encode() + b"." + b"api-workspace" + b"." + raw,
        hashlib.sha256,
    ).hexdigest()
    stale = client.post(
        "/v1/connectors/property_demo/callbacks/effects",
        headers={
            **callback_headers,
            "X-Provider-Event-ID": "provider-event-stale",
            "X-Callback-Timestamp": stale_timestamp,
            "X-Callback-Signature": stale_signature,
        },
        content=raw,
    )
    workspace_replay = client.post(
        "/v1/connectors/property_demo/callbacks/effects",
        headers={**callback_headers, "X-Workspace-ID": "other-workspace"},
        content=raw,
    )
    malformed_raw = b"{"
    malformed_signature = hmac.new(
        b"phase3-development-secret",
        timestamp.encode() + b"." + b"api-workspace" + b"." + malformed_raw,
        hashlib.sha256,
    ).hexdigest()
    malformed = client.post(
        "/v1/connectors/property_demo/callbacks/effects",
        headers={
            **callback_headers,
            "X-Provider-Event-ID": "provider-event-malformed",
            "X-Callback-Signature": malformed_signature,
        },
        content=malformed_raw,
    )
    assert invalid_signature.status_code == 401
    assert stale.status_code == 401
    assert workspace_replay.status_code == 401
    assert malformed.status_code == 400
    assert malformed.json()["detail"] == "callback body must be valid JSON"

    first = client.post(
        "/v1/connectors/property_demo/callbacks/effects",
        headers=callback_headers,
        content=raw,
    )
    duplicate = client.post(
        "/v1/connectors/property_demo/callbacks/effects",
        headers=callback_headers,
        content=raw,
    )
    assert first.json() == {"accepted": True, "duplicate": False}
    assert duplicate.json() == {"accepted": False, "duplicate": True}

    wrong_workspace = client.get(
        "/v1/transactions/api-transaction-1",
        headers={"X-Workspace-ID": "other-workspace", "X-Actor-ID": "manager-14"},
    )
    assert wrong_workspace.status_code == 409


def test_api_persists_separate_exact_digest_approval(
    phase3_repository: DurableExecutionRepository,
    property_provider_url: str,
) -> None:
    reset_provider(property_provider_url)
    client = TestClient(
        create_property_operations_app(phase3_repository, provider_url=property_provider_url)
    )
    plan = __import__("json").loads(build_phase2_safe_plan_json(estimated_cost=525))
    created = client.post(
        "/v1/transactions",
        headers={**_HEADERS, "Idempotency-Key": "approval-request"},
        json={
            "transaction_id": "api-approval-transaction",
            "client_request_id": "approval-request",
            "plan": plan,
        },
    )
    assert created.status_code == 201
    assert created.json()["state"] == "AWAITING_APPROVAL"

    self_approval = client.post(
        "/v1/transactions/api-approval-transaction/approvals",
        headers={
            **_HEADERS,
            "X-Actor-Role": "property_manager",
            "Idempotency-Key": "approval-nonce-self",
            "If-Match": "1",
        },
        json={"nonce": "approval-nonce-self", "reason": "invalid self approval"},
    )
    assert self_approval.status_code == 403

    approved = client.post(
        "/v1/transactions/api-approval-transaction/approvals",
        headers={
            "X-Workspace-ID": "api-workspace",
            "X-Actor-ID": "manager-22",
            "X-Actor-Role": "property_manager",
            "Idempotency-Key": "approval-nonce-1",
            "If-Match": "1",
        },
        json={"nonce": "approval-nonce-1", "reason": "approve exact 525 USD plan"},
    )
    assert approved.status_code == 200
    assert approved.json()["state"] == "READY"


def test_api_preflight_observes_non_reset_provider_state_between_transactions(
    phase3_repository: DurableExecutionRepository,
    property_provider_url: str,
) -> None:
    reset_provider(property_provider_url)
    client = TestClient(
        create_property_operations_app(phase3_repository, provider_url=property_provider_url)
    )
    plan = __import__("json").loads(build_phase2_safe_plan_json(estimated_cost=300))
    first = client.post(
        "/v1/transactions",
        headers={**_HEADERS, "Idempotency-Key": "provider-state-request-1"},
        json={
            "transaction_id": "provider-state-transaction-1",
            "client_request_id": "provider-state-request-1",
            "plan": plan,
        },
    )
    assert first.status_code == 201
    committed = client.post(
        "/v1/transactions/provider-state-transaction-1/commit",
        headers={
            **_HEADERS,
            "Idempotency-Key": "provider-state-commit-1",
            "If-Match": str(first.json()["version"]),
        },
        json={"expected_plan_digest": first.json()["plan_digest"]},
    )
    assert committed.status_code == 202
    adapter = PropertyNetworkAdapter(property_provider_url)
    now = datetime.now(UTC)
    for offset in (1, 2):
        result = run_worker_once(
            phase3_repository,
            adapter,
            worker_id="provider-state-worker",
            now=now + timedelta(seconds=offset),
        )
        assert result.status == "confirmed"

    second = client.post(
        "/v1/transactions",
        headers={**_HEADERS, "Idempotency-Key": "provider-state-request-2"},
        json={
            "transaction_id": "provider-state-transaction-2",
            "client_request_id": "provider-state-request-2",
            "plan": plan,
        },
    )
    assert second.status_code == 201
    assert second.json()["state"] == "BLOCKED"
    change_set = client.get(
        "/v1/transactions/provider-state-transaction-2/change-set",
        headers={"X-Workspace-ID": "api-workspace", "X-Actor-ID": "manager-14"},
    ).json()
    assert any(
        finding["message_code"] == "DISPATCH_ALREADY_EXISTS" for finding in change_set["findings"]
    )
