from __future__ import annotations

from typing import Any, cast

from fastapi import APIRouter

from apps.api.dependencies import ApiDependencies
from apps.api.headers import WorkspaceHeader


def receipt_router(dependencies: ApiDependencies) -> APIRouter:
    router = APIRouter()
    repository = dependencies.repository

    @router.get("/v1/audit-export", operation_id="exportWorkspaceAudit")
    def audit_export(workspace_id: WorkspaceHeader) -> dict[str, Any]:
        return cast(dict[str, Any], repository.audit_export(workspace_id))

    @router.get(
        "/v1/transactions/{transaction_id}/receipt",
        operation_id="getTransactionReceipt",
    )
    def get_receipt(transaction_id: str, workspace_id: WorkspaceHeader) -> dict[str, Any]:
        return cast(dict[str, Any], repository.receipt_view(workspace_id, transaction_id))

    return router


__all__ = ["receipt_router"]
