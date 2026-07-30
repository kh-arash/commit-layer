"""Stable pre-1.0 REST surface composed with the Property Operations connector."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any

import httpx
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

from demo.property_operations.connector import build_property_connector
from demo.property_operations.scenario.phase2_demo import run_property_preflight
from demo.property_operations.security import resolve_property_secret
from packages.application.compensation import run_compensation_once
from packages.application.verification import (
    VerificationRequest,
    run_synchronous_verification,
)
from packages.auth_oidc import AuthMode, IdentityMiddleware, OidcConfig, OidcValidator
from packages.core import Approval
from packages.persistence_postgres import (
    DurableExecutionRepository,
    PersistenceConflict,
    build_engine,
    build_session_factory,
    trusted_workspace,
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


class CompensationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=1, max_length=1000)


class VerificationTriggerRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: str = Field(default="normal", pattern="^(normal|disagreement|stale|read_error)$")


def _oidc_validator_from_environment() -> OidcValidator:
    return OidcValidator(
        OidcConfig(
            issuer=os.environ["COMMITLAYER_OIDC_ISSUER"],
            audience=os.environ["COMMITLAYER_OIDC_AUDIENCE"],
            jwks_url=os.environ["COMMITLAYER_OIDC_JWKS_URL"],
        )
    )


def create_app(
    repository: DurableExecutionRepository | None = None,
    *,
    provider_url: str | None = None,
    auth_mode: AuthMode | None = None,
    oidc_validator: OidcValidator | None = None,
) -> FastAPI:
    engine = build_engine()
    repo = repository or DurableExecutionRepository(build_session_factory(engine))
    application = FastAPI(title="CommitLayer API", version="0.8.0")
    mode = auth_mode or AuthMode(os.environ.get("COMMITLAYER_AUTH_MODE", "development_headers"))
    validator = oidc_validator or (
        _oidc_validator_from_environment() if mode is AuthMode.OIDC else None
    )
    application.add_middleware(IdentityMiddleware, mode=mode, validator=validator)
    property_url = provider_url or os.environ.get("PROPERTY_PROVIDER_URL", "http://127.0.0.1:8011")
    property_connector = build_property_connector(property_url, timeout_seconds=2.0)

    @application.exception_handler(PersistenceConflict)
    async def persistence_conflict(_request: Request, error: PersistenceConflict) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(error)})

    @application.get("/health", operation_id="health")
    def health() -> dict[str, str]:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return {"status": "ok"}

    @application.get("/v1/whoami", operation_id="getAuthenticatedIdentity")
    def whoami(request: Request) -> dict[str, Any]:
        principal = request.state.principal
        return {
            "subject": principal.subject,
            "workspace_id": principal.workspace_id,
            "roles": sorted(principal.roles),
            "issuer": principal.issuer,
        }

    @application.get("/v1/audit-export", operation_id="exportWorkspaceAudit")
    def audit_export(workspace_id: WorkspaceHeader) -> dict[str, Any]:
        return repo.audit_export(workspace_id)

    @application.post("/v1/transactions", status_code=201, operation_id="createTransaction")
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
        now = datetime.now(UTC)
        try:
            preflight = run_property_preflight(
                json.dumps(request.plan),
                transaction_id=request.transaction_id,
                adapter=property_connector,
                observed_at=now,
                preflight_hook=property_connector.preflight,
                projection_hook=property_connector.project,
                trusted_actor_id=actor_id,
            )
        except httpx.HTTPError as error:
            raise HTTPException(
                status_code=503,
                detail="Property Operations state observation failed closed",
            ) from error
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

    @application.get("/v1/transactions/{transaction_id}", operation_id="getTransaction")
    def get_transaction(transaction_id: str, workspace_id: WorkspaceHeader) -> dict[str, Any]:
        return repo.transaction_view(workspace_id, transaction_id)

    @application.get(
        "/v1/transactions/{transaction_id}/change-set", operation_id="getTransactionChangeSet"
    )
    def get_change_set(transaction_id: str, workspace_id: WorkspaceHeader) -> dict[str, Any]:
        return repo.change_set_view(workspace_id, transaction_id)

    @application.get(
        "/v1/transactions/{transaction_id}/timeline", operation_id="getTransactionTimeline"
    )
    def get_timeline(transaction_id: str, workspace_id: WorkspaceHeader) -> list[dict[str, Any]]:
        return repo.timeline(workspace_id, transaction_id)

    @application.post(
        "/v1/transactions/{transaction_id}/approvals", operation_id="approveTransaction"
    )
    def approve_transaction(
        transaction_id: str,
        request: ApprovalRequest,
        http_request: Request,
        workspace_id: WorkspaceHeader,
        approver_id: ActorHeader,
        _approver_role: Annotated[str, Header(alias="X-Actor-Role")],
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
        principal_roles = set(http_request.state.principal.roles)
        required_roles = tuple(str(item) for item in binding["required_approvals"])
        authorized_role = next((role for role in required_roles if role in principal_roles), None)
        if authorized_role is None and "admin" in principal_roles and required_roles:
            authorized_role = required_roles[0]
        if authorized_role is None:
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
            approver_role=authorized_role,
            issuer=str(http_request.state.principal.issuer),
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

    @application.post(
        "/v1/transactions/{transaction_id}/commit",
        status_code=202,
        operation_id="commitTransaction",
    )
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

    @application.post(
        "/v1/transactions/{transaction_id}/compensations",
        operation_id="compensateTransaction",
    )
    def compensate_transaction(
        transaction_id: str,
        request: CompensationRequest,
        workspace_id: WorkspaceHeader,
        actor_id: ActorHeader,
        idempotency_key: IdempotencyHeader,
        if_match: Annotated[str, Header(alias="If-Match")],
    ) -> dict[str, Any]:
        now = datetime.now(UTC)
        repo.request_compensation(
            workspace_id=workspace_id,
            transaction_id=transaction_id,
            idempotency_key=idempotency_key,
            expected_version=_expected_version(if_match),
            compensators={"vendor_reserved": "property.reservation.cancel"},
            reason=request.reason,
            now=now,
        )
        handler = property_connector.compensation_handler("vendor_reserved")
        for _ in range(10):
            result = run_compensation_once(
                repo,
                handler,
                workspace_id=workspace_id,
                transaction_id=transaction_id,
                worker_id="api-compensator",
                now=datetime.now(UTC),
            )
            if result.status in {"compensated", "manual_review", "idle"}:
                break
        view = repo.transaction_view(workspace_id, transaction_id)
        if view["state"] in {"COMPENSATED", "MANUAL_REVIEW"}:
            repo.issue_receipt(
                workspace_id=workspace_id,
                transaction_id=transaction_id,
                expected_version=int(view["version"]),
                now=datetime.now(UTC),
            )
        return repo.transaction_view(workspace_id, transaction_id)

    @application.post(
        "/v1/transactions/{transaction_id}/verifications",
        operation_id="verifyTransaction",
    )
    def verify_transaction(
        transaction_id: str,
        request: VerificationTriggerRequest,
        workspace_id: WorkspaceHeader,
        actor_id: ActorHeader,
        idempotency_key: IdempotencyHeader,
        if_match: Annotated[str, Header(alias="If-Match")],
    ) -> dict[str, Any]:
        now = datetime.now(UTC)
        verification_request = VerificationRequest(
            workspace_id=workspace_id,
            transaction_id=transaction_id,
            verifier_name="property.outcome",
            verifier_version="0.4.0",
            expectation={
                "incident_key": "leak:P-104:4B",
                "outcome": ("one active work order, active reservation, current tenant notified"),
                "mode": request.mode,
            },
            deadline_at=now + timedelta(seconds=30),
            idempotency_key=idempotency_key,
            expected_version=_expected_version(if_match),
        )
        result = run_synchronous_verification(
            repo,
            property_connector.outcome_verifier("property.outcome", "0.4.0"),
            verification_request,
            now=now,
        )
        view = repo.transaction_view(workspace_id, transaction_id)
        if result.status == "passed":
            repo.issue_receipt(
                workspace_id=workspace_id,
                transaction_id=transaction_id,
                expected_version=int(view["version"]),
                now=datetime.now(UTC),
            )
        return repo.transaction_view(workspace_id, transaction_id)

    @application.get(
        "/v1/transactions/{transaction_id}/receipt", operation_id="getTransactionReceipt"
    )
    def get_receipt(transaction_id: str, workspace_id: WorkspaceHeader) -> dict[str, Any]:
        return repo.receipt_view(workspace_id, transaction_id)

    @application.post(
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
            received_at = datetime.fromtimestamp(float(timestamp), tz=UTC)
        except ValueError as error:
            raise HTTPException(status_code=400, detail="invalid callback timestamp") from error
        now = datetime.now(UTC)
        if abs((now - received_at).total_seconds()) > 300:
            raise HTTPException(status_code=401, detail="stale callback")
        secret = resolve_property_secret("PROPERTY_CALLBACK_SECRET")
        expected = hmac.new(
            secret.encode(),
            timestamp.encode() + b"." + workspace_id.encode() + b"." + raw,
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(signature, expected):
            raise HTTPException(status_code=401, detail="invalid callback signature")
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            raise HTTPException(status_code=400, detail="callback body must be an object")
        with trusted_workspace(workspace_id):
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


def _expected_version(if_match: str) -> int:
    try:
        return int(if_match.strip('"'))
    except ValueError as error:
        raise HTTPException(
            status_code=400, detail="If-Match must be an integer version"
        ) from error


app = create_app()

__all__ = ["app", "create_app"]
