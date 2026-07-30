from __future__ import annotations

from typing import Any, cast

from fastapi import APIRouter, HTTPException

from apps.api.dependencies import ApiDependencies, PreflightUnavailable
from apps.api.headers import (
    ActorHeader,
    IdempotencyHeader,
    IfMatchHeader,
    WorkspaceHeader,
    expected_version,
)
from apps.api.models import CommitRequest, CreateTransactionRequest


def transaction_router(dependencies: ApiDependencies) -> APIRouter:
    router = APIRouter()
    repository = dependencies.repository

    @router.post("/v1/transactions", status_code=201, operation_id="createTransaction")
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
        if dependencies.preflight is None:
            raise HTTPException(status_code=503, detail="no transaction preflight is configured")
        now = dependencies.clock()
        try:
            preflight = dependencies.preflight(
                request.plan,
                transaction_id=request.transaction_id,
                actor_id=actor_id,
                observed_at=now,
            )
        except PreflightUnavailable as error:
            raise HTTPException(status_code=503, detail=str(error)) from error
        repository.persist_preflight(
            workspace_id=workspace_id,
            client_request_id=request.client_request_id,
            transaction=preflight.transaction,
            change_set=preflight.change_set,
            snapshots=preflight.snapshots,
            timeline=preflight.timeline,
            now=now,
        )
        return cast(
            dict[str, Any],
            repository.transaction_view(workspace_id, request.transaction_id),
        )

    @router.get("/v1/transactions/{transaction_id}", operation_id="getTransaction")
    def get_transaction(transaction_id: str, workspace_id: WorkspaceHeader) -> dict[str, Any]:
        return cast(dict[str, Any], repository.transaction_view(workspace_id, transaction_id))

    @router.get(
        "/v1/transactions/{transaction_id}/change-set",
        operation_id="getTransactionChangeSet",
    )
    def get_change_set(transaction_id: str, workspace_id: WorkspaceHeader) -> dict[str, Any]:
        return cast(dict[str, Any], repository.change_set_view(workspace_id, transaction_id))

    @router.get(
        "/v1/transactions/{transaction_id}/timeline",
        operation_id="getTransactionTimeline",
    )
    def get_timeline(
        transaction_id: str,
        workspace_id: WorkspaceHeader,
    ) -> list[dict[str, Any]]:
        return cast(list[dict[str, Any]], repository.timeline(workspace_id, transaction_id))

    @router.post(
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
        if_match: IfMatchHeader,
    ) -> dict[str, Any]:
        repository.request_commit(
            workspace_id=workspace_id,
            transaction_id=transaction_id,
            idempotency_key=idempotency_key,
            expected_version=expected_version(if_match),
            expected_plan_digest=request.expected_plan_digest,
            now=dependencies.clock(),
        )
        return cast(dict[str, Any], repository.transaction_view(workspace_id, transaction_id))

    return router


__all__ = ["transaction_router"]
