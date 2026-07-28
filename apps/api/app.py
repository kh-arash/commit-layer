"""Provisional Phase 3 REST surface for durable Property Operations transactions."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

from demo.property_operations.adapter import InMemoryPropertyAdapter
from demo.property_operations.scenario.phase2_demo import run_property_preflight
from packages.core import Approval
from packages.persistence_postgres import (
    DurableExecutionRepository,
    PersistenceConflict,
    build_engine,
    build_session_factory,
)

WorkspaceHeader = Annotated[str, Header(alias="X-Workspace-ID")]
ActorHeader = Annotated[str, Header(alias="X-Actor-ID")]
IdempotencyHeader = Annotated[str, Header(alias="Idempotency-Key")]


class CreateTransactionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    transaction_id: str = Field(min_length=1, max_length=128)
    client_request_id: str = Field(min_length=1, max_length=128)
    plan: dict[str, Any]


class ApprovalRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nonce: str = Field(min_length=1, max_length=128)
    reason: str = Field(min_length=1, max_length=1000)
    ttl_seconds: int = Field(default=600, ge=1, le=3600)


class CommitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_plan_digest: str


def create_app(repository: DurableExecutionRepository | None = None) -> FastAPI:
    engine = build_engine()
    repo = repository or DurableExecutionRepository(build_session_factory(engine))
    application = FastAPI(title="CommitLayer Phase 3 API", version="0.3.0")

    @application.exception_handler(PersistenceConflict)
    async def persistence_conflict(_request: Request, error: PersistenceConflict) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(error)})

    @application.get("/health")
    def health() -> dict[str, str]:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return {"status": "ok"}

    @application.post("/v1/transactions", status_code=201)
    def create_transaction(
        request: CreateTransactionRequest,
        workspace_id: WorkspaceHeader,
        actor_id: ActorHeader,
        idempotency_key: IdempotencyHeader,
    ) -> dict[str, Any]:
        if idempotency_key != request.client_request_id:
            raise HTTPException(
                status_code=409,
                detail="submission idempotency key must equal client_request_id",
            )
        if actor_id != "manager-14":
            raise HTTPException(status_code=403, detail="trusted actor is not authorized")
        now = datetime.now(UTC)
        preflight = run_property_preflight(
            json.dumps(request.plan),
            transaction_id=request.transaction_id,
            adapter=InMemoryPropertyAdapter(),
            observed_at=now,
        )
        repo.persist_preflight(
            workspace_id=workspace_id,
            client_request_id=request.client_request_id,
            transaction=preflight.transaction,
            change_set=preflight.change_set,
            snapshots=preflight.snapshots,
            timeline=preflight.timeline,
            now=now,
        )
        return repo.transaction_view(workspace_id, request.transaction_id)

    @application.get("/v1/transactions/{transaction_id}")
    def get_transaction(transaction_id: str, workspace_id: WorkspaceHeader) -> dict[str, Any]:
        return repo.transaction_view(workspace_id, transaction_id)

    @application.get("/v1/transactions/{transaction_id}/change-set")
    def get_change_set(transaction_id: str, workspace_id: WorkspaceHeader) -> dict[str, Any]:
        return repo.change_set_view(workspace_id, transaction_id)

    @application.get("/v1/transactions/{transaction_id}/timeline")
    def get_timeline(transaction_id: str, workspace_id: WorkspaceHeader) -> list[dict[str, Any]]:
        return repo.timeline(workspace_id, transaction_id)

    @application.post("/v1/transactions/{transaction_id}/approvals")
    def approve_transaction(
        transaction_id: str,
        request: ApprovalRequest,
        workspace_id: WorkspaceHeader,
        approver_id: ActorHeader,
        approver_role: Annotated[str, Header(alias="X-Actor-Role")],
        idempotency_key: IdempotencyHeader,
        if_match: Annotated[str, Header(alias="If-Match")],
    ) -> dict[str, Any]:
        if idempotency_key != request.nonce:
            raise HTTPException(status_code=409, detail="approval nonce/key mismatch")
        try:
            expected_version = int(if_match.strip('"'))
        except ValueError as error:
            raise HTTPException(
                status_code=400, detail="If-Match must be an integer version"
            ) from error
        binding = repo.approval_binding(workspace_id, transaction_id)
        if binding["state"] != "AWAITING_APPROVAL":
            raise HTTPException(status_code=409, detail="transaction is not awaiting approval")
        if approver_role not in binding["required_approvals"]:
            raise HTTPException(status_code=403, detail="approval role is insufficient")
        if approver_id == binding["proposer_id"]:
            raise HTTPException(status_code=403, detail="proposer cannot self-approve")
        issued_at = datetime.now(UTC)
        approval = Approval(
            transaction_id=transaction_id,
            workspace_id=workspace_id,
            intent_digest=str(binding["intent_digest"]),
            plan_digest=str(binding["plan_digest"]),
            change_set_digest=str(binding["change_set_digest"]),
            policy_bundle_digest=str(binding["policy_bundle_digest"]),
            state_snapshot_digests=tuple(binding["snapshot_digests"]),
            approver_id=approver_id,
            approver_role=approver_role,
            issuer="trusted-development-header",
            decision="approved",
            reason=request.reason,
            issued_at=issued_at,
            expires_at=issued_at + timedelta(seconds=request.ttl_seconds),
            nonce=request.nonce,
        )
        repo.record_approval(
            workspace_id=workspace_id,
            approval=approval,
            expected_version=expected_version,
            now=issued_at,
        )
        return repo.transaction_view(workspace_id, transaction_id)

    @application.post("/v1/transactions/{transaction_id}/commit", status_code=202)
    def commit_transaction(
        transaction_id: str,
        request: CommitRequest,
        workspace_id: WorkspaceHeader,
        _actor_id: ActorHeader,
        idempotency_key: IdempotencyHeader,
        if_match: Annotated[str, Header(alias="If-Match")],
    ) -> dict[str, Any]:
        try:
            expected_version = int(if_match.strip('"'))
        except ValueError as error:
            raise HTTPException(
                status_code=400, detail="If-Match must be an integer version"
            ) from error
        repo.request_commit(
            workspace_id=workspace_id,
            transaction_id=transaction_id,
            idempotency_key=idempotency_key,
            expected_version=expected_version,
            expected_plan_digest=request.expected_plan_digest,
            now=datetime.now(UTC),
        )
        return repo.transaction_view(workspace_id, transaction_id)

    @application.post("/v1/connectors/property_demo/callbacks/effects")
    async def property_callback(
        request: Request,
        workspace_id: WorkspaceHeader,
        provider_event_id: Annotated[str, Header(alias="X-Provider-Event-ID")],
        timestamp: Annotated[str, Header(alias="X-Callback-Timestamp")],
        signature: Annotated[str, Header(alias="X-Callback-Signature")],
    ) -> dict[str, bool]:
        raw = await request.body()
        try:
            received_at = datetime.fromtimestamp(float(timestamp), tz=UTC)
        except ValueError as error:
            raise HTTPException(status_code=400, detail="invalid callback timestamp") from error
        now = datetime.now(UTC)
        if abs((now - received_at).total_seconds()) > 300:
            raise HTTPException(status_code=401, detail="stale callback")
        secret = os.environ.get("PROPERTY_CALLBACK_SECRET", "phase3-development-secret")
        expected = hmac.new(
            secret.encode(), timestamp.encode() + b"." + raw, hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(signature, expected):
            raise HTTPException(status_code=401, detail="invalid callback signature")
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            raise HTTPException(status_code=400, detail="callback body must be an object")
        inserted = repo.record_callback(
            workspace_id=workspace_id,
            connector_name="property_demo",
            provider_event_id=provider_event_id,
            transaction_id=str(payload["transaction_id"]),
            action_id=str(payload["action_id"]),
            idempotency_key=str(payload["idempotency_key"]),
            payload=payload,
            signature_valid=True,
            received_at=now,
        )
        return {"accepted": inserted, "duplicate": not inserted}

    return application


app = create_app()

__all__ = ["app", "create_app"]
