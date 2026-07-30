"""Property Operations connector-authored callback routes."""

from __future__ import annotations

import json
from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Request

from apps.api.dependencies import ApiDependencies
from apps.api.headers import WorkspaceHeader
from packages.persistence_postgres import trusted_workspace
from packages.secrets import (
    CallbackAuthenticationError,
    CallbackSecretScope,
    HmacCallbackAuthenticator,
)

_CALLBACK_SCOPE = ("property_demo", "effects")


def property_connector_router(
    dependencies: ApiDependencies,
    authenticator: HmacCallbackAuthenticator,
) -> APIRouter:
    router = APIRouter()
    repository = dependencies.repository

    @router.post(
        "/v1/connectors/property_demo/callbacks/effects",
        operation_id="receivePropertyEffectCallback",
    )
    async def property_callback(
        request: Request,
        workspace_id: WorkspaceHeader,
        provider_event_id: Annotated[str, Header(alias="X-Provider-Event-ID")],
        timestamp: Annotated[str, Header(alias="X-Callback-Timestamp")],
        signature: Annotated[str, Header(alias="X-Callback-Signature")],
    ) -> dict[str, bool]:
        raw = await request.body()
        try:
            authenticator.authenticate(
                scope=CallbackSecretScope(workspace_id, *_CALLBACK_SCOPE),
                timestamp=timestamp,
                signature=signature,
                body=raw,
                now=dependencies.clock(),
            )
        except CallbackAuthenticationError as error:
            status = 400 if str(error) == "invalid callback timestamp" else 401
            raise HTTPException(status_code=status, detail=str(error)) from error
        try:
            payload = json.loads(raw)
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise HTTPException(
                status_code=400, detail="callback body must be valid JSON"
            ) from error
        if not isinstance(payload, dict):
            raise HTTPException(status_code=400, detail="callback body must be an object")
        required = ("transaction_id", "action_id", "idempotency_key")
        if any(not isinstance(payload.get(name), str) or not payload[name] for name in required):
            raise HTTPException(
                status_code=400,
                detail="callback body lacks required string fields",
            )
        with trusted_workspace(workspace_id):
            inserted = repository.record_callback(
                workspace_id=workspace_id,
                connector_name=_CALLBACK_SCOPE[0],
                provider_event_id=provider_event_id,
                transaction_id=payload["transaction_id"],
                action_id=payload["action_id"],
                idempotency_key=payload["idempotency_key"],
                payload=payload,
                signature_valid=True,
                received_at=dependencies.clock(),
            )
        return {"accepted": inserted, "duplicate": not inserted}

    return router


__all__ = ["property_connector_router"]
