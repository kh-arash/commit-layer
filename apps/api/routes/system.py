from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request

from apps.api.dependencies import ApiDependencies


def system_router(dependencies: ApiDependencies) -> APIRouter:
    router = APIRouter()

    @router.get("/health", operation_id="health")
    def health() -> dict[str, str]:
        dependencies.health_check()
        return {"status": "ok"}

    @router.get("/v1/whoami", operation_id="getAuthenticatedIdentity")
    def whoami(request: Request) -> dict[str, Any]:
        principal = request.state.principal
        return {
            "subject": principal.subject,
            "workspace_id": principal.workspace_id,
            "roles": sorted(principal.roles),
            "issuer": principal.issuer,
        }

    return router


__all__ = ["system_router"]
