from __future__ import annotations

import asyncio
from dataclasses import replace
from typing import Any, cast

import httpx
import pytest

from apps.api import ApiDependencies, create_app
from commitlayer import CommitLayerClient
from commitlayer.connectors import (
    ActionManifest,
    ConnectorManifest,
    ConnectorRegistry,
    ProviderEffect,
    ReconciliationResult,
    RegistrationError,
    assert_manifest_contract,
)
from commitlayer.core import Action
from packages.connector_sdk.registry import _validate_input


class _TicketHandler:
    def preconditions_hold(self, action: Action) -> bool:
        return action.semantic_type == "example.ticket.create"

    def execute(self, action: Action, *, idempotency_key: str) -> ProviderEffect:
        del action
        return ProviderEffect(idempotency_key, "ticket_created", "1", {})

    def reconcile(self, action: Action, *, idempotency_key: str) -> ReconciliationResult:
        del action
        return ReconciliationResult(
            "confirmed", external_id=idempotency_key, effect_type="ticket_created"
        )


def _ticket_manifest() -> ConnectorManifest:
    return ConnectorManifest(
        name="example",
        version="0.1.0",
        actions=(
            ActionManifest(
                semantic_type="example.ticket.create",
                schema_version="1.0",
                access_mode="write",
                reversibility="compensable",
                effect_flags=("externally_visible",),
                idempotency_support="provider_enforced",
                input_schema={
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["title"],
                    "properties": {"title": {"type": "string", "minLength": 1}},
                },
                required_evidence=("ticket_record",),
            ),
        ),
    )


def test_manifest_and_registration_sugar_are_explicit_and_immutable() -> None:
    manifest = _ticket_manifest()
    registry = ConnectorRegistry(manifest)
    handler = registry.action("example.ticket.create")(_TicketHandler())

    assert handler is not None
    assert manifest.actions[0].schema_digest.startswith("sha256:")
    assert manifest.actions[0].hooks == ("execute", "reconcile")
    assert "prepare" not in manifest.actions[0].hooks
    with pytest.raises(TypeError):
        cast(Any, manifest.actions[0].input_schema)["type"] = "array"
    assert_manifest_contract(registry)


def test_registry_rejects_manifest_drift_and_invalid_declared_input() -> None:
    registry = ConnectorRegistry(_ticket_manifest())
    registry.register_action("example.ticket.create", _TicketHandler())
    valid = Action(
        action_id="ticket",
        schema_version="1.0",
        semantic_type="example.ticket.create",
        connector_name="example",
        connector_version="0.1.0",
        actor_ref="trusted-context",
        target={"kind": "queue", "external_id": "support"},
        input={"title": "Leak"},
        declared_effects=({"type": "create", "resource_kind": "ticket"},),
        effect_flags=("externally_visible",),
        reversibility="compensable",
        idempotency={"scope": "workspace+title", "key": "ticket:leak"},
        required_evidence=("ticket_record",),
        expected_outcome={"verifier": "ticket.exists"},
    )

    registry.execute(valid, idempotency_key="ticket:leak")
    with pytest.raises(RegistrationError, match="unknown fields"):
        registry.execute(
            replace(valid, input={"title": "Leak", "credential": "must-not-pass"}),
            idempotency_key="ticket:leak",
        )
    with pytest.raises(RegistrationError, match="too short"):
        registry.execute(
            replace(valid, input={"title": ""}),
            idempotency_key="ticket:leak",
        )
    with pytest.raises(RegistrationError, match="reversibility"):
        registry.execute(
            replace(valid, reversibility="irreversible"),
            idempotency_key="ticket:leak",
        )


def test_input_validation_checks_required_fields_from_a_raw_list_schema() -> None:
    with pytest.raises(RegistrationError, match="lacks required fields"):
        _validate_input({}, {"required": ["incident_key"], "properties": {}})


def test_openapi_operation_ids_and_resource_paths_are_stable() -> None:
    schema = create_app(ApiDependencies(object(), RuntimeError)).openapi()
    expected = {
        ("/health", "get"): "health",
        ("/v1/whoami", "get"): "getAuthenticatedIdentity",
        ("/v1/audit-export", "get"): "exportWorkspaceAudit",
        ("/v1/transactions", "post"): "createTransaction",
        ("/v1/transactions/{transaction_id}", "get"): "getTransaction",
        ("/v1/transactions/{transaction_id}/change-set", "get"): "getTransactionChangeSet",
        ("/v1/transactions/{transaction_id}/timeline", "get"): "getTransactionTimeline",
        ("/v1/transactions/{transaction_id}/approvals", "post"): "approveTransaction",
        ("/v1/transactions/{transaction_id}/commit", "post"): "commitTransaction",
        ("/v1/transactions/{transaction_id}/compensations", "post"): ("compensateTransaction"),
        ("/v1/transactions/{transaction_id}/verifications", "post"): "verifyTransaction",
        ("/v1/transactions/{transaction_id}/receipt", "get"): "getTransactionReceipt",
    }
    assert schema["info"]["version"] == "0.9.0"
    for (path, method), operation_id in expected.items():
        assert schema["paths"][path][method]["operationId"] == operation_id


def test_async_python_client_pins_context_version_and_plan_digest() -> None:
    requests: list[httpx.Request] = []
    view: dict[str, object] = {
        "transaction_id": "txn-sdk",
        "workspace_id": "workspace-sdk",
        "state": "READY",
        "version": 1,
        "plan_digest": "sha256:plan",
        "change_set_digest": "sha256:change",
    }

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path.endswith("/commit"):
            view.update(state="EXECUTING", version=2)
            return httpx.Response(202, json=view)
        return httpx.Response(201 if request.method == "POST" else 200, json=view)

    async def exercise() -> None:
        async with CommitLayerClient(
            "http://commitlayer.test",
            workspace_id="workspace-sdk",
            actor_id="manager-14",
            transport=httpx.MockTransport(respond),
        ) as client:
            handle = await client.transactions.create(
                transaction_id="txn-sdk",
                client_request_id="request-sdk",
                plan={"revision": 1, "actions": []},
            )
            committed = await handle.commit(idempotency_key="commit-sdk")
            assert committed.view.state == "EXECUTING"
            assert committed.view.version == 2

    asyncio.run(exercise())
    assert requests[0].headers["X-Workspace-ID"] == "workspace-sdk"
    assert requests[0].headers["X-Actor-ID"] == "manager-14"
    assert requests[0].headers["Idempotency-Key"] == "request-sdk"
    assert requests[1].headers["If-Match"] == "1"
    assert requests[1].headers["Idempotency-Key"] == "commit-sdk"
    assert requests[1].content.find(b'"expected_plan_digest":"sha256:plan"') >= 0


def test_python_client_uses_oidc_without_development_identity_headers() -> None:
    requests: list[httpx.Request] = []

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            200,
            json={
                "transaction_id": "txn-oidc",
                "workspace_id": "from-token",
                "state": "READY",
                "version": 1,
                "plan_digest": "sha256:plan",
                "change_set_digest": "sha256:change",
            },
        )

    async def exercise() -> None:
        async with CommitLayerClient(
            "http://commitlayer.test",
            access_token="signed-oidc-token",
            transport=httpx.MockTransport(respond),
        ) as client:
            await client.transactions.get("txn-oidc")

    asyncio.run(exercise())
    assert requests[0].headers["Authorization"] == "Bearer signed-oidc-token"
    assert "X-Workspace-ID" not in requests[0].headers
    assert "X-Actor-ID" not in requests[0].headers


def test_legacy_public_imports_remain_compatible_during_deprecation_window() -> None:
    from packages.connector_sdk import ConnectorManifest as LegacyConnectorManifest
    from packages.sdk_python import CommitLayerClient as LegacyCommitLayerClient

    assert LegacyCommitLayerClient is CommitLayerClient
    assert LegacyConnectorManifest is ConnectorManifest
