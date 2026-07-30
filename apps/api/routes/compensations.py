from __future__ import annotations

from typing import Any, cast

from fastapi import APIRouter, HTTPException

from apps.api.dependencies import ApiDependencies
from apps.api.headers import (
    ActorHeader,
    IdempotencyHeader,
    IfMatchHeader,
    WorkspaceHeader,
    expected_version,
)
from apps.api.models import CompensationRequest
from packages.application.compensation import run_compensation_once


def compensation_router(dependencies: ApiDependencies) -> APIRouter:
    router = APIRouter()
    repository = dependencies.repository

    @router.post(
        "/v1/transactions/{transaction_id}/compensations",
        operation_id="compensateTransaction",
    )
    def compensate_transaction(
        transaction_id: str,
        request: CompensationRequest,
        workspace_id: WorkspaceHeader,
        _actor_id: ActorHeader,
        idempotency_key: IdempotencyHeader,
        if_match: IfMatchHeader,
    ) -> dict[str, Any]:
        if dependencies.connector_registry is None or not dependencies.compensation_effects:
            raise HTTPException(status_code=503, detail="no compensation registry is configured")
        now = dependencies.clock()
        repository.request_compensation(
            workspace_id=workspace_id,
            transaction_id=transaction_id,
            idempotency_key=idempotency_key,
            expected_version=expected_version(if_match),
            compensators=dict(dependencies.compensation_effects),
            reason=request.reason,
            now=now,
        )
        effect_type = next(iter(dependencies.compensation_effects))
        handler = dependencies.connector_registry.compensation_handler(effect_type)
        for _ in range(10):
            result = run_compensation_once(
                repository,
                handler,
                workspace_id=workspace_id,
                transaction_id=transaction_id,
                worker_id="api-compensator",
                now=dependencies.clock(),
            )
            if result.status in {"compensated", "manual_review", "idle"}:
                break
        view = repository.transaction_view(workspace_id, transaction_id)
        if view["state"] in {"COMPENSATED", "MANUAL_REVIEW"}:
            repository.issue_receipt(
                workspace_id=workspace_id,
                transaction_id=transaction_id,
                expected_version=int(view["version"]),
                now=dependencies.clock(),
            )
        return cast(dict[str, Any], repository.transaction_view(workspace_id, transaction_id))

    return router


__all__ = ["compensation_router"]
