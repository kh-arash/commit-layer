from __future__ import annotations

from datetime import timedelta
from typing import Any, cast

from fastapi import APIRouter, HTTPException, Request

from apps.api.dependencies import ApiDependencies
from apps.api.headers import (
    ActorHeader,
    ActorRoleHeader,
    IdempotencyHeader,
    IfMatchHeader,
    WorkspaceHeader,
    expected_version,
)
from apps.api.models import ApprovalRequest
from packages.core import Approval


def approval_router(dependencies: ApiDependencies) -> APIRouter:
    router = APIRouter()
    repository = dependencies.repository

    @router.post(
        "/v1/transactions/{transaction_id}/approvals",
        operation_id="approveTransaction",
    )
    def approve_transaction(
        transaction_id: str,
        request: ApprovalRequest,
        http_request: Request,
        workspace_id: WorkspaceHeader,
        approver_id: ActorHeader,
        _approver_role: ActorRoleHeader,
        idempotency_key: IdempotencyHeader,
        if_match: IfMatchHeader,
    ) -> dict[str, Any]:
        if idempotency_key != request.nonce:
            raise HTTPException(status_code=409, detail="approval nonce/key mismatch")
        binding = repository.approval_binding(workspace_id, transaction_id)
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
        issued_at = dependencies.clock()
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
        repository.record_approval(
            workspace_id=workspace_id,
            approval=approval,
            expected_version=expected_version(if_match),
            now=issued_at,
        )
        return cast(dict[str, Any], repository.transaction_view(workspace_id, transaction_id))

    return router


__all__ = ["approval_router"]
